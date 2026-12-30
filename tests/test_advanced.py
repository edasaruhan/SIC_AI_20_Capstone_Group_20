"""Unit and integration tests for advanced capstone extensions.

Covers:
1. Carbon + Cost (EPİAŞ PTF) multi-objective scheduler & Pareto bounds
2. Slurm sbatch & Kubernetes CronJob manifest exporters
3. FastAPI /schedule/optimize (carbon_weight < 1), /schedule/export, /metrics/advanced
4. Integrity of generated MEF, 4-Season CV + Ensemble, Pareto, and Turkiye ROI reports
"""

from __future__ import annotations

import json

import numpy as np
from fastapi.testclient import TestClient

from src.analysis.conformal_risk_scheduling import calibrate_split_cqr
from src.analysis.thermal_water_nexus import compute_pue, compute_wue_liters_per_kwh
from src.api.main import app
from src.scheduler.exporters import generate_k8s_cronjob_yaml, generate_slurm_script
from src.scheduler.multi_objective import schedule_carbon_cost
from src.scheduler.policies import JobSpec
from src.utils.config import ROOT

client = TestClient(app)


def test_multi_objective_carbon_cost_extremes_and_deadline():
    # Synthetic 24h window where hours 6..11 are dirtiest/most expensive,
    # hours 12..17 are cleanest, and hours 0..5 are cheapest.
    ci = np.array([480.0] * 6 + [550.0] * 6 + [280.0] * 6 + [450.0] * 6)
    ptf = np.array([1500.0] * 6 + [3200.0] * 6 + [2600.0] * 6 + [2900.0] * 6)
    job = JobSpec(duration_hours=4, deadline_hours=24, power_kw=10.0)

    r_cost = schedule_carbon_cost(ci, ptf, job, carbon_weight=0.0, policy="flexible_start")
    r_carb = schedule_carbon_cost(ci, ptf, job, carbon_weight=1.0, policy="flexible_start")
    r_bal = schedule_carbon_cost(ci, ptf, job, carbon_weight=0.7, policy="pause_resume")

    assert r_cost.deadline_met and r_carb.deadline_met and r_bal.deadline_met
    assert r_cost.actual_cost_try < r_carb.actual_cost_try
    assert r_carb.actual_gco2 < r_cost.actual_gco2
    assert r_carb.active_hours[0] >= 12
    assert r_cost.active_hours[-1] < 6


def test_slurm_and_kubernetes_exporters():
    ts = "2025-11-15T13:00:00+03:00"
    slurm = generate_slurm_script(
        job_name="llama3-ft",
        start_timestamp=ts,
        duration_hours=6,
        command="torchrun train.py",
        gpus=8,
        expected_savings_pct=7.89,
        expected_cost_savings_pct=12.38,
    )
    assert "#SBATCH --begin=2025-11-15T13:00:00" in slurm["script"]
    assert "#SBATCH --gres=gpu:8" in slurm["script"]
    assert "--begin=2025-11-15T13:00:00" in slurm["cli_command"]

    k8s = generate_k8s_cronjob_yaml(
        job_name="Llama3_FT",
        start_timestamp=ts,
        duration_hours=6,
        gpus=4,
        expected_savings_pct=7.89,
        expected_cost_savings_pct=12.38,
    )
    assert k8s["schedule_cron"] == "0 13 15 11 *"
    assert 'timeZone: "Europe/Istanbul"' in k8s["yaml"]
    assert 'nvidia.com/gpu: "4"' in k8s["yaml"]


def test_api_carbon_cost_optimize_and_export():
    payload = {
        "duration_hours": 6,
        "deadline_hours": 48,
        "power_kw": 7.8,
        "policy": "pause_resume",
        "risk_mode": "p50",
        "carbon_weight": 0.7,
        "model": "cnn_lstm",
        "mode": "replay",
        "origin_index": 400,
    }
    resp = client.post("/schedule/optimize", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["carbon_weight"] == 0.7
    assert body["schedule"]["deadline_met"] is True
    assert "cost_estimated" in body
    assert body["cost_estimated"]["immediate_try"] > 0
    assert "thermal_context" in body
    assert 1.05 <= body["thermal_context"]["pue_liquid_dry_cooler"] <= 1.35
    assert body["thermal_context"]["water_eliminated_liters"] > 0
    assert "conformal_safety" in body
    assert body["conformal_safety"]["zero_regret_guarantee_pct"] >= 95.0

    exp_payload = {
        **payload,
        "job_name": "ankara-llm-run",
        "command": "python train.py --bf16",
        "gpus": 8,
    }
    exp = client.post("/schedule/export", json=exp_payload)
    assert exp.status_code == 200
    ebody = exp.json()
    assert "#SBATCH --begin=" in ebody["slurm"]["script"]
    assert "kind: CronJob" in ebody["kubernetes"]["yaml"]

    cert = client.post("/schedule/certificate", json=exp_payload)
    assert cert.status_code == 200
    cbody = cert.json()
    assert cbody["certificate_id"].startswith("TR-SCI-")
    assert cbody["iso_21031_sci_breakdown"]["embodied_hardware_M_kgco2"] > 0
    assert cbody["verified_impact"]["conformal_zero_regret_guarantee_pct"] >= 95.0


def test_api_advanced_metrics_and_artifacts():
    resp = client.get("/metrics/advanced")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {
        "marginal_emissions",
        "seasonal_cv_and_ensemble",
        "carbon_cost_pareto",
        "turkiye_impact_roi",
        "thermal_water_nexus",
        "conformal_risk",
        "gpu_power_cap_ttk",
        "iso_sci_embodied",
        "bess_cfe_247",
    }
    # Sanity checks on key findings
    assert 150.0 < body["marginal_emissions"]["overall"]["mef_net_load_gco2_kwh"] < 550.0
    assert body["seasonal_cv_and_ensemble"]["walk_forward_4season_cv"]["24h"]["four_season_mean"]["mape_pct"] < 10.0

    # Thermal-Water Nexus sanity checks (Ankara summer paradox)
    ank_s = body["thermal_water_nexus"]["cities"]["ankara"]["air_evaporative"]["summer_jja"]
    assert ank_s["thermal_aware"]["facility_co2_savings_pct"] > ank_s["grid_only"]["facility_co2_savings_pct"]
    assert ank_s["thermal_over_grid_only"]["extra_water_reduction_pct"] > 10.0

    # Conformal Prediction & Zero-Regret sanity checks
    pr_all = body["conformal_risk"]["risk_aware_scheduling_48h"]["pause_resume"]["all_test_windows"]
    assert pr_all["cqr_gated_zero_regret"]["zero_regret_rate_pct"] > pr_all["point_p50"]["zero_regret_rate_pct"]
    assert body["conformal_risk"]["aci_online_24h"]["empirical_coverage_pct"] >= 86.0

    # GPU Power Cap + TEİAŞ TTK, ISO/IEC 21031 SCI, and 24/7 CFE BESS checks
    assert body["gpu_power_cap_ttk"]["pod_a_realtime_inference_4mw_it"]["adaptive_cap_co2_savings_pct"] > 8.0
    assert body["gpu_power_cap_ttk"]["teias_ttk_demand_response_10mw_dc"]["total_ttk_economic_value_million_try_yr"] > 3.0
    assert body["iso_sci_embodied"]["optimal_deadline_dedicated_idle_hours"] == 24
    assert body["bess_cfe_247"]["software_vs_battery_capex_headline"]["bess_size_reduction_pct"] > 30.0
    assert body["bess_cfe_247"]["national_1gw_hit30_impact"]["turkiye_2030_1gw_full_stack_annual"]["capacity_mw"] == 1000

    # Verify all 9 advanced figures exist
    fig_dir = ROOT / "reports" / "figures"
    for fname in [
        "adv_01_marginal_vs_average_ci.png",
        "adv_02_seasonal_cv_and_slices.png",
        "adv_03_carbon_cost_pareto.png",
        "adv_04_turkiye_dc_impact_roi.png",
        "adv_05_thermal_water_nexus.png",
        "adv_06_conformal_zero_regret.png",
        "adv_07_gpu_powercap_ttk.png",
        "adv_08_iso_sci_embodied.png",
        "adv_09_bess_247_cfe.png",
    ]:
        assert (fig_dir / fname).exists(), f"Missing figure {fname}"


def test_thermal_physics_and_conformal_calibration_properties():
    temps = np.array([5.0, 20.0, 36.0])
    pue_evap = compute_pue(temps, "air_evaporative")
    pue_liq = compute_pue(temps, "liquid_dry_cooler")
    wue_evap = compute_wue_liters_per_kwh(temps, "air_evaporative")
    wue_liq = compute_wue_liters_per_kwh(temps, "liquid_dry_cooler")

    assert np.all(np.diff(pue_evap) > 0)
    assert np.all(pue_liq < pue_evap)
    assert np.all(wue_liq == 0.0)
    assert wue_evap[-1] > wue_evap[0] * 4.0

    rng = np.random.default_rng(42)
    y_cal = rng.normal(400.0, 25.0, size=(300, 12))
    q_lo = np.full_like(y_cal, 385.0)
    q_hi = np.full_like(y_cal, 415.0)
    margins = calibrate_split_cqr(y_cal, q_lo, q_hi, alpha=0.10)
    assert margins.shape == (12,)
    assert np.all(margins > 0.0)
    y_val = rng.normal(400.0, 25.0, size=(1000, 12))
    cov = np.mean((y_val >= 385.0 - margins[None, :]) & (y_val <= 415.0 + margins[None, :]))
    assert 0.87 <= cov <= 0.94
