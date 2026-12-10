"""Unit tests for data preprocessing, feature engineering, and metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.preprocess import add_carbon_intensity, clean_generation
from src.features.build_features import seasonal_lag, time_ordered_split
from src.models.metrics import compute_point_metrics, compute_quantile_metrics, rmse_improvement_pct


def test_carbon_intensity_weighted_average():
    df = pd.DataFrame({
        "lignite": [100.0, 0.0],
        "wind": [100.0, 200.0],
    })
    ef = {"lignite": 820.0, "wind": 11.0}
    out = add_carbon_intensity(df.copy(), ["lignite", "wind"], ef)
    assert out["domestic_generation_mwh"].tolist() == [200.0, 200.0]
    assert out["carbon_intensity"].iloc[0] == pytest.approx(415.5)
    assert out["carbon_intensity"].iloc[1] == pytest.approx(11.0)


def test_clean_generation_clips_negatives_and_interpolates_short_gap():
    idx = pd.date_range("2024-01-01", periods=6, freq="h", tz="Europe/Istanbul")
    df = pd.DataFrame({"sun": [-1.5, 10.0, np.nan, 30.0, 40.0, 50.0]}, index=idx)
    report: dict = {}
    out = clean_generation(df, ["sun"], max_gap=3, report=report)
    assert out["sun"].iloc[0] == 0.0
    assert out["sun"].iloc[2] == pytest.approx(20.0)
    assert report["negative_values_clipped"] == {"sun": 1}
    assert report["missing_hours_before_interpolation"] == 1
    assert report["missing_hours_after_interpolation"] == 0


def test_seasonal_lag_is_non_negative_and_exact():
    # At horizon 24, target is t+24 -> same hour previous day is t (lag 0)
    assert seasonal_lag(24, 24) == 0
    # At horizon 48, target is t+48 -> most recent same hour <= t is t (lag 0)
    assert seasonal_lag(48, 24) == 0
    # At horizon 24, target is t+24 -> same hour last week is t+24-168 = t-144 (lag 144)
    assert seasonal_lag(24, 168) == 144
    assert seasonal_lag(72, 168) == 96


def test_time_ordered_split_respects_order_and_embargo():
    idx = pd.date_range("2024-01-01", periods=1000, freq="h", tz="Europe/Istanbul")
    df = pd.DataFrame({"x": np.arange(1000)}, index=idx)
    cfg = {"features": {"split_ratios": {"train": 0.70, "val": 0.15, "test": 0.15}}}
    splits = time_ordered_split(df, cfg, embargo_hours=24)

    assert splits["train"].index.max() < splits["val"].index.min()
    assert splits["val"].index.max() < splits["test"].index.min()
    # Gap between last train origin and first val origin must be > 24h
    assert (splits["val"].index.min() - splits["train"].index.max()) == pd.Timedelta(hours=25)
    assert (splits["test"].index.min() - splits["val"].index.max()) == pd.Timedelta(hours=25)


def test_point_and_quantile_metrics():
    y = np.array([400.0, 500.0, 300.0, 400.0])
    pred = np.array([410.0, 490.0, 310.0, 390.0])
    m = compute_point_metrics(y, pred)
    assert m["mae"] == pytest.approx(10.0)
    assert m["rmse"] == pytest.approx(10.0)
    assert m["bias"] == pytest.approx(0.0)
    assert rmse_improvement_pct(50.0, 35.0) == pytest.approx(30.0)

    qm = compute_quantile_metrics(y, pred - 20, pred, pred + 20)
    assert qm["coverage_80_pct"] == pytest.approx(100.0)
    assert qm["mean_pi80_width"] == pytest.approx(40.0)
