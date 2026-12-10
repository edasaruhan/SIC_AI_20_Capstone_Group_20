"""Forecast evaluation metrics for point and quantile predictions."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def compute_point_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, RMSE, MAPE (%), R2, and mean bias (gCO2eq/kWh)."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    mape = float(np.mean(np.abs((y_true - y_pred) / np.clip(y_true, 1e-6, None))) * 100.0)
    r2 = float(r2_score(y_true, y_pred))
    bias = float(np.mean(y_pred - y_true))
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape_pct": round(mape, 2),
        "r2": round(r2, 4),
        "bias": round(bias, 2),
    }


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, quantile: float) -> float:
    """Mean pinball (quantile) loss for a single quantile q in (0, 1)."""
    diff = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return float(np.mean(np.maximum(quantile * diff, (quantile - 1.0) * diff)))


def compute_quantile_metrics(
    y_true: np.ndarray, p10: np.ndarray, p50: np.ndarray, p90: np.ndarray
) -> dict[str, float]:
    """Compute pinball losses for P10/P50/P90, average quantile loss, and 80% PI coverage."""
    y_true = np.asarray(y_true, dtype=float)
    p10 = np.asarray(p10, dtype=float)
    p50 = np.asarray(p50, dtype=float)
    p90 = np.asarray(p90, dtype=float)

    ql10 = pinball_loss(y_true, p10, 0.1)
    ql50 = pinball_loss(y_true, p50, 0.5)
    ql90 = pinball_loss(y_true, p90, 0.9)
    coverage = float(np.mean((y_true >= p10) & (y_true <= p90)) * 100.0)
    avg_width = float(np.mean(p90 - p10))
    return {
        "pinball_p10": round(ql10, 2),
        "pinball_p50": round(ql50, 2),
        "pinball_p90": round(ql90, 2),
        "mean_pinball": round((ql10 + ql50 + ql90) / 3.0, 2),
        "coverage_80_pct": round(coverage, 2),
        "mean_pi80_width": round(avg_width, 2),
    }


def rmse_improvement_pct(baseline_rmse: float, model_rmse: float) -> float:
    """Percentage RMSE reduction relative to a baseline model."""
    return round((baseline_rmse - model_rmse) / baseline_rmse * 100.0, 2)
