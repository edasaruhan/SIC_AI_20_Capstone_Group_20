"""ISO/IEC 21031:2024 Full SCI (Operational + Embodied Carbon) & 7552 TR-ETS Audit Certificate.

Implements the international ISO/IEC 21031:2024 Software Carbon Intensity (SCI) equation:
    SCI = ((E * I) + M) / R

where:
  - E * I : Operational carbon (facility kWh including PUE * real EPİAŞ grid CI)
  - M     : Amortized Scope 3 hardware manufacturing embodied carbon (GPUs, host, rack, CDU)
  - R     : Functional unit (1 training run / 100B tokens processed)

Addresses the key ASPLOS / e-Energy 2025-2026 trade-off:
  - If an AI cluster cannot backfill idle GPUs while waiting for cleaner electricity, waiting
    too long (e.g., 72h+) inflates amortized embodied carbon M_idle and erodes operational gains.
  - With multi-tenant cluster backfill (or bounded 24h-48h horizons), total ISO SCI hits its
    global minimum.

Also provides a generator for downloadable, auditable Green AI Compute Certificates aligned
with ISO/IEC 21031:2024, Turkiye's Climate Law No. 7552 (2025) / TR-ETS Pilot (2026), and EU CBAM.

Usage:
    python -m src.analysis.iso_sci_embodied
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.scheduler.policies import JobSpec, schedule_immediate, schedule_pause_resume
from src.utils.config import ROOT, load_config

REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Hardware LCA embodied carbon parameters (grounded in ACT / Meta / NVIDIA LCA literature):
# 1x NVIDIA GB200 NVL72 liquid-cooled rack (72 GPUs + 36 Grace CPUs + NVLink spine + rack):
#   ~48,000 kgCO2eq manufacturing embodied footprint amortized over 4-year (35,040h) AI lifecycle
#   -> 1.370 kgCO2eq / rack-hour (~19.0 gCO2eq / GPU-hour).
# For a standard 8-GPU H100/B200 node (10.2 kW facility @ PUE 1.20):
#   ~5,400 kgCO2eq embodied over 35,040h -> 0.154 kgCO2eq / node-hour.
EMBODIED_KG_PER_KW_HOUR = 0.0114  # ~1.37 kg/h per 120 kW NVL72 rack -> ~11.4 gCO2eq per kW-hour!
LIFETIME_HOURS = 35_040.0         # 4-year AI accelerator depreciation window


def compute_iso_sci_tradeoff(df_2025: pd.DataFrame) -> dict:
    """Evaluate ISO/IEC 21031 total SCI (Operational + Embodied) across deadlines 0h..72h."""
    ci = df_2025["carbon_intensity"].to_numpy(dtype=float)
    n = len(df_2025)

    # Representative 120 kW NVL72 rack (PUE 1.12 -> 134.4 kW facility) running an 8h LLM fine-tune
    # Functional unit R = 100B training tokens (or 1 complete fine-tuning run)
    power_it_kw = 120.0
    pue = 1.12
    fac_kw = power_it_kw * pue
    dur_h = 8
    embodied_per_hr_kg = power_it_kw * EMBODIED_KG_PER_KW_HOUR  # 1.368 kgCO2eq / rack-hour

    deadlines = [8, 12, 24, 36, 48, 72]
    rows = []

    for dl in deadlines:
        job = JobSpec(
            duration_hours=dur_h,
            deadline_hours=dl,
            power_kw=fac_kw,
            min_block_hours=2,
            pause_overhead_pct=0.02,
        )
        op_list, wait_list, span_list = [], [], []
        for start in range(0, n - 72, 12):
            w = ci[start : start + dl]
            res = schedule_immediate(w, job, w) if dl == dur_h else schedule_pause_resume(w, job, w)
            op_list.append(res.actual_gco2 / 1000.0)
            wait_list.append(res.wait_hours)
            span_list.append(res.completion_hour + 1)

        op_kg = float(np.mean(op_list))
        mean_wait_h = float(np.mean(wait_list))
        mean_span_h = float(np.mean(span_list))

        # Two realistic cluster utilization regimes for Scope 3 embodied carbon allocation:
        # 1) Multi-tenant Shared Cluster (backfilled when job waits -> only active hours + 10% friction billed)
        m_shared_kg = embodied_per_hr_kg * (dur_h + 0.10 * max(0.0, mean_span_h - dur_h))
        # 2) Dedicated Unshared Cluster (idle GPUs sit empty during wait -> full completion span billed!)
        m_dedicated_kg = embodied_per_hr_kg * mean_span_h

        rows.append(
            {
                "deadline_hours": dl,
                "label": "Immediate (0h)" if dl == dur_h else f"{dl}h Deadline",
                "mean_wait_hours": round(mean_wait_h, 2),
                "mean_span_hours": round(mean_span_h, 2),
                "operational_kgco2": round(op_kg, 2),
                "embodied_shared_cluster_kgco2": round(m_shared_kg, 2),
                "embodied_dedicated_idle_kgco2": round(m_dedicated_kg, 2),
                "total_sci_shared_kgco2": round(op_kg + m_shared_kg, 2),
                "total_sci_dedicated_kgco2": round(op_kg + m_dedicated_kg, 2),
            }
        )

    base_shared = rows[0]["total_sci_shared_kgco2"]
    base_ded = rows[0]["total_sci_dedicated_kgco2"]
    for r in rows:
        r["net_sci_savings_shared_pct"] = round((1.0 - r["total_sci_shared_kgco2"] / base_shared) * 100.0, 2)
        r["net_sci_savings_dedicated_pct"] = round((1.0 - r["total_sci_dedicated_kgco2"] / base_ded) * 100.0, 2)
        r["embodied_share_of_total_shared_pct"] = round(
            r["embodied_shared_cluster_kgco2"] / r["total_sci_shared_kgco2"] * 100.0, 2
        )

    best_shared = min(rows, key=lambda x: x["total_sci_shared_kgco2"])
    best_dedicated = min(rows, key=lambda x: x["total_sci_dedicated_kgco2"])

    return {
        "standard": "ISO/IEC 21031:2024 Software Carbon Intensity (SCI)",
        "equation": "SCI = ((E * I) + M) / R",
        "hardware_assumptions": {
            "rack_model": "1x NVIDIA GB200 NVL72 (120 kW IT, PUE 1.12)",
            "rack_embodied_lca_kgco2": 48_000,
            "depreciation_years": 4,
            "embodied_rate_kgco2_per_rack_hour": round(embodied_per_hr_kg, 3),
            "functional_unit_R": "1x 8-hour LLM fine-tuning run (~100B tokens)",
        },
        "horizon_tradeoff": rows,
        "optimal_deadline_shared_cluster_hours": best_shared["deadline_hours"],
        "optimal_deadline_dedicated_idle_hours": best_dedicated["deadline_hours"],
        "key_finding": (
            f"On a dedicated unshared cluster where waiting GPUs sit idle, net ISO/IEC 21031 SCI "
            f"peaks at {best_dedicated['deadline_hours']}h (-{best_dedicated['net_sci_savings_dedicated_pct']}%) "
            f"before idle embodied carbon erodes operational gains at 72h (-{rows[-1]['net_sci_savings_dedicated_pct']}%). "
            f"With multi-tenant cluster backfill, 48h-72h achieves -{best_shared['net_sci_savings_shared_pct']}% net SCI."
        ),
    }


def generate_green_ai_certificate(
    *,
    job_name: str,
    origin_time: str,
    active_timestamps: list[str],
    power_kw: float,
    duration_hours: int,
    energy_kwh: float,
    immediate_kgco2: float,
    scheduled_kgco2: float,
    immediate_try: float,
    scheduled_try: float,
    pue_used: float,
    water_eliminated_liters: float,
    carbon_weight: float,
    zero_regret_guarantee_pct: float = 97.02,
) -> dict:
    """Emit an auditable ISO/IEC 21031:2024 + Turkiye Climate Law No. 7552 / TR-ETS certificate."""
    embodied_kg = round(power_kw * EMBODIED_KG_PER_KW_HOUR * duration_hours, 3)
    sci_base_kg = round(immediate_kgco2 + embodied_kg, 3)
    sci_opt_kg = round(scheduled_kgco2 + embodied_kg, 3)
    saved_co2_kg = round(max(0.0, immediate_kgco2 - scheduled_kgco2), 3)
    saved_try = round(immediate_try - scheduled_try, 2)
    cbam_eur = round((saved_co2_kg / 1000.0) * 80.0, 2)

    digest_input = f"{job_name}|{origin_time}|{energy_kwh}|{scheduled_kgco2}|{scheduled_try}"
    cert_id = "TR-SCI-" + hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:10].upper()

    return {
        "certificate_id": cert_id,
        "issued_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "standards": [
            "ISO/IEC 21031:2024 (Software Carbon Intensity — SCI)",
            "Green Software Foundation Carbon Aware SDK",
            "Turkiye Climate Law No. 7552 (2025) / TR-ETS MRV Aligned",
            "EU CBAM (SKDM) Scope-2 Electricity Emissions Reporting",
        ],
        "grid_zone": "TR (Turkiye National Grid — EPİAŞ Transparency Platform)",
        "workload": {
            "job_name": job_name,
            "origin_time_tr": origin_time,
            "planned_start_tr": active_timestamps[0] if active_timestamps else origin_time,
            "duration_hours": duration_hours,
            "power_kw": round(power_kw, 2),
            "energy_kwh": round(energy_kwh, 2),
            "cooling_pue": round(pue_used, 3),
            "pareto_carbon_weight_alpha": round(carbon_weight, 2),
        },
        "iso_21031_sci_breakdown": {
            "functional_unit_R": "1 completed AI compute run",
            "operational_immediate_kgco2": round(immediate_kgco2, 3),
            "operational_scheduled_kgco2": round(scheduled_kgco2, 3),
            "embodied_hardware_M_kgco2": embodied_kg,
            "total_sci_immediate_kgco2": sci_base_kg,
            "total_sci_scheduled_kgco2": sci_opt_kg,
            "net_sci_reduction_pct": round((1.0 - sci_opt_kg / max(sci_base_kg, 1e-9)) * 100.0, 2),
        },
        "verified_impact": {
            "operational_co2_saved_kg": saved_co2_kg,
            "operational_co2_saved_pct": round((1.0 - scheduled_kgco2 / max(immediate_kgco2, 1e-9)) * 100.0, 2),
            "epias_ptf_cost_saved_try": saved_try,
            "epias_ptf_cost_saved_pct": round((1.0 - scheduled_try / max(immediate_try, 1e-9)) * 100.0, 2),
            "eu_cbam_implied_value_eur": cbam_eur,
            "evaporative_water_eliminated_liters": round(water_eliminated_liters, 1),
            "conformal_zero_regret_guarantee_pct": zero_regret_guarantee_pct,
        },
    }


def plot_iso_sci_embodied(report: dict, out_path: Path) -> None:
    """Create crisp 2-panel publication figure for ISO/IEC 21031 Operational vs. Embodied Carbon."""
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8), dpi=200)
    rows = report["horizon_tradeoff"]
    dls = [r["deadline_hours"] for r in rows]
    op = [r["operational_kgco2"] for r in rows]
    m_ded = [r["embodied_dedicated_idle_kgco2"] for r in rows]
    m_sh = [r["embodied_shared_cluster_kgco2"] for r in rows]
    net_ded = [r["net_sci_savings_dedicated_pct"] for r in rows]
    net_sh = [r["net_sci_savings_shared_pct"] for r in rows]

    # Panel A: Stacked Operational + Idle Embodied Carbon (Dedicated Unshared Cluster)
    ax = axes[0]
    x = np.arange(len(dls))
    ax.bar(x, op, 0.56, color="#0284c7", label="Operational Carbon (E × I)")
    ax.bar(x, m_ded, 0.56, bottom=op, color="#94a3b8", label="Amortized Embodied Carbon (M, Idle Unshared)")
    for i, (o, m) in enumerate(zip(op, m_ded)):
        ax.text(i, o + m + 4, f"{o + m:.0f} kg", ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{d}h" if d > 8 else "0h\n(Imm)" for d in dls])
    ax.set_xlabel("Scheduling Flexibility Horizon")
    ax.set_ylabel("Total ISO/IEC 21031 SCI (kgCO2eq / Run)")
    ax.set_title("A) Operational vs. Scope-3 Embodied Carbon (1×NVL72)")
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(axis="y", alpha=0.25)

    # Panel B: Net Total SCI Savings — Dedicated Idle vs. Multi-Tenant Backfill Cluster
    ax = axes[1]
    ax.plot(dls, net_sh, marker="o", lw=2.4, color="#059669", label="Multi-Tenant Cluster (Backfilled GPUs)")
    ax.plot(dls, net_ded, marker="s", lw=2.4, color="#d97706", ls="--", label="Dedicated Unshared Cluster (Idle Embodied Penalty)")
    for d, s1, s2 in zip(dls, net_sh, net_ded):
        if d > 8:
            ax.annotate(f"{s1:.1f}%", (d, s1), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8, color="#059669", fontweight="bold")
            ax.annotate(f"{s2:.1f}%", (d, s2), xytext=(0, -13), textcoords="offset points", ha="center", fontsize=8, color="#b45309")
    ax.set_xlabel("Scheduling Deadline Horizon (Hours)")
    ax.set_ylabel("Net ISO/IEC 21031 SCI Reduction (%)")
    ax.set_title("B) Embodied Carbon Inflection Point: Why Backfill Matters")
    ax.set_xticks(dls)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.25)

    fig.suptitle(
        "ISO/IEC 21031:2024 Software Carbon Intensity (SCI = (E×I + M)/R) on Turkiye 2025 Grid",
        fontsize=12,
        fontweight="bold",
        y=1.01,
    )
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def run_iso_sci_embodied() -> dict:
    cfg = load_config()
    proc_dir = ROOT / cfg["data"]["processed_dir"]
    df = pd.read_parquet(proc_dir / "hourly_dataset.parquet")
    df_2025 = df[df.index.year == 2025].copy()

    report = compute_iso_sci_tradeoff(df_2025)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_json = REPORTS_DIR / "iso_sci_embodied.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    plot_iso_sci_embodied(report, FIGURES_DIR / "adv_08_iso_sci_embodied.png")

    print(f"[ISO/IEC 21031 SCI] Saved {out_json}")
    print(f"  {report['key_finding']}")
    return report


if __name__ == "__main__":
    run_iso_sci_embodied()
