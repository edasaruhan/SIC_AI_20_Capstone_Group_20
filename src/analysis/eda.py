"""Exploratory data analysis of Turkiye's hourly grid carbon intensity (2023-2025).

Produces figures in reports/figures/ and a JSON of key statistics in reports/eda_summary.json.

Usage:
    python -m src.analysis.eda
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.features.build_features import add_derived_weather, calendar_features
from src.utils.config import ROOT, load_config, path_from_config

FIG_DIR = ROOT / "reports" / "figures"
SEASONS = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
           6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn", 11: "Autumn"}
FUEL_COLORS = {"coal": "#3b3b3b", "gas": "#e07b39", "oil": "#8c564b", "hydro_dam": "#1f77b4",
               "hydro_river": "#6baed6", "wind": "#2ca02c", "solar": "#f2c12e",
               "geothermal": "#d62728", "biomass": "#9467bd", "other": "#bbbbbb"}


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=150)
    plt.close(fig)


def plot_timeseries(df: pd.DataFrame) -> None:
    daily = df["carbon_intensity"].resample("D").agg(["mean", "min", "max"])
    fig, ax = plt.subplots(figsize=(14, 4.5))
    ax.fill_between(daily.index, daily["min"], daily["max"], alpha=0.25, label="Daily min–max")
    ax.plot(daily.index, daily["mean"], lw=0.8, label="Daily mean")
    ax.plot(daily.index, daily["mean"].rolling(30, center=True).mean(), lw=2, label="30-day rolling mean")
    ax.axhline(434, color="red", ls="--", lw=1, label="ETKB national avg (434)")
    ax.set_ylabel("gCO2eq/kWh")
    ax.set_title("Turkiye grid carbon intensity, 2023–2025")
    ax.legend(loc="upper right", ncol=4)
    save(fig, "eda_01_timeseries.png")


def plot_daily_profiles(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
    prof = df.groupby(["season", df.index.hour])["carbon_intensity"].mean().unstack(0)
    prof[["Winter", "Spring", "Summer", "Autumn"]].plot(ax=axes[0], marker="o", ms=3)
    axes[0].set_xlabel("Hour of day (UTC+3)")
    axes[0].set_ylabel("Mean gCO2eq/kWh")
    axes[0].set_title("Average daily profile by season")

    heat = df.pivot_table(index=df.index.hour, columns=df.index.month, values="carbon_intensity", aggfunc="mean")
    sns.heatmap(heat, ax=axes[1], cmap="RdYlGn_r", cbar_kws={"label": "gCO2eq/kWh"})
    axes[1].set_xlabel("Month")
    axes[1].set_ylabel("Hour of day")
    axes[1].set_title("Mean carbon intensity: hour × month")
    save(fig, "eda_02_daily_profiles.png")


def plot_fuel_mix(df: pd.DataFrame) -> None:
    groups = list(FUEL_COLORS)
    monthly = df[[f"gen_{g}" for g in groups]].resample("MS").sum()
    shares = monthly.div(monthly.sum(axis=1), axis=0) * 100
    shares.columns = groups
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.8))
    axes[0].stackplot(shares.index, shares.T.values, labels=groups, colors=[FUEL_COLORS[g] for g in groups])
    axes[0].set_ylabel("% of domestic generation")
    axes[0].set_title("Monthly generation mix")
    axes[0].legend(loc="upper left", bbox_to_anchor=(1, 1), fontsize=8)
    axes[0].set_ylim(0, 100)

    hourly = df.groupby(df.index.hour)[[f"gen_{g}" for g in groups]].mean()
    hourly.columns = groups
    axes[1].stackplot(hourly.index, hourly.T.values, colors=[FUEL_COLORS[g] for g in groups])
    ax2 = axes[1].twinx()
    ax2.plot(hourly.index, df.groupby(df.index.hour)["carbon_intensity"].mean(), color="red", lw=2.5,
             label="Carbon intensity")
    ax2.set_ylabel("gCO2eq/kWh", color="red")
    axes[1].set_xlabel("Hour of day")
    axes[1].set_ylabel("Mean generation (MWh)")
    axes[1].set_title("Average hourly mix vs carbon intensity")
    save(fig, "eda_03_fuel_mix.png")


def plot_day_types(df: pd.DataFrame) -> None:
    day_type = np.select([df["is_bayram"] == 1, df["is_holiday"] == 1, df["is_weekend"] == 1],
                         ["Bayram", "Other holiday", "Weekend"], "Weekday")
    prof = df.groupby([day_type, df.index.hour])["carbon_intensity"].mean().unstack(0)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    prof.plot(ax=ax, marker="o", ms=3)
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Mean gCO2eq/kWh")
    ax.set_title("Daily profile by day type")
    save(fig, "eda_04_day_types.png")


def plot_weather_relationships(df: pd.DataFrame) -> pd.Series:
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
    sample = df.sample(6000, random_state=0)
    axes[0].scatter(sample["wind100_mean"], sample["carbon_intensity"], s=3, alpha=0.3)
    axes[0].set_xlabel("Mean 100m wind speed, wind regions (km/h)")
    axes[0].set_ylabel("gCO2eq/kWh")
    axes[0].set_title("Wind vs carbon intensity")
    day = sample[sample["solar_radiation_mean"] > 0]
    axes[1].scatter(day["solar_radiation_mean"], day["carbon_intensity"], s=3, alpha=0.3, color="orange")
    axes[1].set_xlabel("Konya shortwave radiation (W/m²)")
    axes[1].set_title("Solar radiation vs carbon intensity (daylight)")

    cols = ["share_renewable", "share_wind", "share_solar", "share_hydro_dam", "share_coal", "share_gas",
            "domestic_generation_mwh", "wind100_mean", "solar_radiation_mean", "temp_ankara",
            "konya_cloud_cover"]
    corr = df[cols].corrwith(df["carbon_intensity"]).sort_values()
    corr.plot.barh(ax=axes[2], color=["#2ca02c" if v < 0 else "#d62728" for v in corr])
    axes[2].set_title("Pearson correlation with carbon intensity")
    save(fig, "eda_05_weather_relationships.png")
    return corr


def plot_autocorrelation(df: pd.DataFrame) -> dict:
    ci = df["carbon_intensity"]
    lags = range(1, 337)
    acf = [ci.autocorr(l) for l in lags]
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.bar(lags, acf, width=1.0)
    for l in (24, 48, 72, 168):
        ax.axvline(l, color="red", ls=":", lw=1)
    ax.set_xlabel("Lag (hours)")
    ax.set_ylabel("Autocorrelation")
    ax.set_title("Carbon intensity autocorrelation (red: 24h, 48h, 72h, 168h)")
    save(fig, "eda_06_autocorrelation.png")
    return {f"lag_{l}h": round(acf[l - 1], 3) for l in (1, 24, 48, 72, 168)}


def plot_distribution(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for year, g in df.groupby(df.index.year):
        sns.kdeplot(g["carbon_intensity"], ax=ax, label=str(year), fill=True, alpha=0.2)
    ax.set_xlabel("gCO2eq/kWh")
    ax.set_title("Distribution of hourly carbon intensity by year")
    ax.legend()
    save(fig, "eda_07_distribution.png")


def main() -> None:
    cfg = load_config()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    df = pd.read_parquet(path_from_config("processed_dir") / "hourly_dataset.parquet")
    df = add_derived_weather(df, cfg)
    df = df.join(calendar_features(df.index))
    df["season"] = df.index.month.map(SEASONS)

    plot_timeseries(df)
    plot_daily_profiles(df)
    plot_fuel_mix(df)
    plot_day_types(df)
    corr = plot_weather_relationships(df)
    acf = plot_autocorrelation(df)
    plot_distribution(df)

    ci = df["carbon_intensity"]
    daily = ci.resample("D")
    hourly_profile = ci.groupby(ci.index.hour).mean()
    summary = {
        "mean_daily_swing_gco2": round(float((daily.max() - daily.min()).mean()), 1),
        "mean_daily_swing_pct_of_daily_max": round(float(((daily.max() - daily.min()) / daily.max()).mean() * 100), 1),
        "cleanest_hour_avg": int(hourly_profile.idxmin()),
        "dirtiest_hour_avg": int(hourly_profile.idxmax()),
        "seasonal_mean": {k: round(float(v), 1) for k, v in df.groupby("season")["carbon_intensity"].mean().items()},
        "correlation_with_ci": {k: round(float(v), 3) for k, v in corr.items()},
        "autocorrelation": acf,
        "mean_renewable_share_pct": round(float(df["share_renewable"].mean() * 100), 1),
    }
    (ROOT / "reports" / "eda_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Figures saved to {FIG_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
