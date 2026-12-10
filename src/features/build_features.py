"""Feature engineering for multi-horizon (24h / 48h / 72h) carbon intensity forecasting.

Framing (direct multi-horizon forecasting)
------------------------------------------
At forecast origin t we predict CI(t + h). Every feature is built so it only uses
information available at time t, except "known future" covariates (calendar and
weather at t + h). In production the weather comes from a weather *forecast*; here we
use reanalysis as a proxy, which is a documented optimistic assumption that is later
tested with Open-Meteo's historical-forecast archive.

Feature groups (Concept Note §4.2)
1. Lags of CI and fuel shares at 1, 2, 24, 48, 168 h
2. Rolling mean / std / min / max over 24 h and 168 h (windows end at t)
3. Calendar: sin/cos hour, day-of-week, day-of-year, weekend and Turkish holiday flags
4. Weather: solar radiation, wind speed (10m/100m), cloud cover, temperature

Usage:
    python -m src.features.build_features
"""

from __future__ import annotations

import holidays
import numpy as np
import pandas as pd

from src.utils.config import load_config, path_from_config

TARGET = "carbon_intensity"
LAG_COLUMNS = [TARGET, "share_renewable", "share_coal", "share_gas", "share_wind", "share_solar",
               "share_hydro_dam", "domestic_generation_mwh"]
ROLLING_COLUMNS = [TARGET, "share_renewable", "domestic_generation_mwh"]


def turkish_holiday_dates(years: list[int]) -> tuple[set, set]:
    """Return (all public holiday dates, religious bayram dates incl. half-day eves)."""
    tr = holidays.Turkey(years=years)
    all_days, bayram_days = set(), set()
    for day, name in tr.items():
        all_days.add(day)
        if any(k in name.lower() for k in ("ramazan", "kurban", "ramadan", "sacrifice", "eid")):
            bayram_days.add(day)
    return all_days, bayram_days


def seasonal_lag(horizon: int, period: int) -> int:
    """Shift (relative to origin t) that returns CI at t+h - k*period, the latest such value <= t."""
    return period * int(np.ceil(horizon / period)) - horizon


def calendar_features(index: pd.DatetimeIndex, prefix: str = "") -> pd.DataFrame:
    years = sorted(set(index.year) | {index.year.max() + 1})
    holiday_days, bayram_days = turkish_holiday_dates(years)
    dates = index.date
    hour, dow, doy = index.hour, index.day_of_week, index.day_of_year
    feats = pd.DataFrame(index=index)
    feats["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    feats["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    feats["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    feats["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    feats["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    feats["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    feats["is_weekend"] = (dow >= 5).astype(int)
    feats["is_holiday"] = pd.Series(dates, index=index).isin(holiday_days).astype(int).values
    feats["is_bayram"] = pd.Series(dates, index=index).isin(bayram_days).astype(int).values
    return feats.add_prefix(prefix)


def weather_columns(df: pd.DataFrame, cfg: dict) -> list[str]:
    regions = list(cfg["weather_regions"])
    return [c for c in df.columns if any(c.startswith(f"{r}_") for r in regions)]


def add_derived_weather(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Aggregate regional weather into national renewable-resource proxies."""
    wind_regions = [r for r, v in cfg["weather_regions"].items() if v["role"] == "wind"]
    solar_regions = [r for r, v in cfg["weather_regions"].items() if v["role"] == "solar"]
    df["wind100_mean"] = df[[f"{r}_wind_speed_100m" for r in wind_regions]].mean(axis=1)
    df["wind100_cubed_mean"] = (df[[f"{r}_wind_speed_100m" for r in wind_regions]] ** 3).mean(axis=1)
    df["solar_radiation_mean"] = df[[f"{r}_shortwave_radiation" for r in solar_regions]].mean(axis=1)
    df["temp_ankara"] = df["ankara_temperature_2m"]
    return df


def build_origin_features(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Features known at forecast origin t (lags, rolling stats, current calendar & weather)."""
    fcfg = cfg["features"]
    feats = pd.DataFrame(index=df.index)
    feats[TARGET] = df[TARGET]

    for col in LAG_COLUMNS:
        for lag in fcfg["lags_hours"]:
            feats[f"{col}_lag{lag}"] = df[col].shift(lag)

    for col in ROLLING_COLUMNS:
        for w in fcfg["rolling_windows_hours"]:
            roll = df[col].rolling(w, min_periods=w)  # window ends at t (inclusive): no future data
            feats[f"{col}_roll{w}_mean"] = roll.mean()
            feats[f"{col}_roll{w}_std"] = roll.std()
            feats[f"{col}_roll{w}_min"] = roll.min()
            feats[f"{col}_roll{w}_max"] = roll.max()

    feats = feats.join(calendar_features(df.index, prefix="origin_"))
    return feats


def make_supervised(df: pd.DataFrame, origin_feats: pd.DataFrame, horizon: int, cfg: dict) -> pd.DataFrame:
    """Direct-strategy dataset for one horizon: origin features + known-future covariates at t+h."""
    out = origin_feats.copy()
    future_index = df.index + pd.Timedelta(hours=horizon)

    future_cal = calendar_features(future_index, prefix="target_")
    future_cal.index = df.index
    out = out.join(future_cal)

    weather_cols = weather_columns(df, cfg) + ["wind100_mean", "wind100_cubed_mean",
                                                "solar_radiation_mean", "temp_ankara"]
    future_weather = df[weather_cols].shift(-horizon).add_prefix("target_")
    out = out.join(future_weather)

    # Seasonal-naive references (also used as features): the most recent CI observed at or before t
    # for the same hour-of-day / hour-of-week as the target time t+h.
    out["ci_same_hour_last_day"] = df[TARGET].shift(seasonal_lag(horizon, 24))
    out["ci_same_hour_last_week"] = df[TARGET].shift(seasonal_lag(horizon, 168))

    out["target"] = df[TARGET].shift(-horizon)
    out["horizon"] = horizon
    return out.dropna()


def time_ordered_split(
    data: pd.DataFrame, cfg: dict, embargo_hours: int = 0
) -> dict[str, pd.DataFrame]:
    """Chronological 70/15/15 split on forecast origin time (no shuffling).

    When ``embargo_hours > 0``, drops ``embargo_hours`` rows after the train and val
    boundaries so no target timestamp ``t + h`` in an earlier split overlaps the next.
    """
    ratios = cfg["features"]["split_ratios"]
    n = len(data)
    train_end = int(n * ratios["train"])
    val_end = int(n * (ratios["train"] + ratios["val"]))
    val_start = min(train_end + embargo_hours, val_end)
    test_start = min(val_end + embargo_hours, n)
    return {
        "train": data.iloc[:train_end],
        "val": data.iloc[val_start:val_end],
        "test": data.iloc[test_start:],
    }


def main() -> None:
    cfg = load_config()
    df = pd.read_parquet(path_from_config("processed_dir") / "hourly_dataset.parquet")
    df = add_derived_weather(df, cfg)
    origin = build_origin_features(df, cfg)

    out_dir = path_from_config("processed_dir")
    for h in cfg["features"]["horizons_hours"]:
        sup = make_supervised(df, origin, h, cfg)
        sup.to_parquet(out_dir / f"features_h{h}.parquet")
        splits = time_ordered_split(sup, cfg)
        ranges = ", ".join(f"{k}: {v.index.min():%Y-%m-%d}→{v.index.max():%Y-%m-%d} ({len(v)})"
                           for k, v in splits.items())
        print(f"h={h:>2}: {sup.shape[0]} rows x {sup.shape[1] - 2} features | {ranges}")


if __name__ == "__main__":
    main()
