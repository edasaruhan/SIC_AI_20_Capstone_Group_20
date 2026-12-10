"""Interactive Streamlit Dashboard for Turkiye Grid Carbon Intensity & AI Workload Scheduling.

Run locally:
    streamlit run src/dashboard/app.py
"""

from __future__ import annotations

import json
import sys
from io import StringIO
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.api.inference import get_engine
from src.scheduler.policies import (
    JobSpec,
    schedule_cluster_with_capacity_cap,
    schedule_flexible_start,
    schedule_immediate,
    schedule_pause_resume,
)
from src.utils.config import ROOT

st.set_page_config(
    page_title="Turkiye Carbon-Aware AI Scheduler",
    page_icon="⚡",
    layout="wide",
)

JOB_PRESETS = {
    "8×H100 AI Training Node (7.8 kW incl. PUE 1.2)": 7.8,
    "4×A100 Fine-Tuning Server (3.2 kW)": 3.2,
    "Batch Data / ETL Cluster (15.0 kW)": 15.0,
    "Large Multi-Node Training Job (60.0 kW)": 60.0,
    "Custom Power (kW)": None,
}


@st.cache_resource
def load_engine():
    return get_engine()


@st.cache_data
def load_reports() -> dict:
    reports_dir = ROOT / "reports"
    out = {}
    for name in [
        "validation_metrics",
        "ml_baseline_metrics",
        "dl_metrics",
        "phase4_comparison",
        "scheduler_simulation_metrics",
        "shap_top_features",
        "tft_interpretability",
    ]:
        p = reports_dir / f"{name}.json"
        if p.exists():
            out[name] = json.loads(p.read_text(encoding="utf-8"))
    return out


def main() -> None:
    engine = load_engine()
    reports = load_reports()

    st.title("⚡ Turkiye Grid Carbon Intensity Forecaster & AI Workload Scheduler")
    st.caption(
        "72-hour probabilistic grid carbon intensity forecasting (Zone: TR) and deadline-safe "
        "workload shifting — Aligned with UN SDG 7, SDG 9, and SDG 13."
    )

    # ---------------- Sidebar Controls ----------------
    with st.sidebar:
        st.header("Forecast & Job Configuration")
        mode_choice = st.radio(
            "Data Mode",
            ["Unseen Test Replay (Historical Forecast)", "Live EPİAŞ + Open-Meteo"],
            index=0,
        )
        mode = "live" if mode_choice.startswith("Live") else "replay"
        model_name = st.selectbox(
            "Forecasting Model (1–72h)",
            ["cnn_lstm", "tft"],
            format_func=lambda m: "CNN-LSTM (CarbonCast, Best 1–72h RMSE)" if m == "cnn_lstm" else "Temporal Fusion Transformer (Best PI80 Calibration)",
        )
        risk_mode = st.radio(
            "Scheduling Signal",
            ["p50", "p90"],
            format_func=lambda r: "P50 (Expected Median)" if r == "p50" else "P90 (Risk-Aware Upper Bound)",
            horizontal=True,
        )

        origin_index = None
        if mode == "replay":
            max_idx = engine.num_replay_origins - 1
            default_idx = reports.get("scheduler_simulation_metrics", {}).get(
                "historical_forecast_simulation", {}
            ).get("capacity_cap_demo", {}).get("sample_idx", max_idx)
            origin_index = st.slider(
                "Test Arrival Timestamp Index (Jul–Dec 2025)",
                min_value=0,
                max_value=max_idx,
                value=min(int(default_idx), max_idx),
            )

        st.divider()
        st.subheader("AI / Data Center Job Profile")
        preset = st.selectbox("Compute Workload Preset", list(JOB_PRESETS.keys()))
        if JOB_PRESETS[preset] is None:
            power_kw = st.number_input("Facility Power Draw (kW)", min_value=0.5, max_value=5000.0, value=10.0, step=0.5)
        else:
            power_kw = float(JOB_PRESETS[preset])
            st.caption(f"Facility load: **{power_kw:.1f} kW**")

        duration_hours = st.slider("Job Runtime Duration (hours)", 1, 24, 6)
        deadline_hours = st.slider("Completion Deadline (hours)", max(duration_hours, 6), 72, max(48, duration_hours))
        policy = st.selectbox(
            "Scheduling Policy",
            ["pause_resume", "flexible_start"],
            format_func=lambda p: "Pause & Resume (Exact DP)" if p == "pause_resume" else "Flexible Start (Contiguous Block)",
        )
        min_block = st.slider("Min Continuous Block (hours)", 1, min(6, duration_hours), min(2, duration_hours))
        pause_penalty = st.slider("Checkpoint / Restart Penalty (% of 1h per pause)", 0.0, 10.0, 2.0, step=0.5) / 100.0

    # ---------------- Run Forecast + Scheduler ----------------
    with st.spinner("Generating 72-hour carbon forecast & optimal schedule..."):
        fc = engine.forecast(model_name=model_name, mode=mode, origin_index=origin_index)

    if fc.get("fallback_reason"):
        st.warning(f"Live fetch fallback: {fc['fallback_reason']}")

    p10 = np.asarray(fc["p10"], dtype=float)
    p50 = np.asarray(fc["p50"], dtype=float)
    p90 = np.asarray(fc["p90"], dtype=float)
    actual = np.asarray(fc["actual"], dtype=float) if fc["actual"] is not None else None
    signal = p90 if risk_mode == "p90" else p50

    job = JobSpec(
        duration_hours=duration_hours,
        deadline_hours=deadline_hours,
        power_kw=power_kw,
        min_block_hours=min_block,
        pause_overhead_pct=pause_penalty,
    )
    r_imm = schedule_immediate(p50, job, actual)
    r_opt = (schedule_pause_resume if policy == "pause_resume" else schedule_flexible_start)(signal, job, actual)

    # Expected (P50) emissions of chosen schedule
    idx = np.asarray(r_opt.active_hours, dtype=int)
    extra_kwh = r_opt.num_pauses * pause_penalty * power_kw
    pred_opt_kg = float(np.sum(p50[idx]) * power_kw + extra_kwh * float(np.mean(p50[idx]))) / 1000.0
    pred_imm_kg = r_imm.predicted_gco2 / 1000.0
    pred_sav_pct = (pred_imm_kg - pred_opt_kg) / max(pred_imm_kg, 1e-9) * 100.0

    tab1, tab2, tab3 = st.tabs([
        "📈 72h Forecast & Job Scheduler",
        "🔍 Model Benchmarks & Explainability (SHAP / TFT)",
        "🏭 Simulator & Grid Rebound Prevention",
    ])

    # ==================== TAB 1: FORECAST & SCHEDULER ====================
    with tab1:
        st.markdown(
            f"**Origin Time (UTC+3):** `{fc['origin_time']}` · **Source:** `{fc['source']}` · **Model:** `{model_name.upper()}`"
        )

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Immediate (kg CO2)", f"{pred_imm_kg:.2f}")
        c2.metric(
            "Scheduled (kg CO2)",
            f"{pred_opt_kg:.2f}",
            delta=f"-{pred_sav_pct:.1f}%",
            delta_color="inverse",
        )
        if actual is not None:
            act_imm_kg = r_imm.actual_gco2 / 1000.0
            act_opt_kg = r_opt.actual_gco2 / 1000.0
            act_sav_pct = (act_imm_kg - act_opt_kg) / max(act_imm_kg, 1e-9) * 100.0
            c3.metric(
                "Actual Saved (kg CO2)",
                f"{act_imm_kg - act_opt_kg:.2f}",
                delta=f"-{act_sav_pct:.1f}%",
                delta_color="inverse",
            )
        else:
            c3.metric("Est. Saved (kg CO2)", f"{pred_imm_kg - pred_opt_kg:.2f}")

        c4.metric("Delay / Pauses", f"{r_opt.wait_hours}h / {r_opt.num_pauses}")
        c5.metric("Deadline Met", f"{r_opt.completion_hour}h / {deadline_hours}h")

        # Interactive Plotly 72h Curve
        ts = pd.to_datetime(fc["timestamps"])
        fig = go.Figure()

        # P10–P90 uncertainty band
        fig.add_trace(
            go.Scatter(
                x=list(ts) + list(ts[::-1]),
                y=list(p90) + list(p10[::-1]),
                fill="toself",
                fillcolor="rgba(31, 119, 180, 0.16)",
                line=dict(color="rgba(255,255,255,0)"),
                name="P10–P90 Uncertainty Band (CQR)",
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(x=ts, y=p50, mode="lines", name="Forecast P50", line=dict(color="#1f77b4", width=2.5))
        )
        if risk_mode == "p90":
            fig.add_trace(
                go.Scatter(x=ts, y=p90, mode="lines", name="Forecast P90 (Active Signal)", line=dict(color="#ff7f0e", width=2, dash="dot"))
            )
        if actual is not None:
            fig.add_trace(
                go.Scatter(x=ts, y=actual, mode="lines", name="Actual Grid CI", line=dict(color="#111111", width=2.2))
            )

        # Highlight deadline cutoff
        if deadline_hours < 72:
            fig.add_vline(
                x=ts[deadline_hours - 1],
                line_width=1.5,
                line_dash="dash",
                line_color="crimson",
            )

        # Highlight scheduled active hours (green) and immediate hours (light red)
        for h in r_imm.active_hours:
            x0 = ts[h]
            x1 = ts[h] + pd.Timedelta(hours=1)
            fig.add_vrect(x0=x0, x1=x1, fillcolor="rgba(214,39,40,0.12)", line_width=0)
        for h in r_opt.active_hours:
            x0 = ts[h]
            x1 = ts[h] + pd.Timedelta(hours=1)
            fig.add_vrect(x0=x0, x1=x1, fillcolor="rgba(44,160,44,0.28)", line_width=0)

        fig.update_layout(
            title="72-Hour Carbon Intensity Forecast & Recommended Clean Execution Window (Green = Scheduled, Red = Immediate)",
            xaxis_title="Timestamp (Turkiye UTC+3)",
            yaxis_title="Grid Carbon Intensity (gCO2eq/kWh)",
            hovermode="x unified",
            height=470,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Schedule Table & Export
        sched_df = pd.DataFrame({
            "hour_offset": r_opt.active_hours,
            "timestamp_utc3": [fc["timestamps"][h] for h in r_opt.active_hours],
            "forecast_p10_gco2_kwh": [fc["p10"][h] for h in r_opt.active_hours],
            "forecast_p50_gco2_kwh": [fc["p50"][h] for h in r_opt.active_hours],
            "forecast_p90_gco2_kwh": [fc["p90"][h] for h in r_opt.active_hours],
            "actual_gco2_kwh": [fc["actual"][h] for h in r_opt.active_hours] if actual is not None else [None] * len(r_opt.active_hours),
        })
        col_tbl, col_exp = st.columns([3, 1])
        with col_tbl:
            st.subheader("Recommended Active Execution Hours")
            st.dataframe(sched_df, use_container_width=True, hide_index=True)
        with col_exp:
            st.subheader("Export Summary")
            csv_buf = StringIO()
            sched_df.to_csv(csv_buf, index=False)
            st.download_button(
                "⬇ Download Schedule CSV",
                data=csv_buf.getvalue(),
                file_name=f"carbon_schedule_{model_name}_{policy}.csv",
                mime="text/csv",
                use_container_width=True,
            )
            summary_json = json.dumps(
                {
                    "origin_time": fc["origin_time"],
                    "model": model_name,
                    "policy": policy,
                    "risk_mode": risk_mode,
                    "job": {"duration_hours": duration_hours, "deadline_hours": deadline_hours, "power_kw": power_kw},
                    "active_hours": r_opt.active_hours,
                    "predicted_immediate_kgco2": round(pred_imm_kg, 3),
                    "predicted_scheduled_kgco2": round(pred_opt_kg, 3),
                    "predicted_savings_pct": round(pred_sav_pct, 2),
                },
                indent=2,
            )
            st.download_button(
                "⬇ Download Emission Report JSON",
                data=summary_json,
                file_name=f"emission_summary_{model_name}_{policy}.json",
                mime="application/json",
                use_container_width=True,
            )

    # ==================== TAB 2: BENCHMARKS & EXPLAINABILITY ====================
    with tab2:
        val_m = reports.get("validation_metrics", {}).get("overall", {})
        if val_m:
            st.subheader("Milestone M1 — External Target Validation (EPİAŞ + IPCC vs Electricity Maps TR)")
            v1, v2, v3, v4 = st.columns(4)
            v1.metric("Matched Hours (2023–2025)", f"{val_m['hours']:,}")
            v2.metric("Average Difference", f"{val_m['average_difference_pct']:+.2f}%", delta="Target < 5%")
            v3.metric("Hourly MAPE", f"{val_m['mape_pct']:.2f}%")
            v4.metric("Pearson Correlation (r)", f"{val_m['pearson_r']:.4f}")

        st.divider()
        st.subheader("Milestone M2 & M3 — Unseen Test Performance Across All ML & DL Models")
        p4 = reports.get("phase4_comparison", {})
        if p4:
            regime = st.radio(
                "Weather Input Regime",
                ["historical_forecast_stress_test", "era5_test_summary"],
                format_func=lambda k: "Open-Meteo Historical Forecast (Realistic Operational Test)" if "historical" in k else "Open-Meteo ERA5 Reanalysis",
                horizontal=True,
            )
            rows = []
            for m_name, h_dict in p4[regime].items():
                for h_key in ["24h", "48h", "72h"]:
                    m = h_dict[h_key]
                    rows.append({
                        "Model": m_name.upper(),
                        "Horizon": h_key,
                        "MAE (gCO2/kWh)": m["mae"],
                        "RMSE (gCO2/kWh)": m["rmse"],
                        "MAPE (%)": m["mape_pct"],
                        "R²": m["r2"],
                    })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Model Explainability — TreeSHAP (LightGBM) & TFT Variable Selection")
        c_shap, c_tft = st.columns(2)

        shap_d = reports.get("shap_top_features", {})
        if shap_d:
            with c_shap:
                h_sel = st.radio("LightGBM SHAP Horizon", ["h24_top10", "h72_top10"], format_func=lambda x: "24h Horizon" if "24" in x else "72h Horizon", horizontal=True)
                sdf = pd.DataFrame(shap_d[h_sel]).iloc[::-1]
                f_shap = go.Figure(go.Bar(x=sdf["mean_abs_shap"], y=sdf["feature"], orientation="h", marker_color="#1f77b4"))
                f_shap.update_layout(title="Top-10 Features by Mean |SHAP| (gCO2eq/kWh)", xaxis_title="Mean |SHAP|", height=390)
                st.plotly_chart(f_shap, use_container_width=True)

        tft_d = reports.get("tft_interpretability", {})
        if tft_d:
            with c_tft:
                v_sel = st.radio("TFT Variable Selection Layer", ["past_variable_importance", "future_variable_importance"], format_func=lambda x: "Past Encoder (168h)" if "past" in x else "Known-Future Decoder (72h)", horizontal=True)
                tdf = pd.DataFrame(tft_d[v_sel][:10]).iloc[::-1]
                f_tft = go.Figure(go.Bar(x=tdf["weight"] * 100, y=tdf["feature"], orientation="h", marker_color="#2ca02c"))
                f_tft.update_layout(title="TFT Top-10 Variable Selection Weights (%)", xaxis_title="Weight (%)", height=390)
                st.plotly_chart(f_tft, use_container_width=True)

    # ==================== TAB 3: SIMULATOR & REBOUND PREVENTION ====================
    with tab3:
        sim = reports.get("scheduler_simulation_metrics", {}).get("historical_forecast_simulation", {})
        if sim:
            st.subheader("Milestone M4 — Realistic Historical Forecast Workload Shifting Benchmark (6h GPU Job)")
            sim_rows = []
            for dl in ["12h", "24h", "48h", "72h"]:
                for pol in ["flexible_start", "pause_resume"]:
                    c = sim["by_deadline"][dl][pol]["cnn_lstm_p50"]
                    t = sim["by_deadline"][dl][pol]["tft_p50"]
                    o = sim["by_deadline"][dl][pol]["oracle"]
                    sim_rows.append({
                        "Deadline": dl,
                        "Policy": pol.replace("_", " ").title(),
                        "Oracle Upper Bound (%)": o["co2_savings_pct"],
                        "CNN-LSTM Savings (%)": c["co2_savings_pct"],
                        "Oracle Capture (%)": c["oracle_capture_pct"],
                        "TFT Savings (%)": t["co2_savings_pct"],
                        "Mean Wait (h)": c["mean_wait_hours"],
                        "Deadline Success (%)": c["deadline_success_rate_pct"],
                    })
            st.dataframe(pd.DataFrame(sim_rows), use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Interactive Grid Rebound-Effect Prevention (Cluster Capacity Cap)")
        st.write(
            "When many large data center jobs shift simultaneously to the exact same cleanest hour, "
            "the synchronized spike can strain local feeders. Test hourly concurrency caps on the current forecast:"
        )
        col_a, col_b = st.columns(2)
        n_batch_jobs = col_a.slider("Simultaneous Arriving GPU Jobs", 8, 40, 24, step=4)
        cap_limit = col_b.slider("Hourly Capacity Cap (max concurrent jobs)", 2, n_batch_jobs, min(8, n_batch_jobs))

        batch_jobs = [
            JobSpec(duration_hours=duration_hours, deadline_hours=deadline_hours, power_kw=power_kw,
                    min_block_hours=min_block, pause_overhead_pct=pause_penalty)
            for _ in range(n_batch_jobs)
        ]
        act_for_cap = actual if actual is not None else p50
        res_uncapped = schedule_cluster_with_capacity_cap(p50, act_for_cap, batch_jobs, max_concurrent_jobs=n_batch_jobs, policy=policy)
        res_capped = schedule_cluster_with_capacity_cap(p50, act_for_cap, batch_jobs, max_concurrent_jobs=cap_limit, policy=policy)

        k1, k2, k3 = st.columns(3)
        k1.metric("Uncapped Peak Load", f"{res_uncapped['peak_hourly_jobs']} jobs/h", delta=f"-{res_uncapped['co2_savings_pct']:.1f}% CO2")
        k2.metric(
            f"Capped Peak Load (Cap={cap_limit})",
            f"{res_capped['peak_hourly_jobs']} jobs/h",
            delta=f"-{(1 - res_capped['peak_hourly_jobs']/max(res_uncapped['peak_hourly_jobs'],1))*100:.0f}% peak spike",
        )
        k3.metric("CO2 Saved Under Cap", f"{res_capped['co2_savings_pct']:.1f}%", delta=f"Deadlines: {res_capped['deadline_success_rate_pct']:.0f}%")

        hrs = list(range(deadline_hours))
        fig_cap = go.Figure()
        fig_cap.add_trace(go.Scatter(x=hrs, y=res_uncapped["load_profile"][:deadline_hours], mode="lines", line_shape="hv", name="Uncapped", line=dict(color="#d62728", width=2.5)))
        fig_cap.add_trace(go.Scatter(x=hrs, y=res_capped["load_profile"][:deadline_hours], mode="lines", line_shape="hv", name=f"Capacity Capped ({cap_limit} jobs/h)", line=dict(color="#2ca02c", width=2.5)))
        fig_cap.update_layout(
            title="Hourly Concurrent Active Jobs: Uncapped vs Capacity-Capped Cluster",
            xaxis_title="Hours from Batch Arrival",
            yaxis_title="Concurrent GPU Jobs",
            height=360,
        )
        st.plotly_chart(fig_cap, use_container_width=True)


if __name__ == "__main__":
    main()
