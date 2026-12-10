"""Phase 4 Unified Model Comparison, TFT Interpretability Plots, and Historical Forecast Stress-Test.

Evaluates ALL trained models (LightGBM, XGBoost, CNN-LSTM, TFT) when replacing idealized
ERA5 weather covariates with Open-Meteo's Historical Forecast archive (past actual weather
forecasts) on the unseen test set, verifying real-world operational robustness.

Produces:
- reports/phase4_comparison.json
- reports/figures/dl_01_all_models_comparison.png
- reports/figures/dl_02_horizon_curve_1_to_72h.png
- reports/figures/dl_03_tft_interpretability_and_stress.png

Usage:
    python -m src.models.stress_test_weather
"""

from __future__ import annotations

import json

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import torch

from src.features.build_features import build_origin_features, make_supervised, time_ordered_split
from src.models.dl_architectures import CNNLSTMForecaster, TemporalFusionTransformer
from src.models.metrics import compute_point_metrics, compute_quantile_metrics
from src.models.sequence_dataset import load_hourly_frame, prepare_sequence_bundle
from src.models.train_dl_models import (
    apply_cqr_margins,
    evaluate_trajectories,
    make_loader,
    predict_trajectories,
)
from src.models.train_ml_baselines import get_feature_cols
from src.utils.config import ROOT, load_config, path_from_config

FIG_DIR = ROOT / "reports" / "figures"


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)


def eval_ml_on_historical_forecast(cfg: dict) -> dict:
    """Evaluate already-trained LightGBM & XGBoost on Historical Forecast weather."""
    df_hf = load_hourly_frame(cfg, weather_source="historical_forecast")
    origin_hf = build_origin_features(df_hf, cfg)
    models_dir = ROOT / "models"

    results: dict = {}
    for h in [24, 48, 72]:
        sup = make_supervised(df_hf, origin_hf, h, cfg)
        test_df = time_ordered_split(sup, cfg, embargo_hours=h)["test"]
        feat_cols = get_feature_cols(sup)
        X_test, y_test = test_df[feat_cols], test_df["target"]

        lgb_m = joblib.load(models_dir / f"lightgbm_h{h}.joblib")
        xgb_m = joblib.load(models_dir / f"xgboost_h{h}.joblib")
        q_models = joblib.load(models_dir / f"lightgbm_quantiles_h{h}.joblib")

        lgb_pred = lgb_m.predict(X_test)
        xgb_pred = xgb_m.predict(X_test)
        q_stack = np.sort(
            np.vstack([q_models[0.1].predict(X_test), q_models[0.5].predict(X_test), q_models[0.9].predict(X_test)]),
            axis=0,
        )

        results[f"{h}h"] = {
            "lightgbm": {
                "point": compute_point_metrics(y_test.values, lgb_pred),
                "quantiles": compute_quantile_metrics(y_test.values, q_stack[0], q_stack[1], q_stack[2]),
            },
            "xgboost": {
                "point": compute_point_metrics(y_test.values, xgb_pred),
            },
        }
    return results


def eval_dl_on_historical_forecast(cfg: dict) -> dict:
    """Evaluate already-trained CNN-LSTM & TFT on Historical Forecast weather."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    models_dir = ROOT / "models"
    scalers = joblib.load(models_dir / "dl_scalers.joblib")

    bundle_hf = prepare_sequence_bundle(
        cfg, lookback=168, horizon=72, weather_source="historical_forecast", fitted_scalers=scalers
    )
    test_loader = make_loader(bundle_hf, "test", batch_size=256, shuffle=False)

    past_dim, future_dim = len(scalers["past_cols"]), len(scalers["future_cols"])

    cqr = scalers.get("cqr_margins", {})
    cnn_lstm = CNNLSTMForecaster(past_dim, future_dim, hidden_size=96, num_layers=2, dropout=0.25).to(device)
    cnn_lstm.load_state_dict(torch.load(models_dir / "cnn_lstm.pt", map_location=device, weights_only=True))
    cnn_preds, y_true, _ = predict_trajectories(
        cnn_lstm, test_loader, device, scalers["target_mean"], scalers["target_std"]
    )
    if "cnn_lstm" in cqr:
        cnn_preds = apply_cqr_margins(cnn_preds, cqr["cnn_lstm"])

    tft = TemporalFusionTransformer(past_dim, future_dim, d_model=64, n_heads=4, num_lstm_layers=2, dropout=0.25).to(device)
    tft.load_state_dict(torch.load(models_dir / "tft.pt", map_location=device, weights_only=True))
    tft_preds, _, _ = predict_trajectories(
        tft, test_loader, device, scalers["target_mean"], scalers["target_std"]
    )
    if "tft" in cqr:
        tft_preds = apply_cqr_margins(tft_preds, cqr["tft"])

    # Also save realistic historical-forecast trajectories for Phase 5 simulation
    origin_times = bundle_hf.timestamps[bundle_hf.split_origins["test"]].astype(str).to_numpy()
    np.savez_compressed(
        path_from_config("processed_dir") / "trajectories_dl_test_hist_forecast.npz",
        origin_times=origin_times,
        y_true=y_true.astype(np.float32),
        cnn_lstm=cnn_preds.astype(np.float32),
        tft=tft_preds.astype(np.float32),
    )

    return {
        "cnn_lstm": evaluate_trajectories(cnn_preds, y_true),
        "tft": evaluate_trajectories(tft_preds, y_true),
    }


def plot_all_models(ml: dict, dl: dict) -> None:
    rows = []
    for h_key in ["24h", "48h", "72h"]:
        naive_key = "seasonal_naive_24h" if h_key == "24h" else "seasonal_naive_168h"
        entries = [
            ("Seasonal Naive", ml["horizons"][h_key]["models"][naive_key]["test"]),
            ("Ridge", ml["horizons"][h_key]["models"]["ridge"]["test"]),
            ("LightGBM", ml["horizons"][h_key]["models"]["lightgbm"]["test"]),
            ("XGBoost", ml["horizons"][h_key]["models"]["xgboost"]["test"]),
            ("CNN-LSTM (PyTorch)", dl["models"]["cnn_lstm"]["test"]["horizons"][h_key]["point"]),
            ("TFT (PyTorch)", dl["models"]["tft"]["test"]["horizons"][h_key]["point"]),
        ]
        for label, m in entries:
            rows.append({
                "Horizon": h_key,
                "Model": label,
                "MAE": m["mae"],
                "RMSE": m["rmse"],
                "MAPE (%)": m["mape_pct"],
            })
    df = pd.DataFrame(rows)

    fig, axes = plt.subplots(1, 3, figsize=(17.5, 5.4))
    handles, labels = None, None
    for ax, col in zip(axes, ["MAE", "RMSE", "MAPE (%)"]):
        sns.barplot(data=df, x="Horizon", y=col, hue="Model", ax=ax)
        ax.set_title(f"Unseen Test {col} — All ML & DL Models")
        ax.set_ylabel(f"{col} (gCO2eq/kWh)" if col != "MAPE (%)" else "MAPE (%)")
        if col == "MAPE (%)":
            ax.axhline(10.0, color="red", ls="--", lw=1.2)
        if handles is None:
            handles, labels = ax.get_legend_handles_labels()
        if ax.get_legend() is not None:
            ax.get_legend().remove()
    if handles is not None:
        fig.legend(handles, labels, loc="upper center", ncol=6, bbox_to_anchor=(0.5, 1.05), frameon=True)
    save(fig, "dl_01_all_models_comparison.png")


def plot_horizon_curves(ml: dict, dl: dict) -> None:
    cnn_c = pd.DataFrame(dl["models"]["cnn_lstm"]["test"]["hourly_curve"])
    tft_c = pd.DataFrame(dl["models"]["tft"]["test"]["hourly_curve"])

    fig, axes = plt.subplots(1, 2, figsize=(15, 4.8))
    axes[0].plot(cnn_c["horizon"], cnn_c["rmse"], lw=2, label="CNN-LSTM (1h..72h)")
    axes[0].plot(tft_c["horizon"], tft_c["rmse"], lw=2, label="TFT (1h..72h)")
    for h in [24, 48, 72]:
        lgb_r = ml["horizons"][f"{h}h"]["models"]["lightgbm"]["test"]["rmse"]
        xgb_r = ml["horizons"][f"{h}h"]["models"]["xgboost"]["test"]["rmse"]
        axes[0].scatter([h], [lgb_r], color="#d62728", s=70, zorder=5, label="LightGBM (direct)" if h == 24 else None)
        axes[0].scatter([h], [xgb_r], color="#9467bd", marker="D", s=60, zorder=5, label="XGBoost (direct)" if h == 24 else None)
    axes[0].set_xlabel("Forecast Horizon (hours ahead)")
    axes[0].set_ylabel("Test RMSE (gCO2eq/kWh)")
    axes[0].set_title("Multi-Horizon Error Curve (1h to 72h)")
    axes[0].legend()

    axes[1].plot(cnn_c["horizon"], cnn_c["coverage_80_pct"], lw=2, label="CNN-LSTM PI80 coverage")
    axes[1].plot(tft_c["horizon"], tft_c["coverage_80_pct"], lw=2, label="TFT PI80 coverage")
    axes[1].axhline(80.0, color="black", ls="--", lw=1.2, label="Nominal 80% target")
    axes[1].set_xlabel("Forecast Horizon (hours ahead)")
    axes[1].set_ylabel("Empirical Coverage (%)")
    axes[1].set_ylim(55, 95)
    axes[1].set_title("P10–P90 Prediction Interval Calibration Across 1h..72h")
    axes[1].legend()
    save(fig, "dl_02_horizon_curve_1_to_72h.png")


def plot_tft_and_stress(interp: dict, ml: dict, dl: dict, hf_ml: dict, hf_dl: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(18, 5.4))

    past_df = pd.DataFrame(interp["past_variable_importance"][:10]).iloc[::-1]
    axes[0].barh(past_df["feature"], past_df["weight"] * 100, color="#1f77b4")
    axes[0].set_xlabel("Variable Selection Weight (%)")
    axes[0].set_title("TFT Past Encoder Top-10 Features")

    fut_df = pd.DataFrame(interp["future_variable_importance"][:10]).iloc[::-1]
    axes[1].barh(fut_df["feature"], fut_df["weight"] * 100, color="#2ca02c")
    axes[1].set_xlabel("Variable Selection Weight (%)")
    axes[1].set_title("TFT Known-Future Decoder Top-10 Features")

    # ERA5 vs Historical Forecast RMSE at 24h, 48h, 72h (averaged across horizons)
    stress_rows = []
    for label, era_vals, hf_vals in [
        (
            "LightGBM",
            [ml["horizons"][h]["models"]["lightgbm"]["test"]["rmse"] for h in ["24h", "48h", "72h"]],
            [hf_ml[h]["lightgbm"]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
        ),
        (
            "XGBoost",
            [ml["horizons"][h]["models"]["xgboost"]["test"]["rmse"] for h in ["24h", "48h", "72h"]],
            [hf_ml[h]["xgboost"]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
        ),
        (
            "CNN-LSTM",
            [dl["models"]["cnn_lstm"]["test"]["horizons"][h]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
            [hf_dl["cnn_lstm"]["horizons"][h]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
        ),
        (
            "TFT",
            [dl["models"]["tft"]["test"]["horizons"][h]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
            [hf_dl["tft"]["horizons"][h]["point"]["rmse"] for h in ["24h", "48h", "72h"]],
        ),
    ]:
        stress_rows.append({"Model": label, "Weather Input": "ERA5 Reanalysis", "Mean RMSE (24/48/72h)": float(np.mean(era_vals))})
        stress_rows.append({"Model": label, "Weather Input": "Historical Forecast", "Mean RMSE (24/48/72h)": float(np.mean(hf_vals))})

    sns.barplot(data=pd.DataFrame(stress_rows), x="Model", y="Mean RMSE (24/48/72h)", hue="Weather Input", ax=axes[2])
    axes[2].set_title("Weather Stress Test: ERA5 vs Historical Forecast")
    axes[2].set_ylabel("Mean Test RMSE across 24/48/72h (gCO2eq/kWh)")

    save(fig, "dl_03_tft_interpretability_and_stress.png")


def main() -> None:
    cfg = load_config()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    ml = json.loads((ROOT / "reports" / "ml_baseline_metrics.json").read_text(encoding="utf-8"))
    dl = json.loads((ROOT / "reports" / "dl_metrics.json").read_text(encoding="utf-8"))
    interp = json.loads((ROOT / "reports" / "tft_interpretability.json").read_text(encoding="utf-8"))

    print("Running Open-Meteo Historical Forecast stress test on unseen test set...", flush=True)
    hf_ml = eval_ml_on_historical_forecast(cfg)
    hf_dl = eval_dl_on_historical_forecast(cfg)

    comparison = {
        "era5_test_summary": {},
        "historical_forecast_stress_test": {},
    }
    best_overall_mape_max = 100.0
    best_model_name = None

    for model_name in ["lightgbm", "xgboost", "cnn_lstm", "tft"]:
        era_h, hf_h = {}, {}
        for h_key in ["24h", "48h", "72h"]:
            if model_name in ("lightgbm", "xgboost"):
                em = ml["horizons"][h_key]["models"][model_name]["test"]
                hm = hf_ml[h_key][model_name]["point"]
            else:
                em = dl["models"][model_name]["test"]["horizons"][h_key]["point"]
                hm = hf_dl[model_name]["horizons"][h_key]["point"]
            era_h[h_key] = em
            hf_h[h_key] = hm
        comparison["era5_test_summary"][model_name] = era_h
        comparison["historical_forecast_stress_test"][model_name] = hf_h

        max_mape_hf = max(hf_h[h]["mape_pct"] for h in ["24h", "48h", "72h"])
        if max_mape_hf < best_overall_mape_max:
            best_overall_mape_max = max_mape_hf
            best_model_name = model_name

    comparison["best_model_under_historical_forecast"] = best_model_name
    comparison["m3_best_model_under_10pct_mape"] = bool(best_overall_mape_max < 10.0)

    out_path = ROOT / "reports" / "phase4_comparison.json"
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    plot_all_models(ml, dl)
    plot_horizon_curves(ml, dl)
    plot_tft_and_stress(interp, ml, dl, hf_ml, hf_dl)

    print(json.dumps(comparison, indent=2))
    print(f"\nSaved Phase 4 comparison -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
