"""Clean raw EPİAŞ generation + Open-Meteo weather and build the hourly master dataset.

Steps
-----
1. Align EPİAŞ timestamps to Europe/Istanbul and reindex to a complete hourly grid.
2. Clip small negative sensor readings (e.g. night-time solar) to zero.
3. Interpolate short gaps (<= max_interpolation_gap_hours); flag longer outages.
4. Compute hourly grid carbon intensity CI_t = sum(P_i * EF_i) / sum(P_i) using IPCC AR5
   lifecycle factors (domestic generation only; importExport is excluded).
5. Aggregate fuels into groups and compute generation shares.
6. Flag (but keep) abnormal low-generation hours, which are mostly real holiday effects.
7. Merge regional weather variables and save to data/processed/.

Usage:
    python -m src.data.preprocess
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.utils.config import ROOT, load_config, load_emission_factors, path_from_config

TZ = "Europe/Istanbul"

FUEL_GROUPS = {
    "coal": ["lignite", "blackCoal", "importCoal", "asphaltiteCoal"],
    "gas": ["naturalGas", "lng"],
    "oil": ["fueloil", "naphta"],
    "hydro_dam": ["dammedHydro"],
    "hydro_river": ["river"],
    "wind": ["wind"],
    "solar": ["sun"],
    "geothermal": ["geothermal"],
    "biomass": ["biomass"],
    "other": ["wasteheat"],
}
RENEWABLE_GROUPS = ["hydro_dam", "hydro_river", "wind", "solar", "geothermal", "biomass"]
FOSSIL_GROUPS = ["coal", "gas", "oil"]


def load_epias(cfg: dict) -> pd.DataFrame:
    start, end = cfg["data"]["date_range"]["start_date"], cfg["data"]["date_range"]["end_date"]
    path = path_from_config("epias_dir") / f"epias_rt_generation_{start}_{end}.parquet"
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"]).dt.tz_convert(TZ)
    df = df.drop(columns=["hour"]).set_index("date").sort_index()
    full_index = pd.date_range(df.index.min(), df.index.max(), freq="h", tz=TZ)
    return df.reindex(full_index)


def clean_generation(df: pd.DataFrame, source_cols: list[str], max_gap: int, report: dict) -> pd.DataFrame:
    df = df.copy()
    neg_mask = df[source_cols] < 0
    report["negative_values_clipped"] = {c: int(n) for c, n in neg_mask.sum().items() if n > 0}
    df[source_cols] = df[source_cols].clip(lower=0)

    missing_before = int(df[source_cols].isna().any(axis=1).sum())
    df[source_cols] = df[source_cols].interpolate(method="time", limit=max_gap, limit_area="inside")
    long_gap = df[source_cols].isna().any(axis=1)
    df["flag_long_gap"] = long_gap.astype(int)
    report["missing_hours_before_interpolation"] = missing_before
    report["missing_hours_after_interpolation"] = int(long_gap.sum())
    return df


def add_carbon_intensity(df: pd.DataFrame, source_cols: list[str], ef: dict[str, float]) -> pd.DataFrame:
    gen = df[source_cols]
    factors = pd.Series({c: ef[c] for c in source_cols})
    df["domestic_generation_mwh"] = gen.sum(axis=1)
    df["emissions_tco2"] = (gen * factors).sum(axis=1) / 1000.0  # MWh * g/kWh = kg -> /1000 = t
    df["carbon_intensity"] = (gen * factors).sum(axis=1) / df["domestic_generation_mwh"]
    return df


def add_fuel_groups(df: pd.DataFrame) -> pd.DataFrame:
    total = df["domestic_generation_mwh"]
    for group, cols in FUEL_GROUPS.items():
        present = [c for c in cols if c in df.columns]
        df[f"gen_{group}"] = df[present].sum(axis=1)
        df[f"share_{group}"] = df[f"gen_{group}"] / total
    df["share_renewable"] = df[[f"share_{g}" for g in RENEWABLE_GROUPS]].sum(axis=1)
    df["share_fossil"] = df[[f"share_{g}" for g in FOSSIL_GROUPS]].sum(axis=1)
    return df


def flag_anomalies(df: pd.DataFrame, report: dict) -> pd.DataFrame:
    """Flag hours whose total generation drops far below the weekly rolling median.

    These are kept in the dataset because inspection shows they coincide with national
    holidays (e.g. Kurban Bayramı) when demand collapses, which the models must learn.
    """
    rolling_median = df["domestic_generation_mwh"].rolling(169, center=True, min_periods=24).median()
    ratio = df["domestic_generation_mwh"] / rolling_median
    df["flag_low_generation"] = (ratio < 0.6).astype(int)
    flagged_days = sorted({str(d) for d in df.index[df["flag_low_generation"] == 1].date})
    report["low_generation_hours_flagged"] = int(df["flag_low_generation"].sum())
    report["low_generation_days"] = flagged_days
    return df


def load_weather(cfg: dict) -> pd.DataFrame:
    start, end = cfg["data"]["date_range"]["start_date"], cfg["data"]["date_range"]["end_date"]
    frames = []
    for region in cfg["weather_regions"]:
        path = path_from_config("weather_dir") / f"archive_{region}_{start}_{end}.parquet"
        w = pd.read_parquet(path)
        w["date"] = pd.to_datetime(w["date"]).dt.tz_convert(TZ)
        w = w.set_index("date").add_prefix(f"{region}_")
        frames.append(w)
    return pd.concat(frames, axis=1)


def main() -> None:
    cfg = load_config()
    ef = load_emission_factors()
    report: dict = {}

    raw = load_epias(cfg)
    source_cols = [c for c in ef if c in raw.columns]
    report["raw_rows"] = int(len(raw))
    report["source_columns"] = source_cols

    df = clean_generation(raw, source_cols, cfg["data"]["max_interpolation_gap_hours"], report)
    df = add_carbon_intensity(df, source_cols, ef)
    df = add_fuel_groups(df)
    df = flag_anomalies(df, report)

    weather = load_weather(cfg)
    df = df.join(weather, how="left")
    weather_missing = int(df[weather.columns].isna().sum().sum())
    df[weather.columns] = df[weather.columns].interpolate(method="time", limit_direction="both")
    report["weather_missing_values_filled"] = weather_missing

    ci = df["carbon_intensity"]
    report["carbon_intensity_summary"] = {
        "mean": round(float(ci.mean()), 2), "std": round(float(ci.std()), 2),
        "min": round(float(ci.min()), 2), "max": round(float(ci.max()), 2),
        "yearly_mean": {str(k): round(float(v), 2) for k, v in ci.groupby(ci.index.year).mean().items()},
    }
    report["final_rows"] = int(len(df))
    report["final_columns"] = int(df.shape[1])

    out_dir = path_from_config("processed_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    df.index.name = "date"
    df.to_parquet(out_dir / "hourly_dataset.parquet")

    report_path = ROOT / "reports" / "data_quality_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({k: v for k, v in report.items() if k != "low_generation_days"}, indent=2, ensure_ascii=False))
    print(f"Low-generation days: {report['low_generation_days']}")
    print(f"\nSaved {df.shape} -> data/processed/hourly_dataset.parquet")


if __name__ == "__main__":
    main()
