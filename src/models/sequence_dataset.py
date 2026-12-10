"""Leakage-free sequence dataset builder for multi-horizon (1h..72h) deep learning models.

Constructs rolling windows of:
- ``past``   : (L=168, P) observed grid + weather + calendar features for [t-167 .. t]
- ``future`` : (H=72,  F) known-future calendar + weather covariates for [t+1 .. t+72]
- ``target`` : (H=72,)    actual carbon intensity CI(t+1 .. t+72)

Supports swapping ERA5 weather with Open-Meteo's Historical Forecast archive for
realistic operational forecast stress-testing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler
from torch.utils.data import Dataset

from src.features.build_features import add_derived_weather, calendar_features, weather_columns
from src.utils.config import load_config, path_from_config

TZ = "Europe/Istanbul"
TARGET = "carbon_intensity"

PAST_GRID_COLS = [
    TARGET,
    "domestic_generation_mwh",
    "share_renewable",
    "share_coal",
    "share_gas",
    "share_wind",
    "share_solar",
    "share_hydro_dam",
    "share_hydro_river",
]

PAST_WEATHER_SUMMARY_COLS = [
    "wind100_mean",
    "wind100_cubed_mean",
    "solar_radiation_mean",
    "temp_ankara",
    "konya_cloud_cover",
]

CALENDAR_COLS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "doy_sin",
    "doy_cos",
    "is_weekend",
    "is_holiday",
    "is_bayram",
]


def load_hourly_frame(cfg: dict, weather_source: str = "archive") -> pd.DataFrame:
    """Load processed hourly dataset; optionally replace weather with historical_forecast."""
    df = pd.read_parquet(path_from_config("processed_dir") / "hourly_dataset.parquet").copy()

    if weather_source == "historical_forecast":
        start = cfg["data"]["date_range"]["start_date"]
        end = cfg["data"]["date_range"]["end_date"]
        w_dir = path_from_config("weather_dir")
        for region in cfg["weather_regions"]:
            w = pd.read_parquet(w_dir / f"historical_forecast_{region}_{start}_{end}.parquet")
            w["date"] = pd.to_datetime(w["date"]).dt.tz_convert(TZ)
            w = w.set_index("date").add_prefix(f"{region}_")
            for col in w.columns:
                df[col] = w[col].reindex(df.index).interpolate(method="time", limit_direction="both")

    df = add_derived_weather(df, cfg)
    cal = calendar_features(df.index)
    df = df.join(cal)
    return df


@dataclass
class SequenceBundle:
    past_scaled: np.ndarray       # (N, P)
    future_scaled: np.ndarray     # (N, F)
    target_raw: np.ndarray        # (N,)
    target_scaled: np.ndarray     # (N,)
    timestamps: pd.DatetimeIndex  # (N,)
    past_cols: list[str]
    future_cols: list[str]
    past_scaler: StandardScaler
    future_scaler: StandardScaler
    target_mean: float
    target_std: float
    split_origins: dict[str, np.ndarray]  # valid origin indices t for train/val/test


class SlidingWindowDataset(Dataset):
    """Memory-efficient sliding window dataset over pre-scaled arrays."""

    def __init__(
        self,
        past_arr: np.ndarray,
        future_arr: np.ndarray,
        target_arr: np.ndarray,
        origins: np.ndarray,
        lookback: int = 168,
        horizon: int = 72,
    ) -> None:
        self.past = past_arr
        self.future = future_arr
        self.target = target_arr
        self.origins = origins
        self.lookback = lookback
        self.horizon = horizon

    def __len__(self) -> int:
        return len(self.origins)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        t = int(self.origins[idx])
        x_past = self.past[t - self.lookback + 1 : t + 1]     # (L, P)
        x_future = self.future[t + 1 : t + self.horizon + 1]  # (H, F)
        y = self.target[t + 1 : t + self.horizon + 1]         # (H,)
        return (
            torch.from_numpy(x_past),
            torch.from_numpy(x_future),
            torch.from_numpy(y),
        )


def prepare_sequence_bundle(
    cfg: dict | None = None,
    lookback: int = 168,
    horizon: int = 72,
    weather_source: str = "archive",
    fitted_scalers: dict | None = None,
) -> SequenceBundle:
    """Build chronologically split, train-only-scaled sequence arrays with 72h embargo."""
    cfg = cfg or load_config()
    df = load_hourly_frame(cfg, weather_source=weather_source)

    past_cols = PAST_GRID_COLS + PAST_WEATHER_SUMMARY_COLS + CALENDAR_COLS
    future_weather_cols = weather_columns(df, cfg) + [
        "wind100_mean",
        "wind100_cubed_mean",
        "solar_radiation_mean",
        "temp_ankara",
    ]
    future_cols = CALENDAR_COLS + future_weather_cols

    past_raw = df[past_cols].to_numpy(dtype=np.float32)
    future_raw = df[future_cols].to_numpy(dtype=np.float32)
    target_raw = df[TARGET].to_numpy(dtype=np.float32)

    # Valid origins t require [t - lookback + 1 .. t] and [t + 1 .. t + horizon]
    all_origins = np.arange(lookback - 1, len(df) - horizon, dtype=np.int64)
    ratios = cfg["features"]["split_ratios"]
    n = len(all_origins)
    train_end = int(n * ratios["train"])
    val_end = int(n * (ratios["train"] + ratios["val"]))

    split_origins = {
        "train": all_origins[:train_end],
        "val": all_origins[min(train_end + horizon, val_end) : val_end],
        "test": all_origins[min(val_end + horizon, n) :],
    }

    # Fit scalers strictly on rows observed inside the training partition (<= last train origin)
    train_max_row = int(split_origins["train"][-1]) + 1
    if fitted_scalers is None:
        past_scaler = StandardScaler().fit(past_raw[:train_max_row])
        future_scaler = StandardScaler().fit(future_raw[:train_max_row])
        target_mean = float(target_raw[:train_max_row].mean())
        target_std = float(target_raw[:train_max_row].std())
    else:
        past_scaler = fitted_scalers["past_scaler"]
        future_scaler = fitted_scalers["future_scaler"]
        target_mean = float(fitted_scalers["target_mean"])
        target_std = float(fitted_scalers["target_std"])

    past_scaled = past_scaler.transform(past_raw).astype(np.float32)
    future_scaled = future_scaler.transform(future_raw).astype(np.float32)
    target_scaled = ((target_raw - target_mean) / target_std).astype(np.float32)

    return SequenceBundle(
        past_scaled=past_scaled,
        future_scaled=future_scaled,
        target_raw=target_raw,
        target_scaled=target_scaled,
        timestamps=df.index,
        past_cols=past_cols,
        future_cols=future_cols,
        past_scaler=past_scaler,
        future_scaler=future_scaler,
        target_mean=target_mean,
        target_std=target_std,
        split_origins=split_origins,
    )
