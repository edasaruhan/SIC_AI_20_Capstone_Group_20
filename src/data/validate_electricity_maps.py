"""Validate the EPİAŞ + IPCC carbon intensity series against Electricity Maps (zone TR).

Milestone M1 criterion: average difference under 5%.
Comparison uses Electricity Maps *life-cycle* intensity, which is methodologically
consistent with the IPCC AR5 lifecycle emission factors used for our target.

Usage:
    python -m src.data.validate_electricity_maps
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.utils.config import ROOT, load_config, path_from_config

TZ = "Europe/Istanbul"
EM_LIFECYCLE_COL = "Carbon intensity gCO₂eq/kWh (Life cycle)"
EM_DIRECT_COL = "Carbon intensity gCO₂eq/kWh (direct)"


def load_electricity_maps(years: list[int]) -> pd.DataFrame:
    frames = []
    em_dir = path_from_config("electricity_maps_dir")
    for year in years:
        matches = sorted(em_dir.glob(f"*TR-{year}-hourly.csv"))
        if not matches:
            raise FileNotFoundError(f"No Electricity Maps hourly CSV for {year} in {em_dir}")
        frames.append(pd.read_csv(matches[-1]))
    em = pd.concat(frames, ignore_index=True)
    em["date"] = pd.to_datetime(em["Datetime (UTC)"], utc=True).dt.tz_convert(TZ)
    em = em.set_index("date").sort_index()
    return em.rename(columns={EM_LIFECYCLE_COL: "em_lifecycle", EM_DIRECT_COL: "em_direct",
                              "Data estimated": "em_estimated"})


def metrics(ours: pd.Series, ref: pd.Series) -> dict:
    err = ours - ref
    return {
        "hours": int(len(ours)),
        "mean_ours": round(float(ours.mean()), 2),
        "mean_electricity_maps": round(float(ref.mean()), 2),
        "average_difference_pct": round(float((ours.mean() - ref.mean()) / ref.mean() * 100), 2),
        "mae": round(float(err.abs().mean()), 2),
        "rmse": round(float(np.sqrt((err ** 2).mean())), 2),
        "mape_pct": round(float((err.abs() / ref).mean() * 100), 2),
        "bias": round(float(err.mean()), 2),
        "pearson_r": round(float(ours.corr(ref)), 4),
    }


def plot_validation(df: pd.DataFrame, fig_dir) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    ax = axes[0]
    ax.hexbin(df["em_lifecycle"], df["carbon_intensity"], gridsize=60, cmap="viridis", mincnt=1)
    lims = [df[["em_lifecycle", "carbon_intensity"]].min().min(), df[["em_lifecycle", "carbon_intensity"]].max().max()]
    ax.plot(lims, lims, "r--", lw=1, label="y = x")
    ax.set_xlabel("Electricity Maps life-cycle CI (gCO2eq/kWh)")
    ax.set_ylabel("EPİAŞ + IPCC CI (gCO2eq/kWh)")
    ax.set_title("Hourly agreement")
    ax.legend()

    ax = axes[1]
    monthly = df[["carbon_intensity", "em_lifecycle"]].resample("MS").mean()
    ax.plot(monthly.index, monthly["carbon_intensity"], marker="o", label="EPİAŞ + IPCC (ours)")
    ax.plot(monthly.index, monthly["em_lifecycle"], marker="s", label="Electricity Maps TR")
    ax.set_title("Monthly mean carbon intensity")
    ax.set_ylabel("gCO2eq/kWh")
    ax.tick_params(axis="x", rotation=30)
    ax.legend()

    ax = axes[2]
    week = df.loc["2024-07-01":"2024-07-14"]
    ax.plot(week.index, week["carbon_intensity"], label="EPİAŞ + IPCC (ours)")
    ax.plot(week.index, week["em_lifecycle"], label="Electricity Maps TR", alpha=0.8)
    ax.set_title("Two-week hourly sample (July 2024)")
    ax.set_ylabel("gCO2eq/kWh")
    ax.tick_params(axis="x", rotation=30)
    ax.legend()

    fig.tight_layout()
    fig.savefig(fig_dir / "validation_electricity_maps.png", dpi=150)
    plt.close(fig)


def main() -> None:
    cfg = load_config()
    data = pd.read_parquet(path_from_config("processed_dir") / "hourly_dataset.parquet")
    years = sorted(data.index.year.unique().tolist())
    em = load_electricity_maps(years)

    df = data[["carbon_intensity"]].join(em[["em_lifecycle", "em_direct", "em_estimated"]], how="inner").dropna()

    results = {
        "overall": metrics(df["carbon_intensity"], df["em_lifecycle"]),
        "by_year": {str(y): metrics(g["carbon_intensity"], g["em_lifecycle"])
                    for y, g in df.groupby(df.index.year)},
        "em_estimated_hours": int(df["em_estimated"].sum()),
    }
    avg_diff = abs(results["overall"]["average_difference_pct"])
    results["m1_average_difference_under_5pct"] = bool(avg_diff < 5)

    fig_dir = ROOT / "reports" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    plot_validation(df, fig_dir)
    (ROOT / "reports" / "validation_metrics.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(results, indent=2, ensure_ascii=False))
    print("Figure -> reports/figures/validation_electricity_maps.png")


if __name__ == "__main__":
    main()
