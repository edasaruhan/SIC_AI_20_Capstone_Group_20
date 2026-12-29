"""Thermal-Aware Carbon, Cooling (PUE) & Water (WUE) Nexus for Turkiye AI Data Centers.

Addresses a critical real-world blind spot in standard grid-only carbon schedulers:
    Total Facility Emissions(t) = IT_Power * PUE(T_ambient, t) * Grid_CI(t)
    Total Facility Cost(t)      = IT_Power * PUE(T_ambient, t) * PTF(t)
    Total Water Evaporated(t)   = IT_Power * WUE(T_ambient, t)

In Turkiye's continental/Mediterranean summer afternoons (32-40 C in Ankara, Konya, Izmir),
midday solar lowers Grid CI(t) while ambient heat drives up cooling PUE and evaporative
water consumption (WUE). This module uses real 2025 hourly EPİAŞ generation, EPİAŞ PTF,
and Open-Meteo multi-city temperature data (8,760 hours) to quantify:
  1. The Summer Midday Cooling Paradox (Grid-Only vs. Thermal-Aware facility scheduling).
  2. Multi-city comparison across Ankara, Izmir, and Konya.
  3. Water-Carbon-Cost nexus comparing Legacy Evaporative Air-Cooled Tier-3 DCs vs.
     Modern Direct-to-Chip Liquid-Cooled NVL72 + Closed-Loop Dry-Cooler AI DCs (Net-0 Water).

Usage:
    python -m src.analysis.thermal_water_nexus
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.scheduler.multi_objective import schedule_carbon_cost
from src.scheduler.policies import JobSpec, schedule_immediate, schedule_pause_resume
from src.utils.config import ROOT, load_config

REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

CoolingArch = Literal["air_evaporative", "liquid_dry_cooler"]

CITIES = {
    "ankara": {"label": "Ankara (İç Anadolu)", "temp_col": "ankara_temperature_2m"},
    "izmir": {"label": "İzmir (Ege)", "temp_col": "izmir_temperature_2m"},
    "konya": {"label": "Konya (GES Koridoru)", "temp_col": "konya_temperature_2m"},
}


def compute_pue(temp_c: np.ndarray | float, arch: CoolingArch = "air_evaporative") -> np.ndarray:
    """Thermodynamic ambient-temperature PUE model calibrated to ASHRAE A1/A2 vs. W45.

    - air_evaporative (Legacy Chilled-Water + Cooling Tower Tier-3 DC):
        Free cooling below 12 C (PUE 1.18), economizer blend 12-22 C, full mechanical
        chiller + tower above 22 C reaching ~1.58 at 38 C.
    - liquid_dry_cooler (Modern Direct-to-Chip 45 C Warm-Water NVL72 + Closed-Loop Dry Cooler):
        Dry cooler rejects heat to outdoor air with zero evaporation up to ~32 C (PUE 1.07-1.15),
        engaging trim chiller above 32 C (reaching ~1.25 at 38 C).
    """
    t = np.asarray(temp_c, dtype=float)
    if arch == "liquid_dry_cooler":
        pue = (
            1.07
            + 0.0055 * np.clip(t - 18.0, 0.0, 14.0)
            + 0.0165 * np.maximum(0.0, t - 32.0)
            + 0.0003 * np.maximum(0.0, t - 34.0) ** 2
        )
        return np.clip(pue, 1.07, 1.32)

    pue = (
        1.18
        + 0.0110 * np.clip(t - 12.0, 0.0, 10.0)
        + 0.0175 * np.maximum(0.0, t - 22.0)
        + 0.00035 * np.maximum(0.0, t - 26.0) ** 2
    )
    return np.clip(pue, 1.18, 1.68)


def compute_wue_liters_per_kwh(
    temp_c: np.ndarray | float, arch: CoolingArch = "air_evaporative"
) -> np.ndarray:
    """Water Usage Effectiveness (WUE, Liters evaporated per IT kWh).

    - air_evaporative: evaporative cooling tower + blowdown rises from 0.15 L/kWh in winter
      to ~1.60 L/kWh on 38 C Turkish summer afternoons (ASHRAE / LBNL range).
    - liquid_dry_cooler: closed-loop dry cooler requires 0.00 L/kWh (Net-Zero Water).
    """
    t = np.asarray(temp_c, dtype=float)
    if arch == "liquid_dry_cooler":
        return np.zeros_like(t, dtype=float)
    wue = 0.15 + 0.044 * np.maximum(0.0, t - 10.0) + 0.0014 * np.maximum(0.0, t - 24.0) ** 2
    return np.clip(wue, 0.15, 2.20)


def simulate_city_thermal_nexus(
    df_2025: pd.DataFrame,
    temp_col: str,
    arch: CoolingArch,
    duration_hours: int = 8,
    deadline_hours: int = 48,
    step_hours: int = 6,
    power_it_kw: float = 1000.0,
) -> dict:
    """Simulate full-year & seasonal scheduling for Grid-Only vs. Thermal-Aware vs. Thermal+PTF."""
    ci = df_2025["carbon_intensity"].to_numpy(dtype=float)
    ptf = df_2025["ptf_try_mwh"].to_numpy(dtype=float)
    temp = df_2025[temp_col].to_numpy(dtype=float)
    months = df_2025.index.month.to_numpy()

    pue = compute_pue(temp, arch=arch)
    wue = compute_wue_liters_per_kwh(temp, arch=arch)

    # Effective facility intensity per IT kWh = PUE(T) * CI(t) and PUE(T) * PTF(t)
    eff_ci = pue * ci
    eff_ptf = pue * ptf

    job = JobSpec(
        duration_hours=duration_hours,
        deadline_hours=deadline_hours,
        power_kw=power_it_kw,
        min_block_hours=2,
        pause_overhead_pct=0.02,
    )

    records = []
    n = len(df_2025)
    for start in range(0, n - deadline_hours, step_hours):
        sl = slice(start, start + deadline_hours)
        ci_w = ci[sl]
        ptf_w = ptf[sl]
        pue_w = pue[sl]
        wue_w = wue[sl]
        eff_ci_w = eff_ci[sl]
        eff_ptf_w = eff_ptf[sl]
        # Operational Day-Ahead PTF (24h known + 24h persistence)
        ptf_fc_w = np.concatenate([ptf_w[:24], ptf_w[:24]]) if deadline_hours == 48 else ptf_w
        eff_ptf_fc_w = pue_w * ptf_fc_w

        # 1. Baseline: Immediate execution
        r_imm = schedule_immediate(ci_w, job, ci_w)
        # 2. Standard Grid-Only Carbon Scheduler (optimizes Grid CI(t) only!)
        r_grid = schedule_pause_resume(ci_w, job, ci_w)
        # 3. Thermal-Aware Facility Carbon Scheduler (optimizes PUE(T) * CI(t))
        r_therm = schedule_pause_resume(eff_ci_w, job, eff_ci_w)
        # 4. Thermal + PTF Win-Win Scheduler (alpha=0.70 on PUE*CI and PUE*PTF)
        r_joint = schedule_carbon_cost(
            eff_ci_w,
            eff_ptf_fc_w,
            job,
            carbon_weight=0.70,
            policy="pause_resume",
            actual_ci=eff_ci_w,
            actual_ptf_try=eff_ptf_w,
        )

        def eval_metrics(active_hours: list[int], num_pauses: int) -> dict:
            idx = np.asarray(active_hours, dtype=int)
            overhead_mult = 1.0 + (num_pauses * job.pause_overhead_pct) / max(len(idx), 1)
            it_kwh = power_it_kw * len(idx) * overhead_mult
            fac_kwh = float(np.sum(pue_w[idx]) * power_it_kw * overhead_mult)
            fac_co2_kg = float(np.sum(eff_ci_w[idx]) * power_it_kw * overhead_mult / 1000.0)
            fac_cost_try = float(np.sum(eff_ptf_w[idx]) * (power_it_kw / 1000.0) * overhead_mult)
            water_l = float(np.sum(wue_w[idx]) * power_it_kw * overhead_mult)
            mean_pue = float(np.mean(pue_w[idx]))
            mean_temp = float(np.mean(temp[sl][idx]))
            return {
                "it_kwh": it_kwh,
                "fac_kwh": fac_kwh,
                "fac_co2_kg": fac_co2_kg,
                "fac_cost_try": fac_cost_try,
                "water_l": water_l,
                "mean_pue": mean_pue,
                "mean_temp": mean_temp,
            }

        m = months[start]
        season = (
            "summer" if m in (6, 7, 8) else "winter" if m in (12, 1, 2) else "shoulder"
        )
        records.append(
            {
                "season": season,
                "imm": eval_metrics(r_imm.active_hours, 0),
                "grid_only": eval_metrics(r_grid.active_hours, r_grid.num_pauses),
                "thermal_aware": eval_metrics(r_therm.active_hours, r_therm.num_pauses),
                "thermal_ptf_winwin": eval_metrics(r_joint.active_hours, r_joint.num_pauses),
                "grid_vs_therm_diff_hours": len(
                    set(r_grid.active_hours).symmetric_difference(set(r_therm.active_hours))
                )
                // 2,
            }
        )

    def summarize(sub: list[dict]) -> dict:
        out = {"n_jobs": len(sub)}
        imm_co2 = sum(r["imm"]["fac_co2_kg"] for r in sub)
        imm_kwh = sum(r["imm"]["fac_kwh"] for r in sub)
        imm_cost = sum(r["imm"]["fac_cost_try"] for r in sub)
        imm_w = sum(r["imm"]["water_l"] for r in sub)

        for key in ("imm", "grid_only", "thermal_aware", "thermal_ptf_winwin"):
            co2 = sum(r[key]["fac_co2_kg"] for r in sub)
            kwh = sum(r[key]["fac_kwh"] for r in sub)
            cost = sum(r[key]["fac_cost_try"] for r in sub)
            wat = sum(r[key]["water_l"] for r in sub)
            mean_pue = float(np.mean([r[key]["mean_pue"] for r in sub]))
            mean_temp = float(np.mean([r[key]["mean_temp"] for r in sub]))
            out[key] = {
                "mean_pue": round(mean_pue, 4),
                "mean_temp_c": round(mean_temp, 2),
                "facility_co2_savings_pct": round((1.0 - co2 / max(imm_co2, 1e-9)) * 100.0, 2),
                "cooling_energy_savings_pct": round((1.0 - kwh / max(imm_kwh, 1e-9)) * 100.0, 2),
                "facility_cost_savings_pct": round((1.0 - cost / max(imm_cost, 1e-9)) * 100.0, 2),
                "water_savings_pct": round((1.0 - wat / max(imm_w, 1e-9)) * 100.0, 2)
                if imm_w > 0
                else 0.0,
                "mean_water_l_per_job": round(wat / max(len(sub), 1), 1),
            }

        # Direct head-to-head gain of Thermal-Aware over Grid-Only
        g_co2 = sum(r["grid_only"]["fac_co2_kg"] for r in sub)
        t_co2 = sum(r["thermal_aware"]["fac_co2_kg"] for r in sub)
        g_wat = sum(r["grid_only"]["water_l"] for r in sub)
        t_wat = sum(r["thermal_aware"]["water_l"] for r in sub)
        g_kwh = sum(r["grid_only"]["fac_kwh"] for r in sub)
        t_kwh = sum(r["thermal_aware"]["fac_kwh"] for r in sub)
        shifted_jobs_pct = (
            sum(1 for r in sub if r["grid_vs_therm_diff_hours"] > 0) / max(len(sub), 1) * 100.0
        )

        out["thermal_over_grid_only"] = {
            "extra_facility_co2_reduction_pct": round((1.0 - t_co2 / max(g_co2, 1e-9)) * 100.0, 2),
            "extra_cooling_power_reduction_pct": round((1.0 - t_kwh / max(g_kwh, 1e-9)) * 100.0, 2),
            "extra_water_reduction_pct": round((1.0 - t_wat / max(g_wat, 1e-9)) * 100.0, 2)
            if g_wat > 0
            else 0.0,
            "jobs_re_scheduled_pct": round(shifted_jobs_pct, 1),
            "temp_drop_vs_grid_only_c": round(
                out["grid_only"]["mean_temp_c"] - out["thermal_aware"]["mean_temp_c"], 2
            ),
        }
        return out

    return {
        "annual_mean_temp_c": round(float(np.mean(temp)), 2),
        "summer_p95_temp_c": round(float(np.percentile(temp[np.isin(months, [6, 7, 8])], 95)), 2),
        "annual_mean_pue": round(float(np.mean(pue)), 4),
        "annual_mean_wue_l_kwh": round(float(np.mean(wue)), 3),
        "annual": summarize(records),
        "summer_jja": summarize([r for r in records if r["season"] == "summer"]),
        "winter_djf": summarize([r for r in records if r["season"] == "winter"]),
    }


def compute_10mw_water_and_carbon_nexus(df_2025: pd.DataFrame, city_key: str = "ankara") -> dict:
    """Compute annual 10 MW Turkiye AI DC footprint across Cooling Arch x Scheduling Policy."""
    temp_col = CITIES[city_key]["temp_col"]
    it_mw = 10.0
    flex_share = 0.60
    annual_it_mwh = it_mw * 8760.0  # 87,600 MWh/year IT load

    temp = df_2025[temp_col].to_numpy(dtype=float)
    ci = df_2025["carbon_intensity"].to_numpy(dtype=float)

    evap_pue = compute_pue(temp, "air_evaporative")
    evap_wue = compute_wue_liters_per_kwh(temp, "air_evaporative")
    liq_pue = compute_pue(temp, "liquid_dry_cooler")

    # Baseline annual water & CO2 for 10 MW IT load
    evap_water_million_l_yr = float(np.mean(evap_wue) * annual_it_mwh * 1000.0 / 1e6)
    evap_base_co2_t_yr = float(np.mean(evap_pue * ci) * annual_it_mwh / 1000.0)
    liq_base_co2_t_yr = float(np.mean(liq_pue * ci) * annual_it_mwh / 1000.0)

    evap_sim = simulate_city_thermal_nexus(df_2025, temp_col, "air_evaporative")
    liq_sim = simulate_city_thermal_nexus(df_2025, temp_col, "liquid_dry_cooler")

    # Portfolio-weighted savings (60% flexible, 40% latency-critical fixed inference)
    evap_grid_water_delta_pct = evap_sim["annual"]["grid_only"]["water_savings_pct"] * flex_share
    evap_therm_water_sav_pct = evap_sim["annual"]["thermal_aware"]["water_savings_pct"] * flex_share
    evap_therm_water_saved_ml = evap_water_million_l_yr * (evap_therm_water_sav_pct / 100.0)

    evap_grid_co2_sav_t = evap_base_co2_t_yr * (
        evap_sim["annual"]["grid_only"]["facility_co2_savings_pct"] * flex_share / 100.0
    )
    evap_therm_co2_sav_t = evap_base_co2_t_yr * (
        evap_sim["annual"]["thermal_aware"]["facility_co2_savings_pct"] * flex_share / 100.0
    )
    liq_therm_co2_sav_t = liq_base_co2_t_yr * (
        liq_sim["annual"]["thermal_aware"]["facility_co2_savings_pct"] * flex_share / 100.0
    )

    return {
        "city": city_key,
        "facility_it_mw": it_mw,
        "flexible_share_pct": int(flex_share * 100),
        "legacy_air_evaporative": {
            "baseline_mean_pue": round(float(np.mean(evap_pue)), 3),
            "baseline_water_million_liters_yr": round(evap_water_million_l_yr, 2),
            "baseline_co2_tonnes_yr": round(evap_base_co2_t_yr, 1),
            "grid_only_water_change_pct": round(evap_grid_water_delta_pct, 2),
            "thermal_aware_water_saved_pct": round(evap_therm_water_sav_pct, 2),
            "thermal_aware_water_saved_million_liters_yr": round(evap_therm_water_saved_ml, 2),
            "grid_only_co2_saved_tonnes_yr": round(evap_grid_co2_sav_t, 1),
            "thermal_aware_co2_saved_tonnes_yr": round(evap_therm_co2_sav_t, 1),
        },
        "modern_nvl72_liquid_dry_cooler": {
            "baseline_mean_pue": round(float(np.mean(liq_pue)), 3),
            "baseline_water_million_liters_yr": 0.0,
            "water_eliminated_vs_evaporative_million_liters_yr": round(evap_water_million_l_yr, 2),
            "olympic_pools_saved_yr": round(evap_water_million_l_yr / 2.5, 1),
            "baseline_co2_tonnes_yr": round(liq_base_co2_t_yr, 1),
            "hardware_pue_co2_saved_tonnes_yr": round(evap_base_co2_t_yr - liq_base_co2_t_yr, 1),
            "thermal_aware_co2_saved_tonnes_yr": round(liq_therm_co2_sav_t, 1),
            "combined_hardware_plus_ai_co2_saved_tonnes_yr": round(
                (evap_base_co2_t_yr - liq_base_co2_t_yr) + liq_therm_co2_sav_t, 1
            ),
        },
    }


def compute_summer_diurnal_paradox(df_2025: pd.DataFrame, temp_col: str = "ankara_temperature_2m") -> list[dict]:
    """Hourly Summer (Jun-Aug) profile demonstrating Grid CI vs. PUE(T) & WUE(T) paradox."""
    summer = df_2025[df_2025.index.month.isin([6, 7, 8])].copy()
    summer["pue_evap"] = compute_pue(summer[temp_col].to_numpy(), "air_evaporative")
    summer["wue_evap"] = compute_wue_liters_per_kwh(summer[temp_col].to_numpy(), "air_evaporative")
    summer["pue_liq"] = compute_pue(summer[temp_col].to_numpy(), "liquid_dry_cooler")
    summer["eff_ci_evap"] = summer["pue_evap"] * summer["carbon_intensity"]
    summer["eff_ci_liq"] = summer["pue_liq"] * summer["carbon_intensity"]

    rows = []
    for h in range(24):
        sub = summer[summer.index.hour == h]
        rows.append(
            {
                "hour": h,
                "temp_c": round(float(sub[temp_col].mean()), 2),
                "grid_ci": round(float(sub["carbon_intensity"].mean()), 1),
                "pue_evap": round(float(sub["pue_evap"].mean()), 3),
                "wue_evap_l_kwh": round(float(sub["wue_evap"].mean()), 3),
                "eff_ci_evap": round(float(sub["eff_ci_evap"].mean()), 1),
                "pue_liq": round(float(sub["pue_liq"].mean()), 3),
                "eff_ci_liq": round(float(sub["eff_ci_liq"].mean()), 1),
            }
        )
    return rows


def plot_thermal_water_nexus(report: dict, out_path: Path) -> None:
    """Create crisp 3-panel publication figure for the Thermal-Carbon-Water Nexus."""
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2), dpi=200)

    # Panel A: Summer Diurnal Paradox (Ankara)
    ax = axes[0]
    diurnal = report["summer_diurnal_paradox_ankara"]
    hrs = [r["hour"] for r in diurnal]
    grid_ci = [r["grid_ci"] for r in diurnal]
    eff_ci = [r["eff_ci_evap"] for r in diurnal]
    temp_c = [r["temp_c"] for r in diurnal]

    ax.plot(hrs, grid_ci, color="#0284c7", lw=2.2, label="Grid CI (gCO2/kWh)")
    ax.plot(hrs, eff_ci, color="#dc2626", lw=2.4, label="Facility Eff. CI = PUE(T) × CI")
    ax.axvspan(12, 16, color="#f59e0b", alpha=0.14, label="Midday Heat Penalty (12-16h)")
    ax.set_xlabel("Hour of Day (TR, Summer Jun–Aug)")
    ax.set_ylabel("Carbon Intensity (gCO2eq / IT kWh)")
    ax.set_title("A) Ankara Summer Midday Paradox")
    ax.set_xticks(range(0, 24, 3))
    ax.grid(alpha=0.25)

    ax2 = ax.twinx()
    ax2.plot(hrs, temp_c, color="#d97706", ls="--", lw=1.8, label="Ankara Temp (°C)")
    ax2.set_ylabel("Ambient Temp (°C)", color="#d97706")
    ax2.tick_params(axis="y", labelcolor="#d97706")
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, fontsize=7.5, loc="lower left")

    # Panel B: Summer Scheduling Comparison (Grid-Only vs Thermal-Aware across 3 Cities)
    ax = axes[1]
    city_keys = ["ankara", "izmir", "konya"]
    city_labels = ["Ankara", "İzmir", "Konya"]
    x = np.arange(len(city_keys))
    w = 0.28
    g_co2 = [
        report["cities"][c]["air_evaporative"]["summer_jja"]["grid_only"]["facility_co2_savings_pct"]
        for c in city_keys
    ]
    t_co2 = [
        report["cities"][c]["air_evaporative"]["summer_jja"]["thermal_aware"]["facility_co2_savings_pct"]
        for c in city_keys
    ]
    g_wat = [
        report["cities"][c]["air_evaporative"]["summer_jja"]["grid_only"]["water_savings_pct"]
        for c in city_keys
    ]
    t_wat = [
        report["cities"][c]["air_evaporative"]["summer_jja"]["thermal_aware"]["water_savings_pct"]
        for c in city_keys
    ]

    b1 = ax.bar(x - w / 2, g_co2, w, color="#94a3b8", label="Grid-Only Scheduler (CO2 %)")
    b2 = ax.bar(x + w / 2, t_co2, w, color="#059669", label="Thermal-Aware Scheduler (CO2 %)")
    ax.axhline(0, color="#334155", lw=0.8)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.25, f"{h:.1f}%", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(city_labels)
    ax.set_ylabel("Summer Facility CO2 Reduction (%)")
    ax.set_title("B) Summer Facility CO2: Grid-Only vs Thermal-Aware")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", alpha=0.25)

    # Panel C: Summer Evaporative Water Impact (Grid-Only PENALIZES water; Thermal-Aware SAVES water!)
    ax = axes[2]
    b3 = ax.bar(x - w / 2, g_wat, w, color="#f59e0b", label="Grid-Only (Chases Hot Solar Noon!)")
    b4 = ax.bar(x + w / 2, t_wat, w, color="#0284c7", label="Thermal-Aware (Avoids Peak Heat)")
    ax.axhline(0, color="#0f172a", lw=1.0)
    for bar in list(b3) + list(b4):
        h = bar.get_height()
        va = "bottom" if h >= 0 else "top"
        off = 0.4 if h >= 0 else -0.4
        ax.text(bar.get_x() + bar.get_width() / 2, h + off, f"{h:+.1f}%", ha="center", va=va, fontsize=8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(city_labels)
    ax.set_ylabel("Summer Evaporative Water Savings (%)")
    ax.set_title("C) Water Nexus: Grid-Only Increases Water Use!")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", alpha=0.25)

    fig.suptitle(
        "Turkiye Thermal-Aware Carbon & Water Nexus (2025 Real EPİAŞ + Open-Meteo Data)",
        fontsize=12.5,
        fontweight="bold",
        y=1.01,
    )
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def run_thermal_water_nexus() -> dict:
    cfg = load_config()
    proc_dir = ROOT / cfg["data"]["processed_dir"]
    df_grid = pd.read_parquet(proc_dir / "hourly_dataset.parquet")
    df_ptf = pd.read_parquet(proc_dir / "hourly_ptf.parquet")
    df = df_grid.join(df_ptf, how="inner")
    df_2025 = df[df.index.year == 2025].copy()

    cities_out = {}
    for key, meta in CITIES.items():
        cities_out[key] = {
            "label": meta["label"],
            "air_evaporative": simulate_city_thermal_nexus(df_2025, meta["temp_col"], "air_evaporative"),
            "liquid_dry_cooler": simulate_city_thermal_nexus(df_2025, meta["temp_col"], "liquid_dry_cooler"),
        }

    diurnal_by_city = {
        key: compute_summer_diurnal_paradox(df_2025, meta["temp_col"])
        for key, meta in CITIES.items()
    }

    report = {
        "evaluation_year": 2025,
        "n_hours": int(len(df_2025)),
        "job_spec": {"duration_hours": 8, "deadline_hours": 48, "policy": "pause_resume"},
        "summer_diurnal_paradox_ankara": diurnal_by_city["ankara"],
        "summer_diurnal_by_city": diurnal_by_city,
        "cities": cities_out,
        "facility_10mw_ankara_nexus": compute_10mw_water_and_carbon_nexus(df_2025, "ankara"),
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_json = REPORTS_DIR / "thermal_water_nexus.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    plot_thermal_water_nexus(report, FIGURES_DIR / "adv_05_thermal_water_nexus.png")

    # Print crisp executive summary
    ank = cities_out["ankara"]["air_evaporative"]
    nex = report["facility_10mw_ankara_nexus"]
    print(f"[Thermal-Water Nexus] Saved {out_json}")
    print(
        f"  Ankara Summer (Air+Evap): Grid-Only CO2={ank['summer_jja']['grid_only']['facility_co2_savings_pct']}%, "
        f"Water={ank['summer_jja']['grid_only']['water_savings_pct']:+}% | "
        f"Thermal-Aware CO2={ank['summer_jja']['thermal_aware']['facility_co2_savings_pct']}%, "
        f"Water={ank['summer_jja']['thermal_aware']['water_savings_pct']:+}% "
        f"(+{ank['summer_jja']['thermal_over_grid_only']['extra_water_reduction_pct']}% water saved vs Grid-Only!)"
    )
    print(
        f"  10 MW Ankara Nexus: Legacy Evap uses {nex['legacy_air_evaporative']['baseline_water_million_liters_yr']}M L/yr; "
        f"NVL72 Closed-Loop eliminates 100% ({nex['modern_nvl72_liquid_dry_cooler']['olympic_pools_saved_yr']} Olympic pools/yr) "
        f"& saves {nex['modern_nvl72_liquid_dry_cooler']['combined_hardware_plus_ai_co2_saved_tonnes_yr']} tCO2/yr combined!"
    )
    return report


if __name__ == "__main__":
    run_thermal_water_nexus()
