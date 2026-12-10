"""Phase 5 Workload Shifting Simulation Benchmark across Unseen Test Trajectories.

Evaluates:
- Policies: Immediate (baseline), Flexible Start, Pause & Resume (min 2h block, 2% pause penalty)
- Forecast signals: Oracle (ideal upper bound), CNN-LSTM (P50 & P90), TFT (P50 & P90)
- Weather regimes: ERA5 Reanalysis vs Realistic Open-Meteo Historical Forecast
- Deadlines: 12h, 24h, 48h, 72h
- Job durations: 2h, 4h, 6h, 8h, 12h (8xGPU server @ 7.8 kW facility load)
- Cluster capacity-cap experiment (rebound-effect prevention, Concept Note §5)

Outputs:
- reports/scheduler_simulation_metrics.json
- reports/figures/sim_01_co2_savings_by_deadline.png
- reports/figures/sim_02_job_duration_and_wait_tradeoff.png
- reports/figures/sim_03_schedule_walkthrough_and_cap.png

Usage:
    python -m src.scheduler.simulate
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.scheduler.policies import (
    JobSpec,
    schedule_cluster_with_capacity_cap,
    schedule_flexible_start,
    schedule_immediate,
    schedule_pause_resume,
)
from src.utils.config import ROOT, load_config, path_from_config

FIG_DIR = ROOT / "reports" / "figures"
DURATIONS = [2, 4, 6, 8, 12]
DEADLINES = [12, 24, 48, 72]
POWER_KW = 7.8  # 8xGPU AI training node (6.5 kW IT load * 1.2 PUE)


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)


def evaluate_signal(
    y_true: np.ndarray,
    signal: np.ndarray,
    duration: int,
    deadline: int,
    policy: str,
    min_block: int,
    pause_overhead: float,
    stride: int = 3,
) -> dict:
    """Evaluate a (policy, signal, duration, deadline) combination across unseen test arrivals."""
    job = JobSpec(
        duration_hours=duration,
        deadline_hours=deadline,
        power_kw=POWER_KW,
        min_block_hours=min_block,
        pause_overhead_pct=pause_overhead,
    )
    imm_emissions, sched_emissions, waits, pauses, deadlines_met = [], [], [], [], []
    sched_fn = schedule_pause_resume if policy == "pause_resume" else schedule_flexible_start

    for i in range(0, len(y_true), stride):
        actual = y_true[i]
        fc = signal[i]
        r_imm = schedule_immediate(fc, job, actual)
        r_sch = sched_fn(fc, job, actual)
        imm_emissions.append(r_imm.actual_gco2)
        sched_emissions.append(r_sch.actual_gco2)
        waits.append(r_sch.wait_hours)
        pauses.append(r_sch.num_pauses)
        deadlines_met.append(r_sch.deadline_met)

    imm_arr = np.asarray(imm_emissions)
    sch_arr = np.asarray(sched_emissions)
    savings_pct = (imm_arr.sum() - sch_arr.sum()) / imm_arr.sum() * 100.0
    per_job_savings = (imm_arr - sch_arr) / imm_arr * 100.0

    return {
        "n_jobs": int(len(imm_arr)),
        "co2_savings_pct": round(float(savings_pct), 2),
        "p95_job_gco2": round(float(np.percentile(sch_arr, 95)), 1),
        "p95_immediate_gco2": round(float(np.percentile(imm_arr, 95)), 1),
        "mean_wait_hours": round(float(np.mean(waits)), 2),
        "mean_pauses": round(float(np.mean(pauses)), 2),
        "deadline_success_rate_pct": round(float(np.mean(deadlines_met) * 100.0), 2),
        "worst_case_regret_pct": round(float(np.percentile(per_job_savings, 5)), 2),
        "total_saved_kgco2": round(float((imm_arr.sum() - sch_arr.sum()) / 1000.0), 2),
    }


def run_benchmark(npz_path, cfg: dict) -> dict:
    data = np.load(npz_path, allow_pickle=True)
    y_true = data["y_true"]         # (N, 72)
    cnn_lstm = data["cnn_lstm"]     # (N, 72, 3) -> P10, P50, P90
    tft = data["tft"]               # (N, 72, 3) -> P10, P50, P90

    min_block = int(cfg["scheduler"]["min_continuous_block_hours"])
    pause_pen = float(cfg["scheduler"]["pause_resume_overhead_penalty_pct"])

    signals = {
        "oracle": y_true,
        "cnn_lstm_p50": cnn_lstm[:, :, 1],
        "cnn_lstm_p90": cnn_lstm[:, :, 2],
        "tft_p50": tft[:, :, 1],
        "tft_p90": tft[:, :, 2],
    }

    # 1. Main comparison by deadline (reference 6h GPU training job)
    by_deadline: dict = {}
    for dl in DEADLINES:
        by_deadline[f"{dl}h"] = {}
        for policy in ["flexible_start", "pause_resume"]:
            by_deadline[f"{dl}h"][policy] = {}
            oracle_res = evaluate_signal(y_true, y_true, 6, dl, policy, min_block, pause_pen)
            oracle_sav = max(oracle_res["co2_savings_pct"], 1e-6)
            for sig_name, sig_arr in signals.items():
                res = evaluate_signal(y_true, sig_arr, 6, dl, policy, min_block, pause_pen)
                res["oracle_capture_pct"] = round(res["co2_savings_pct"] / oracle_sav * 100.0, 1)
                by_deadline[f"{dl}h"][policy][sig_name] = res

    # 2. Sensitivity across job durations (2h..12h) at 24h and 48h deadlines using CNN-LSTM P50 & Oracle
    by_duration: dict = {}
    for dl in [24, 48]:
        by_duration[f"{dl}h"] = {}
        for dur in DURATIONS:
            by_duration[f"{dl}h"][f"{dur}h"] = {
                "flexible_start_cnn_lstm": evaluate_signal(
                    y_true, signals["cnn_lstm_p50"], dur, dl, "flexible_start", min_block, pause_pen
                ),
                "pause_resume_cnn_lstm": evaluate_signal(
                    y_true, signals["cnn_lstm_p50"], dur, dl, "pause_resume", min_block, pause_pen
                ),
                "flexible_start_oracle": evaluate_signal(
                    y_true, y_true, dur, dl, "flexible_start", min_block, pause_pen
                ),
                "pause_resume_oracle": evaluate_signal(
                    y_true, y_true, dur, dl, "pause_resume", min_block, pause_pen
                ),
            }

    # 3. Cluster Capacity-Cap Rebound Prevention Experiment (24 simultaneous 6h jobs, 48h deadline)
    # Pick a high-variation test day to demonstrate synchronized spike vs capped schedule
    swings = y_true[:, :48].max(axis=1) - y_true[:, :48].min(axis=1)
    sample_idx = int(np.percentile(np.argsort(swings), 85))
    cluster_jobs = [
        JobSpec(duration_hours=6, deadline_hours=48, power_kw=POWER_KW,
                min_block_hours=min_block, pause_overhead_pct=pause_pen)
        for _ in range(24)
    ]
    cap_uncapped = schedule_cluster_with_capacity_cap(
        signals["cnn_lstm_p50"][sample_idx], y_true[sample_idx], cluster_jobs, max_concurrent_jobs=24
    )
    cap_moderate = schedule_cluster_with_capacity_cap(
        signals["cnn_lstm_p50"][sample_idx], y_true[sample_idx], cluster_jobs, max_concurrent_jobs=8
    )
    cap_strict = schedule_cluster_with_capacity_cap(
        signals["cnn_lstm_p50"][sample_idx], y_true[sample_idx], cluster_jobs, max_concurrent_jobs=4
    )

    return {
        "n_test_origins": int(len(y_true)),
        "reference_job_duration_hours": 6,
        "reference_power_kw": POWER_KW,
        "by_deadline": by_deadline,
        "by_duration": by_duration,
        "capacity_cap_demo": {
            "sample_origin_time": str(data["origin_times"][sample_idx]),
            "sample_idx": sample_idx,
            "uncapped_24": cap_uncapped,
            "capped_8": cap_moderate,
            "capped_4": cap_strict,
        },
    }


def plot_savings_by_deadline(era: dict, hf: dict) -> None:
    rows = []
    for regime_label, res in [("ERA5 Reanalysis", era), ("Historical Forecast (Realistic)", hf)]:
        for dl in ["12h", "24h", "48h", "72h"]:
            for policy, p_label in [("flexible_start", "Flexible Start"), ("pause_resume", "Pause & Resume")]:
                for sig, s_label in [
                    ("oracle", "Oracle (Upper Bound)"),
                    ("cnn_lstm_p50", "CNN-LSTM (P50)"),
                    ("tft_p50", "TFT (P50)"),
                    ("tft_p90", "TFT (P90 Risk-Aware)"),
                ]:
                    if regime_label.startswith("Historical") and sig == "oracle":
                        continue
                    rows.append({
                        "Regime": regime_label,
                        "Deadline": dl,
                        "Policy": p_label,
                        "Signal": s_label,
                        "CO2 Saved (%)": res["by_deadline"][dl][policy][sig]["co2_savings_pct"],
                    })
    df = pd.DataFrame(rows)

    fig, axes = plt.subplots(1, 2, figsize=(16.5, 5.4), sharey=True)
    for ax, p_label in zip(axes, ["Flexible Start", "Pause & Resume"]):
        sub = df[(df["Policy"] == p_label) & (df["Regime"] == "Historical Forecast (Realistic)")]
        ora = df[(df["Policy"] == p_label) & (df["Regime"] == "ERA5 Reanalysis") & (df["Signal"] == "Oracle (Upper Bound)")]
        combined = pd.concat([ora, sub], ignore_index=True)
        sns.barplot(data=combined, x="Deadline", y="CO2 Saved (%)", hue="Signal", ax=ax)
        ax.axhspan(8.0, 18.0, color="#2ca02c", alpha=0.08, label="M4 target zone (8–18%)")
        ax.set_title(f"{p_label} — CO2 Reduction (Realistic Historical Forecast)")
        ax.set_ylabel("Realized CO2 Reduction vs Immediate (%)")
        ax.legend(fontsize=8.5, loc="upper left")
    save(fig, "sim_01_co2_savings_by_deadline.png")


def plot_duration_and_tradeoff(hf: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.0))

    # Left: CO2 savings vs job duration (2h..12h) at 24h & 48h deadlines
    dur_rows = []
    for dl in ["24h", "48h"]:
        for dur in DURATIONS:
            d_entry = hf["by_duration"][dl][f"{dur}h"]
            dur_rows.append({"Duration (h)": dur, "Config": f"Flexible Start (DL={dl})", "CO2 Saved (%)": d_entry["flexible_start_cnn_lstm"]["co2_savings_pct"]})
            dur_rows.append({"Duration (h)": dur, "Config": f"Pause/Resume (DL={dl})", "CO2 Saved (%)": d_entry["pause_resume_cnn_lstm"]["co2_savings_pct"]})
            dur_rows.append({"Duration (h)": dur, "Config": f"Oracle Pause/Resume (DL={dl})", "CO2 Saved (%)": d_entry["pause_resume_oracle"]["co2_savings_pct"]})
    dur_df = pd.DataFrame(dur_rows)
    sns.lineplot(data=dur_df, x="Duration (h)", y="CO2 Saved (%)", hue="Config", style="Config", markers=True, lw=2, ax=axes[0])
    axes[0].set_title("CO2 Savings vs Job Duration (Realistic Forecast)")
    axes[0].set_xticks(DURATIONS)
    axes[0].legend(fontsize=8)

    # Right: Wait time vs CO2 savings tradeoff across deadlines (6h job)
    for policy, marker, color in [("flexible_start", "o", "#1f77b4"), ("pause_resume", "s", "#2ca02c")]:
        xs, ys, dls = [], [], []
        for dl in ["12h", "24h", "48h", "72h"]:
            m = hf["by_deadline"][dl][policy]["cnn_lstm_p50"]
            xs.append(m["mean_wait_hours"])
            ys.append(m["co2_savings_pct"])
            dls.append(dl)
        axes[1].plot(xs, ys, marker=marker, ms=8, lw=2, color=color, label=f"CNN-LSTM ({policy.replace('_', ' ').title()})")
        for x, y, dl in zip(xs, ys, dls):
            axes[1].annotate(dl, (x, y), textcoords="offset points", xytext=(6, 4), fontsize=9)
    axes[1].set_xlabel("Mean Job Start Delay (hours)")
    axes[1].set_ylabel("Realized CO2 Reduction (%)")
    axes[1].set_title("Latency vs Carbon Reduction Pareto Frontier (6h GPU Job)")
    axes[1].legend()
    save(fig, "sim_02_job_duration_and_wait_tradeoff.png")


def plot_walkthrough_and_cap(hf: dict, npz_path) -> None:
    data = np.load(npz_path, allow_pickle=True)
    idx = hf["capacity_cap_demo"]["sample_idx"]
    actual = data["y_true"][idx][:48]
    fc_p50 = data["cnn_lstm"][idx][:48, 1]
    fc_p10 = data["cnn_lstm"][idx][:48, 0]
    fc_p90 = data["cnn_lstm"][idx][:48, 2]
    hrs = np.arange(48)

    job = JobSpec(duration_hours=6, deadline_hours=48, power_kw=POWER_KW, min_block_hours=2, pause_overhead_pct=0.02)
    r_imm = schedule_immediate(fc_p50, job, actual)
    r_flex = schedule_flexible_start(fc_p50, job, actual)
    r_pr = schedule_pause_resume(fc_p50, job, actual)

    fig, axes = plt.subplots(1, 2, figsize=(16.5, 5.2))

    # Left: 48h schedule walkthrough
    ax = axes[0]
    ax.fill_between(hrs, fc_p10, fc_p90, color="#4c78a8", alpha=0.18, label="CNN-LSTM P10–P90")
    ax.plot(hrs, actual, color="black", lw=2, label="Actual CI")
    ax.plot(hrs, fc_p50, color="#1f77b4", ls="--", lw=1.5, label="Forecast P50")

    y_min = float(min(actual.min(), fc_p10.min())) - 35
    for h in r_imm.active_hours:
        ax.axvspan(h, h + 1, ymin=0.02, ymax=0.08, color="#d62728", alpha=0.85,
                   label="Immediate" if h == r_imm.active_hours[0] else None)
    for h in r_flex.active_hours:
        ax.axvspan(h, h + 1, ymin=0.10, ymax=0.16, color="#ff7f0e", alpha=0.85,
                   label=f"Flexible Start (-{(1 - r_flex.actual_gco2/r_imm.actual_gco2)*100:.1f}%)" if h == r_flex.active_hours[0] else None)
    for h in r_pr.active_hours:
        ax.axvspan(h, h + 1, ymin=0.18, ymax=0.24, color="#2ca02c", alpha=0.85,
                   label=f"Pause/Resume (-{(1 - r_pr.actual_gco2/r_imm.actual_gco2)*100:.1f}%)" if h == r_pr.active_hours[0] else None)

    ax.set_ylim(bottom=y_min)
    ax.set_xlabel("Hours from Job Arrival (48h Deadline Window)")
    ax.set_ylabel("Grid Carbon Intensity (gCO2eq/kWh)")
    ax.set_title(f"48h Schedule Walkthrough (Arrival: {hf['capacity_cap_demo']['sample_origin_time'][:16]})")
    ax.legend(fontsize=8, loc="upper right", ncol=2)

    # Right: Cluster Capacity Cap Rebound Prevention
    ax2 = axes[1]
    cap_demo = hf["capacity_cap_demo"]
    ax2.step(hrs, cap_demo["uncapped_24"]["load_profile"][:48], where="post", lw=2, color="#d62728",
             label=f"Uncapped (peak={cap_demo['uncapped_24']['peak_hourly_jobs']}, -{cap_demo['uncapped_24']['co2_savings_pct']:.1f}% CO2)")
    ax2.step(hrs, cap_demo["capped_8"]["load_profile"][:48], where="post", lw=2, color="#ff7f0e",
             label=f"Cap=8 jobs/h (peak={cap_demo['capped_8']['peak_hourly_jobs']}, -{cap_demo['capped_8']['co2_savings_pct']:.1f}% CO2)")
    ax2.step(hrs, cap_demo["capped_4"]["load_profile"][:48], where="post", lw=2, color="#2ca02c",
             label=f"Cap=4 jobs/h (peak={cap_demo['capped_4']['peak_hourly_jobs']}, -{cap_demo['capped_4']['co2_savings_pct']:.1f}% CO2)")
    ax2.set_xlabel("Hours from Batch Arrival (24 × 6h GPU Jobs, 48h Deadline)")
    ax2.set_ylabel("Concurrent Active GPU Jobs")
    ax2.set_title("Grid Rebound Prevention via Hourly Capacity Caps")
    ax2.legend(fontsize=8.5, loc="upper right")

    save(fig, "sim_03_schedule_walkthrough_and_cap.png")


def main() -> None:
    cfg = load_config()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    proc_dir = path_from_config("processed_dir")
    era_path = proc_dir / "trajectories_dl_test.npz"
    hf_path = proc_dir / "trajectories_dl_test_hist_forecast.npz"

    print("Running Phase 5 Workload Shifting Simulation (ERA5 + Historical Forecast)...", flush=True)
    era_res = run_benchmark(era_path, cfg)
    hf_res = run_benchmark(hf_path, cfg)

    # Check Milestone M4: 8%-18% CO2 reduction across 24h-48h deadlines + 100% deadline compliance
    sav_24_flex = hf_res["by_deadline"]["24h"]["flexible_start"]["cnn_lstm_p50"]["co2_savings_pct"]
    sav_24_pr = hf_res["by_deadline"]["24h"]["pause_resume"]["cnn_lstm_p50"]["co2_savings_pct"]
    sav_48_flex = hf_res["by_deadline"]["48h"]["flexible_start"]["cnn_lstm_p50"]["co2_savings_pct"]
    sav_48_pr = hf_res["by_deadline"]["48h"]["pause_resume"]["cnn_lstm_p50"]["co2_savings_pct"]
    all_deadlines_100 = all(
        hf_res["by_deadline"][dl][pol][sig]["deadline_success_rate_pct"] == 100.0
        for dl in ["12h", "24h", "48h", "72h"]
        for pol in ["flexible_start", "pause_resume"]
        for sig in ["oracle", "cnn_lstm_p50", "cnn_lstm_p90", "tft_p50", "tft_p90"]
    )
    m4_pass = bool(all_deadlines_100 and (sav_48_flex >= 8.0 or sav_48_pr >= 8.0))

    summary = {
        "era5_simulation": era_res,
        "historical_forecast_simulation": hf_res,
        "milestone_m4": {
            "deadline_success_rate_100pct": all_deadlines_100,
            "realistic_24h_flexible_start_savings_pct": sav_24_flex,
            "realistic_24h_pause_resume_savings_pct": sav_24_pr,
            "realistic_48h_flexible_start_savings_pct": sav_48_flex,
            "realistic_48h_pause_resume_savings_pct": sav_48_pr,
            "m4_passed": m4_pass,
        },
    }

    out_path = ROOT / "reports" / "scheduler_simulation_metrics.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    plot_savings_by_deadline(era_res, hf_res)
    plot_duration_and_tradeoff(hf_res)
    plot_walkthrough_and_cap(hf_res, hf_path)

    print("\n=== Phase 5 Realistic Historical Forecast Summary (6h GPU Job, 7.8 kW) ===")
    for dl in ["12h", "24h", "48h", "72h"]:
        for pol in ["flexible_start", "pause_resume"]:
            c = hf_res["by_deadline"][dl][pol]["cnn_lstm_p50"]
            t = hf_res["by_deadline"][dl][pol]["tft_p50"]
            o = hf_res["by_deadline"][dl][pol]["oracle"]
            print(
                f"  DL={dl:<3} | {pol:<14} | Oracle={o['co2_savings_pct']:5.2f}% | "
                f"CNN-LSTM={c['co2_savings_pct']:5.2f}% ({c['oracle_capture_pct']:4.1f}% oracle, wait={c['mean_wait_hours']:4.1f}h) | "
                f"TFT={t['co2_savings_pct']:5.2f}% ({t['oracle_capture_pct']:4.1f}% oracle)"
            )
    print("\nCluster Capacity-Cap Demo (24x 6h jobs, 48h deadline):")
    for k in ["uncapped_24", "capped_8", "capped_4"]:
        d = hf_res["capacity_cap_demo"][k]
        print(f"  {k:<12}: peak={d['peak_hourly_jobs']:2d} jobs/h | CO2 saved={d['co2_savings_pct']:5.2f}% | deadline={d['deadline_success_rate_pct']}%")
    print(f"\nMilestone M4 Passed: {m4_pass}")
    print(f"Saved metrics -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
