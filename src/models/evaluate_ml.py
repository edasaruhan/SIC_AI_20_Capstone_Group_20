"""Generate evaluation charts and SHAP explainability plots for Phase 3 ML models.

Produces figures in reports/figures/:
- ml_01_model_comparison.png      : MAE, RMSE, MAPE across 24h / 48h / 72h
- ml_02_forecast_vs_actual.png    : Test-set sample with LightGBM P10-P90 intervals
- ml_03_residuals_analysis.png    : Residual distribution & MAE by hour of day and month
- ml_04_shap_summary_h24.png      : Top SHAP features for 24h LightGBM
- ml_05_shap_summary_h72.png      : Top SHAP features for 72h LightGBM

Usage:
    python -m src.models.evaluate_ml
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
import shap

from src.features.build_features import time_ordered_split
from src.models.train_ml_baselines import get_feature_cols
from src.utils.config import ROOT, load_config, path_from_config

FIG_DIR = ROOT / "reports" / "figures"

MODEL_LABELS = {
    "seasonal_naive_24h": "Seasonal Naive (24h)",
    "seasonal_naive_168h": "Seasonal Naive (168h)",
    "ridge": "Ridge (StandardScaler)",
    "lightgbm": "LightGBM (Optuna)",
    "xgboost": "XGBoost (Optuna)",
}


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_model_comparison(metrics: dict) -> None:
    rows = []
    for h_key, h_data in metrics["horizons"].items():
        for m_key, m_label in MODEL_LABELS.items():
            m = h_data["models"][m_key]["test"]
            rows.append({
                "Horizon": h_key,
                "Model": m_label,
                "MAE": m["mae"],
                "RMSE": m["rmse"],
                "MAPE (%)": m["mape_pct"],
            })
    df = pd.DataFrame(rows)

    fig, axes = plt.subplots(1, 3, figsize=(17, 5.2))
    handles, labels = None, None
    for ax, col in zip(axes, ["MAE", "RMSE", "MAPE (%)"]):
        sns.barplot(data=df, x="Horizon", y=col, hue="Model", ax=ax)
        ax.set_title(f"Test {col} by Forecast Horizon")
        ax.set_ylabel(f"{col} (gCO2eq/kWh)" if col != "MAPE (%)" else "MAPE (%)")
        if col == "MAPE (%)":
            ax.axhline(10.0, color="red", ls="--", lw=1.2, label="10% target")
        if handles is None:
            handles, labels = ax.get_legend_handles_labels()
        if ax.get_legend() is not None:
            ax.get_legend().remove()
    if handles is not None:
        fig.legend(handles, labels, loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.04), frameon=True)
    save(fig, "ml_01_model_comparison.png")


def plot_forecast_vs_actual(proc_dir) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(15, 8), sharex=False)
    for ax, h in zip(axes, [24, 72]):
        pred = pd.read_parquet(proc_dir / f"predictions_ml_h{h}.parquet")
        pred = pred.set_index("target_time").sort_index()
        # Pick a clean 14-day window in autumn/early winter test period
        sample = pred.iloc[1000 : 1000 + 24 * 14]
        ax.fill_between(
            sample.index,
            sample["lgbm_p10"],
            sample["lgbm_p90"],
            color="#4c78a8",
            alpha=0.22,
            label="LightGBM P10–P90 interval",
        )
        ax.plot(sample.index, sample["y_true"], color="black", lw=1.5, label="Actual CI")
        ax.plot(sample.index, sample["lightgbm"], color="#1f77b4", lw=1.2, label="LightGBM")
        ax.plot(sample.index, sample["xgboost"], color="#ff7f0e", lw=1.1, ls="--", label="XGBoost")
        ax.set_title(f"Unseen Test Set: {h}h-Ahead Forecast vs Actual (14-Day Window)")
        ax.set_ylabel("gCO2eq/kWh")
        ax.legend(loc="upper right", ncol=4, fontsize=9)
    save(fig, "ml_02_forecast_vs_actual.png")


def plot_residuals(proc_dir) -> None:
    pred24 = pd.read_parquet(proc_dir / "predictions_ml_h24.parquet").set_index("target_time")
    pred72 = pd.read_parquet(proc_dir / "predictions_ml_h72.parquet").set_index("target_time")

    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))

    # Residual distribution
    for pred, label, color in [(pred24, "LightGBM 24h", "#1f77b4"), (pred72, "LightGBM 72h", "#e07b39")]:
        res = pred["lightgbm"] - pred["y_true"]
        sns.kdeplot(res, ax=axes[0], label=f"{label} (std={res.std():.1f})", fill=True, alpha=0.2, color=color)
    axes[0].axvline(0, color="black", ls="--", lw=1)
    axes[0].set_title("Test Residual Distribution (Pred − Actual)")
    axes[0].set_xlabel("Error (gCO2eq/kWh)")
    axes[0].legend()

    # MAE by target hour of day
    for pred, label, color in [(pred24, "24h", "#1f77b4"), (pred72, "72h", "#e07b39")]:
        mae_h = (pred["lightgbm"] - pred["y_true"]).abs().groupby(pred.index.hour).mean()
        axes[1].plot(mae_h.index, mae_h.values, marker="o", ms=4, label=f"LightGBM {label}", color=color)
    axes[1].set_title("Test MAE by Target Hour of Day")
    axes[1].set_xlabel("Hour (UTC+3)")
    axes[1].set_ylabel("MAE (gCO2eq/kWh)")
    axes[1].legend()

    # MAE by test month
    rows = []
    for h_label, pred in [("24h", pred24), ("72h", pred72)]:
        mae_m = (pred["lightgbm"] - pred["y_true"]).abs().groupby(pred.index.strftime("%Y-%m")).mean()
        for m_str, val in mae_m.items():
            rows.append({"Month": m_str, "Horizon": h_label, "MAE": val})
    sns.barplot(data=pd.DataFrame(rows), x="Month", y="MAE", hue="Horizon", ax=axes[2])
    axes[2].set_title("Test MAE by Month")
    axes[2].set_ylabel("MAE (gCO2eq/kWh)")
    axes[2].tick_params(axis="x", rotation=25)

    save(fig, "ml_03_residuals_analysis.png")


def plot_shap_for_horizon(horizon: int, cfg: dict, fig_name: str) -> list[dict]:
    proc_dir = path_from_config("processed_dir")
    df = pd.read_parquet(proc_dir / f"features_h{horizon}.parquet")
    splits = time_ordered_split(df, cfg, embargo_hours=horizon)
    feature_cols = get_feature_cols(df)
    X_test = splits["test"][feature_cols]
    X_sample = X_test.sample(min(1500, len(X_test)), random_state=int(cfg["project"]["random_seed"]))

    model = joblib.load(ROOT / "models" / f"lightgbm_h{horizon}.joblib")
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_sample)

    plt.figure(figsize=(10, 6.5))
    shap.summary_plot(shap_values, X_sample, max_display=18, show=False)
    plt.title(f"SHAP Feature Impact — LightGBM ({horizon}h Horizon)")
    save(plt.gcf(), fig_name)

    mean_abs = np.abs(shap_values).mean(axis=0)
    top_idx = np.argsort(mean_abs)[::-1][:10]
    return [
        {"feature": feature_cols[i], "mean_abs_shap": round(float(mean_abs[i]), 3)}
        for i in top_idx
    ]


def main() -> None:
    cfg = load_config()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    metrics = json.loads((ROOT / "reports" / "ml_baseline_metrics.json").read_text(encoding="utf-8"))
    proc_dir = path_from_config("processed_dir")

    plot_model_comparison(metrics)
    plot_forecast_vs_actual(proc_dir)
    plot_residuals(proc_dir)

    shap_summary = {
        "h24_top10": plot_shap_for_horizon(24, cfg, "ml_04_shap_summary_h24.png"),
        "h72_top10": plot_shap_for_horizon(72, cfg, "ml_05_shap_summary_h72.png"),
    }
    (ROOT / "reports" / "shap_top_features.json").write_text(
        json.dumps(shap_summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(shap_summary, indent=2))
    print(f"Evaluation figures saved to {FIG_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
