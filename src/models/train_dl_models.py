"""Train and evaluate Phase 4 Deep Learning models (CNN-LSTM & Temporal Fusion Transformer).

Both models predict full 1h..72h probabilistic trajectories (P10, P50, P90) on GPU,
log metrics and training energy estimates to MLflow, and export test trajectories
for Phase 5 workload shifting simulation.

Usage:
    python -m src.models.train_dl_models
    python -m src.models.train_dl_models --epochs 25 --batch-size 128
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import mlflow
import numpy as np
import torch
from torch.utils.data import DataLoader

from src.models.dl_architectures import (
    CNNLSTMForecaster,
    MultiQuantileLoss,
    TemporalFusionTransformer,
)
from src.models.metrics import compute_point_metrics, compute_quantile_metrics
from src.models.sequence_dataset import SequenceBundle, SlidingWindowDataset, prepare_sequence_bundle
from src.utils.config import ROOT, load_config, path_from_config

# Conservative average GPU board power (W) for RTX 4050 Laptop GPU during training
ESTIMATED_GPU_WATTS = 45.0
TURKIYE_AVG_CI_G_PER_KWH = 434.4


def set_seed(seed: int) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def make_loader(
    bundle: SequenceBundle,
    split: str,
    batch_size: int,
    shuffle: bool,
    lookback: int = 168,
    horizon: int = 72,
    stride: int = 1,
) -> DataLoader:
    origins = bundle.split_origins[split][::stride]
    ds = SlidingWindowDataset(
        bundle.past_scaled,
        bundle.future_scaled,
        bundle.target_scaled,
        origins,
        lookback=lookback,
        horizon=horizon,
    )
    return DataLoader(
        ds,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=0,
        pin_memory=torch.cuda.is_available(),
    )


def fit_cqr_margins(val_preds: np.ndarray, val_targets: np.ndarray, alpha: float = 0.2) -> np.ndarray:
    """Split Conformal Quantile Regression (Romano et al., 2019) per-horizon margin fitted on val."""
    # val_preds: (N, H, 3), val_targets: (N, H)
    scores = np.maximum(val_preds[:, :, 0] - val_targets, val_targets - val_preds[:, :, 2])
    n = scores.shape[0]
    q_level = min(1.0, np.ceil((1.0 - alpha) * (n + 1)) / n)
    return np.quantile(scores, q_level, axis=0).astype(np.float32)  # (H,)


def apply_cqr_margins(preds: np.ndarray, margins: np.ndarray) -> np.ndarray:
    """Apply validation-calibrated CQR margins to [P10, P50, P90] and keep monotonic order."""
    cal = preds.copy()
    cal[:, :, 0] = cal[:, :, 0] - margins[None, :]
    cal[:, :, 2] = cal[:, :, 2] + margins[None, :]
    return np.sort(cal, axis=-1)


@torch.no_grad()
def predict_trajectories(
    model: torch.nn.Module,
    loader: DataLoader,
    device: torch.device,
    target_mean: float,
    target_std: float,
    collect_tft_interp: bool = False,
) -> tuple[np.ndarray, np.ndarray, dict | None]:
    """Return (preds_raw (N, 72, 3), targets_raw (N, 72), optional_interp)."""
    model.eval()
    all_preds, all_targets = [], []
    past_w_sum, fut_w_sum, attn_sum, count = None, None, None, 0

    for x_past, x_future, y in loader:
        x_past = x_past.to(device, non_blocking=True)
        x_future = x_future.to(device, non_blocking=True)

        if collect_tft_interp:
            out, interp = model(x_past, x_future, return_interpretability=True)
            pw = interp["past_var_weights"].mean(dim=(0, 1)).cpu().numpy()
            fw = interp["future_var_weights"].mean(dim=(0, 1)).cpu().numpy()
            aw = interp["attn_weights"].mean(dim=0).cpu().numpy()
            bsz = x_past.size(0)
            past_w_sum = pw * bsz if past_w_sum is None else past_w_sum + pw * bsz
            fut_w_sum = fw * bsz if fut_w_sum is None else fut_w_sum + fw * bsz
            attn_sum = aw * bsz if attn_sum is None else attn_sum + aw * bsz
            count += bsz
        else:
            out = model(x_past, x_future)

        all_preds.append(out.cpu().numpy())
        all_targets.append(y.numpy())

    preds = np.concatenate(all_preds, axis=0) * target_std + target_mean
    targets = np.concatenate(all_targets, axis=0) * target_std + target_mean
    # Enforce monotonic quantiles (P10 <= P50 <= P90)
    preds = np.sort(preds, axis=-1)

    interp_out = None
    if collect_tft_interp and count > 0:
        interp_out = {
            "past_var_weights": (past_w_sum / count).tolist(),
            "future_var_weights": (fut_w_sum / count).tolist(),
            "attn_mean_over_history": (attn_sum / count)[:, :168].mean(axis=0).tolist(),
        }
    return preds, targets, interp_out


def evaluate_trajectories(preds: np.ndarray, targets: np.ndarray) -> dict:
    """Compute point & quantile metrics at h=24, 48, 72 and averaged over 1..72h."""
    result: dict = {"horizons": {}, "hourly_curve": []}
    for h in [24, 48, 72]:
        idx = h - 1
        pm = compute_point_metrics(targets[:, idx], preds[:, idx, 1])
        qm = compute_quantile_metrics(
            targets[:, idx], preds[:, idx, 0], preds[:, idx, 1], preds[:, idx, 2]
        )
        result["horizons"][f"{h}h"] = {"point": pm, "quantiles": qm}

    for idx in range(preds.shape[1]):
        pm = compute_point_metrics(targets[:, idx], preds[:, idx, 1])
        qm = compute_quantile_metrics(
            targets[:, idx], preds[:, idx, 0], preds[:, idx, 1], preds[:, idx, 2]
        )
        result["hourly_curve"].append({
            "horizon": idx + 1,
            "mae": pm["mae"],
            "rmse": pm["rmse"],
            "mape_pct": pm["mape_pct"],
            "coverage_80_pct": qm["coverage_80_pct"],
        })

    result["mean_1h_to_72h"] = {
        "mae": round(float(np.mean([r["mae"] for r in result["hourly_curve"]])), 2),
        "rmse": round(float(np.mean([r["rmse"] for r in result["hourly_curve"]])), 2),
        "mape_pct": round(float(np.mean([r["mape_pct"] for r in result["hourly_curve"]])), 2),
        "coverage_80_pct": round(
            float(np.mean([r["coverage_80_pct"] for r in result["hourly_curve"]])), 2
        ),
    }
    return result


def train_one_model(
    name: str,
    model: torch.nn.Module,
    train_loader: DataLoader,
    val_loader: DataLoader,
    device: torch.device,
    epochs: int,
    lr: float,
    patience: int,
    ckpt_path: Path,
) -> dict:
    criterion = MultiQuantileLoss((0.1, 0.5, 0.9)).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=lr * 0.05)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    best_val = float("inf")
    best_epoch = 0
    wait = 0
    history = []
    t0 = time.perf_counter()

    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\n=== Training {name} on {device} ({n_params:,} params, epochs={epochs}) ===", flush=True)

    for epoch in range(1, epochs + 1):
        model.train()
        tr_loss_sum, tr_count = 0.0, 0
        for x_past, x_future, y in train_loader:
            x_past = x_past.to(device, non_blocking=True)
            x_future = x_future.to(device, non_blocking=True)
            y = y.to(device, non_blocking=True)

            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=use_amp):
                preds = model(x_past, x_future)
                loss = criterion(preds, y)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            scaler.step(optimizer)
            scaler.update()

            tr_loss_sum += float(loss.item()) * x_past.size(0)
            tr_count += x_past.size(0)

        scheduler.step()
        tr_loss = tr_loss_sum / tr_count

        model.eval()
        val_loss_sum, val_count = 0.0, 0
        with torch.no_grad():
            for x_past, x_future, y in val_loader:
                x_past = x_past.to(device, non_blocking=True)
                x_future = x_future.to(device, non_blocking=True)
                y = y.to(device, non_blocking=True)
                with torch.amp.autocast("cuda", enabled=use_amp):
                    val_loss = criterion(model(x_past, x_future), y)
                val_loss_sum += float(val_loss.item()) * x_past.size(0)
                val_count += x_past.size(0)
        val_loss = val_loss_sum / val_count
        history.append({"epoch": epoch, "train_loss": round(tr_loss, 5), "val_loss": round(val_loss, 5)})

        marker = ""
        if val_loss < best_val - 1e-4:
            best_val = val_loss
            best_epoch = epoch
            wait = 0
            torch.save(model.state_dict(), ckpt_path)
            marker = " *"
        else:
            wait += 1

        print(f"  Epoch {epoch:02d}/{epochs} | train_q={tr_loss:.4f} | val_q={val_loss:.4f}{marker}", flush=True)
        if wait >= patience:
            print(f"  Early stopping triggered at epoch {epoch} (best={best_epoch}).", flush=True)
            break

    elapsed_s = time.perf_counter() - t0
    est_kwh = (ESTIMATED_GPU_WATTS / 1000.0) * (elapsed_s / 3600.0)
    est_gco2 = est_kwh * TURKIYE_AVG_CI_G_PER_KWH

    model.load_state_dict(torch.load(ckpt_path, map_location=device, weights_only=True))
    return {
        "n_params": int(n_params),
        "best_epoch": int(best_epoch),
        "epochs_run": int(len(history)),
        "best_val_quantile_loss": round(float(best_val), 5),
        "train_seconds": round(elapsed_s, 1),
        "estimated_energy_wh": round(est_kwh * 1000.0, 3),
        "estimated_training_gco2": round(est_gco2, 3),
        "history": history,
    }


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=28)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--patience", type=int, default=6)
    args = parser.parse_args()

    seed = int(cfg["project"]["random_seed"])
    set_seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    bundle = prepare_sequence_bundle(cfg, lookback=168, horizon=72, weather_source="archive")
    train_loader = make_loader(bundle, "train", args.batch_size, shuffle=True, stride=3)
    val_loader = make_loader(bundle, "val", args.batch_size * 2, shuffle=False)
    test_loader = make_loader(bundle, "test", args.batch_size * 2, shuffle=False)

    models_dir = ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "past_scaler": bundle.past_scaler,
            "future_scaler": bundle.future_scaler,
            "target_mean": bundle.target_mean,
            "target_std": bundle.target_std,
            "past_cols": bundle.past_cols,
            "future_cols": bundle.future_cols,
        },
        models_dir / "dl_scalers.joblib",
    )

    raw_uri = cfg["models"]["mlflow_tracking_uri"]
    tracking_uri = (
        f"sqlite:///{(ROOT / raw_uri.removeprefix('sqlite:///')).as_posix()}"
        if raw_uri.startswith("sqlite:///")
        else raw_uri
    )
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(cfg["models"]["mlflow_experiment_name"])

    past_dim, future_dim = len(bundle.past_cols), len(bundle.future_cols)
    dl_results: dict = {
        "device": str(device),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "lookback_hours": 168,
        "horizon_hours": 72,
        "past_dim": past_dim,
        "future_dim": future_dim,
        "split_sizes": {k: int(len(v)) for k, v in bundle.split_origins.items()},
        "models": {},
    }

    # 1. CNN-LSTM (CarbonCast-inspired)
    cnn_lstm = CNNLSTMForecaster(
        past_dim=past_dim,
        future_dim=future_dim,
        hidden_size=96,
        num_layers=2,
        dropout=0.25,
    ).to(device)
    cnn_train = train_one_model(
        "CNN-LSTM",
        cnn_lstm,
        train_loader,
        val_loader,
        device,
        epochs=args.epochs,
        lr=8e-4,
        patience=args.patience,
        ckpt_path=models_dir / "cnn_lstm.pt",
    )
    cnn_val_preds, y_val_traj, _ = predict_trajectories(
        cnn_lstm, val_loader, device, bundle.target_mean, bundle.target_std
    )
    cnn_cqr = fit_cqr_margins(cnn_val_preds, y_val_traj, alpha=0.2)
    cnn_preds_raw, y_test_traj, _ = predict_trajectories(
        cnn_lstm, test_loader, device, bundle.target_mean, bundle.target_std
    )
    cnn_preds = apply_cqr_margins(cnn_preds_raw, cnn_cqr)
    cnn_eval = evaluate_trajectories(cnn_preds, y_test_traj)
    dl_results["models"]["cnn_lstm"] = {"training": cnn_train, "test": cnn_eval}

    with mlflow.start_run(run_name="cnn_lstm_1to72h"):
        mlflow.log_params({
            "model": "cnn_lstm",
            "lookback": 168,
            "horizon": 72,
            "hidden_size": 96,
            "num_layers": 2,
            "n_params": cnn_train["n_params"],
            "best_epoch": cnn_train["best_epoch"],
        })
        for h_key in ["24h", "48h", "72h"]:
            for mk, mv in cnn_eval["horizons"][h_key]["point"].items():
                mlflow.log_metric(f"test_{h_key}_{mk}", mv)
            mlflow.log_metric(
                f"test_{h_key}_cov80", cnn_eval["horizons"][h_key]["quantiles"]["coverage_80_pct"]
            )
        mlflow.log_metric("train_seconds", cnn_train["train_seconds"])
        mlflow.log_metric("estimated_training_gco2", cnn_train["estimated_training_gco2"])

    for h_key in ["24h", "48h", "72h"]:
        p = cnn_eval["horizons"][h_key]["point"]
        q = cnn_eval["horizons"][h_key]["quantiles"]
        print(
            f"  CNN-LSTM {h_key} | MAE={p['mae']:5.2f} RMSE={p['rmse']:5.2f} "
            f"MAPE={p['mape_pct']:5.2f}% R2={p['r2']:.4f} | PI80 cov={q['coverage_80_pct']:.1f}%",
            flush=True,
        )

    # 2. Temporal Fusion Transformer (TFT)
    set_seed(seed)
    tft = TemporalFusionTransformer(
        past_dim=past_dim,
        future_dim=future_dim,
        d_model=64,
        n_heads=4,
        num_lstm_layers=2,
        dropout=0.25,
    ).to(device)
    tft_train = train_one_model(
        "TFT",
        tft,
        train_loader,
        val_loader,
        device,
        epochs=args.epochs,
        lr=8e-4,
        patience=args.patience,
        ckpt_path=models_dir / "tft.pt",
    )
    tft_val_preds, _, _ = predict_trajectories(
        tft, val_loader, device, bundle.target_mean, bundle.target_std
    )
    tft_cqr = fit_cqr_margins(tft_val_preds, y_val_traj, alpha=0.2)
    tft_preds_raw, _, tft_interp = predict_trajectories(
        tft,
        test_loader,
        device,
        bundle.target_mean,
        bundle.target_std,
        collect_tft_interp=True,
    )
    tft_preds = apply_cqr_margins(tft_preds_raw, tft_cqr)
    tft_eval = evaluate_trajectories(tft_preds, y_test_traj)
    dl_results["models"]["tft"] = {"training": tft_train, "test": tft_eval}

    # Persist validation-fitted CQR margins alongside scalers for operational inference
    scaler_payload = joblib.load(models_dir / "dl_scalers.joblib")
    scaler_payload["cqr_margins"] = {"cnn_lstm": cnn_cqr, "tft": tft_cqr}
    joblib.dump(scaler_payload, models_dir / "dl_scalers.joblib")

    with mlflow.start_run(run_name="tft_1to72h"):
        mlflow.log_params({
            "model": "tft",
            "lookback": 168,
            "horizon": 72,
            "d_model": 64,
            "n_heads": 4,
            "num_lstm_layers": 2,
            "n_params": tft_train["n_params"],
            "best_epoch": tft_train["best_epoch"],
        })
        for h_key in ["24h", "48h", "72h"]:
            for mk, mv in tft_eval["horizons"][h_key]["point"].items():
                mlflow.log_metric(f"test_{h_key}_{mk}", mv)
            mlflow.log_metric(
                f"test_{h_key}_cov80", tft_eval["horizons"][h_key]["quantiles"]["coverage_80_pct"]
            )
        mlflow.log_metric("train_seconds", tft_train["train_seconds"])
        mlflow.log_metric("estimated_training_gco2", tft_train["estimated_training_gco2"])

    for h_key in ["24h", "48h", "72h"]:
        p = tft_eval["horizons"][h_key]["point"]
        q = tft_eval["horizons"][h_key]["quantiles"]
        print(
            f"  TFT      {h_key} | MAE={p['mae']:5.2f} RMSE={p['rmse']:5.2f} "
            f"MAPE={p['mape_pct']:5.2f}% R2={p['r2']:.4f} | PI80 cov={q['coverage_80_pct']:.1f}%",
            flush=True,
        )

    # Save TFT variable selection & temporal attention interpretability
    if tft_interp is not None:
        past_ranked = sorted(
            zip(bundle.past_cols, tft_interp["past_var_weights"]),
            key=lambda x: x[1],
            reverse=True,
        )
        fut_ranked = sorted(
            zip(bundle.future_cols, tft_interp["future_var_weights"]),
            key=lambda x: x[1],
            reverse=True,
        )
        interp_report = {
            "past_variable_importance": [
                {"feature": k, "weight": round(float(v), 4)} for k, v in past_ranked
            ],
            "future_variable_importance": [
                {"feature": k, "weight": round(float(v), 4)} for k, v in fut_ranked
            ],
            "attn_mean_over_history_168h": [
                round(float(v), 5) for v in tft_interp["attn_mean_over_history"]
            ],
        }
        (ROOT / "reports" / "tft_interpretability.json").write_text(
            json.dumps(interp_report, indent=2), encoding="utf-8"
        )

    # Save full 1h..72h test trajectories for Phase 5 Workload Shifting Simulator
    origin_times = bundle.timestamps[bundle.split_origins["test"]].astype(str).to_numpy()
    np.savez_compressed(
        path_from_config("processed_dir") / "trajectories_dl_test.npz",
        origin_times=origin_times,
        y_true=y_test_traj.astype(np.float32),
        cnn_lstm=cnn_preds.astype(np.float32),
        tft=tft_preds.astype(np.float32),
    )

    out_path = ROOT / "reports" / "dl_metrics.json"
    out_path.write_text(json.dumps(dl_results, indent=2), encoding="utf-8")
    print(f"\nSaved DL metrics -> {out_path.relative_to(ROOT)}")
    print("Saved 1h..72h test trajectories -> data/processed/trajectories_dl_test.npz")


if __name__ == "__main__":
    main()
