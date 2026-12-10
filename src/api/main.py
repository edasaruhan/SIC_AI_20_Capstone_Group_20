"""FastAPI service for Turkiye 72h Grid Carbon Intensity Forecasting & Workload Scheduling.

Includes an endpoint compatible with the Green Software Foundation (GSF) Carbon Aware SDK
forecast schema (/emissions/forecasts/current) plus a workload optimization endpoint
(/schedule/optimize) and project benchmark summaries (/metrics/summary).

Run locally:
    uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import json
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.api.inference import get_engine
from src.scheduler.policies import (
    JobSpec,
    schedule_flexible_start,
    schedule_immediate,
    schedule_pause_resume,
)
from src.utils.config import ROOT

app = FastAPI(
    title="Turkiye Grid Carbon Intensity & Carbon-Aware Scheduler API",
    description=(
        "72-hour probabilistic carbon intensity forecasting (CNN-LSTM / TFT with CQR P10-P50-P90) "
        "and deadline-safe AI workload scheduling for Turkiye's national electricity grid (Zone: TR). "
        "Aligned with Green Software Foundation Carbon Aware SDK conventions."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ForecastPointGSF(BaseModel):
    location: str = "TR"
    timestamp: str
    duration: int = 60  # minutes (GSF Carbon Aware SDK convention)
    value: float        # P50 expected carbon intensity (gCO2eq/kWh)
    p10: float
    p50: float
    p90: float
    actual: float | None = None


class GSFEmissionsForecastResponse(BaseModel):
    generatedAt: str
    location: str = "TR"
    model: str
    source: str
    originTime: str
    windowSize: int
    optimalDataPoints: list[ForecastPointGSF]
    forecastData: list[ForecastPointGSF]
    fallbackReason: str | None = None


class ScheduleRequest(BaseModel):
    duration_hours: int = Field(6, ge=1, le=48, description="Total compute runtime needed (hours)")
    deadline_hours: int = Field(48, ge=1, le=72, description="Maximum completion deadline (hours)")
    power_kw: float = Field(7.8, gt=0.0, le=50000.0, description="Job facility power draw (kW)")
    policy: Literal["flexible_start", "pause_resume"] = "pause_resume"
    risk_mode: Literal["p50", "p90"] = "p50"
    min_block_hours: int = Field(2, ge=1, le=24)
    pause_overhead_pct: float = Field(0.02, ge=0.0, le=0.25)
    model: Literal["cnn_lstm", "tft"] = "cnn_lstm"
    mode: Literal["live", "replay"] = "replay"
    origin_index: int | None = None


@app.get("/health")
def health() -> dict:
    engine = get_engine()
    return {
        "status": "ok",
        "location": "TR",
        "models_loaded": ["cnn_lstm", "tft"],
        "epias_live_credentials_configured": engine.has_epias_credentials,
        "replay_origins_available": engine.num_replay_origins,
    }


@app.get("/emissions/forecasts/current", response_model=GSFEmissionsForecastResponse)
def get_current_forecast(
    location: str = Query("TR", description="Electricity grid zone (currently supported: TR)"),
    model: Literal["cnn_lstm", "tft"] = Query("cnn_lstm"),
    mode: Literal["live", "replay"] = Query("replay"),
    origin_index: int | None = Query(None, ge=0),
    windowSize: int = Query(360, ge=60, le=4320, description="Optimal window size in minutes (GSF convention)"),
) -> GSFEmissionsForecastResponse:
    if location.upper() != "TR":
        raise HTTPException(status_code=400, detail="Only Turkiye grid zone 'TR' is supported.")

    engine = get_engine()
    fc = engine.forecast(model_name=model, mode=mode, origin_index=origin_index)

    points = [
        ForecastPointGSF(
            location="TR",
            timestamp=fc["timestamps"][i],
            duration=60,
            value=fc["p50"][i],
            p10=fc["p10"][i],
            p50=fc["p50"][i],
            p90=fc["p90"][i],
            actual=fc["actual"][i] if fc["actual"] is not None else None,
        )
        for i in range(len(fc["timestamps"]))
    ]

    # Pick optimal contiguous window of length ceil(windowSize / 60) hours (GSF SDK behavior)
    win_h = max(1, min(72, int(np.ceil(windowSize / 60))))
    p50_arr = np.asarray(fc["p50"], dtype=float)
    csum = np.concatenate([[0.0], np.cumsum(p50_arr)])
    best_start = int(np.argmin(csum[win_h:] - csum[:-win_h]))
    optimal_points = points[best_start : best_start + win_h]

    return GSFEmissionsForecastResponse(
        generatedAt=fc["generated_at"],
        location="TR",
        model=fc["model"],
        source=fc["source"],
        originTime=fc["origin_time"],
        windowSize=win_h * 60,
        optimalDataPoints=optimal_points,
        forecastData=points,
        fallbackReason=fc["fallback_reason"],
    )


@app.post("/schedule/optimize")
def optimize_schedule(req: ScheduleRequest) -> dict:
    if req.deadline_hours < req.duration_hours:
        raise HTTPException(
            status_code=422,
            detail=f"deadline_hours ({req.deadline_hours}) must be >= duration_hours ({req.duration_hours})",
        )

    engine = get_engine()
    fc = engine.forecast(model_name=req.model, mode=req.mode, origin_index=req.origin_index)
    signal = np.asarray(fc["p90"] if req.risk_mode == "p90" else fc["p50"], dtype=float)
    p50 = np.asarray(fc["p50"], dtype=float)
    actual = np.asarray(fc["actual"], dtype=float) if fc["actual"] is not None else None

    job = JobSpec(
        duration_hours=req.duration_hours,
        deadline_hours=req.deadline_hours,
        power_kw=req.power_kw,
        min_block_hours=req.min_block_hours,
        pause_overhead_pct=req.pause_overhead_pct,
    )

    r_imm = schedule_immediate(p50, job, actual)
    sched_fn = schedule_pause_resume if req.policy == "pause_resume" else schedule_flexible_start
    r_opt = sched_fn(signal, job, actual)

    # Evaluate predicted expected emissions (under P50) alongside risk-signal score
    imm_pred_kg = r_imm.predicted_gco2 / 1000.0
    # Compute expected P50 emissions of the chosen schedule even if selected via P90
    extra_kwh = r_opt.num_pauses * job.pause_overhead_pct * job.power_kw
    idx = np.asarray(r_opt.active_hours, dtype=int)
    opt_pred_gco2 = float(np.sum(p50[idx]) * job.power_kw + extra_kwh * float(np.mean(p50[idx])))
    opt_pred_kg = opt_pred_gco2 / 1000.0
    pred_savings_pct = (imm_pred_kg - opt_pred_kg) / max(imm_pred_kg, 1e-9) * 100.0

    response = {
        "source": fc["source"],
        "model": fc["model"],
        "origin_time": fc["origin_time"],
        "policy": r_opt.policy,
        "risk_mode": req.risk_mode,
        "fallback_reason": fc["fallback_reason"],
        "schedule": {
            "active_hours": r_opt.active_hours,
            "active_timestamps": [fc["timestamps"][h] for h in r_opt.active_hours],
            "wait_hours": r_opt.wait_hours,
            "completion_hour": r_opt.completion_hour,
            "num_pauses": r_opt.num_pauses,
            "deadline_met": r_opt.deadline_met,
            "energy_kwh": round(r_opt.energy_kwh, 2),
        },
        "emissions_predicted": {
            "immediate_kgco2": round(imm_pred_kg, 3),
            "scheduled_kgco2": round(opt_pred_kg, 3),
            "saved_kgco2": round(imm_pred_kg - opt_pred_kg, 3),
            "savings_pct": round(pred_savings_pct, 2),
        },
        "emissions_actual": None,
        "forecast": fc,
    }

    if actual is not None:
        imm_act_kg = r_imm.actual_gco2 / 1000.0
        opt_act_kg = r_opt.actual_gco2 / 1000.0
        act_savings_pct = (imm_act_kg - opt_act_kg) / max(imm_act_kg, 1e-9) * 100.0
        response["emissions_actual"] = {
            "immediate_kgco2": round(imm_act_kg, 3),
            "scheduled_kgco2": round(opt_act_kg, 3),
            "saved_kgco2": round(imm_act_kg - opt_act_kg, 3),
            "savings_pct": round(act_savings_pct, 2),
        }

    return response


@app.get("/metrics/summary")
def get_metrics_summary() -> dict:
    """Return verified M1–M4 project reports for dashboards and audits."""
    reports_dir = ROOT / "reports"
    files = {
        "m1_validation": "validation_metrics.json",
        "phase3_ml_baselines": "ml_baseline_metrics.json",
        "phase4_dl_and_stress_test": "phase4_comparison.json",
        "phase5_scheduler_simulation": "scheduler_simulation_metrics.json",
        "shap_top_features": "shap_top_features.json",
        "tft_interpretability": "tft_interpretability.json",
    }
    payload = {}
    for key, fname in files.items():
        path = reports_dir / fname
        if path.exists():
            payload[key] = json.loads(path.read_text(encoding="utf-8"))
    return payload
