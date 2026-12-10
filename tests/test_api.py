"""Integration tests for the Phase 6 FastAPI service (GSF Carbon Aware SDK + Scheduler)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["location"] == "TR"
    assert "cnn_lstm" in body["models_loaded"]
    assert "tft" in body["models_loaded"]


def test_gsf_current_forecast_schema_and_monotonic_quantiles():
    resp = client.get(
        "/emissions/forecasts/current",
        params={"location": "TR", "model": "cnn_lstm", "mode": "replay", "windowSize": 360},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["location"] == "TR"
    assert len(body["forecastData"]) == 72
    assert len(body["optimalDataPoints"]) == 6
    for pt in body["forecastData"]:
        assert pt["p10"] <= pt["p50"] <= pt["p90"]
        assert pt["duration"] == 60


def test_gsf_rejects_unsupported_location():
    resp = client.get("/emissions/forecasts/current", params={"location": "US-CAL"})
    assert resp.status_code == 400


def test_schedule_optimize_pause_resume_and_p90():
    payload = {
        "duration_hours": 6,
        "deadline_hours": 48,
        "power_kw": 7.8,
        "policy": "pause_resume",
        "risk_mode": "p90",
        "min_block_hours": 2,
        "pause_overhead_pct": 0.02,
        "model": "tft",
        "mode": "replay",
        "origin_index": 500,
    }
    resp = client.post("/schedule/optimize", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["schedule"]["deadline_met"] is True
    assert len(body["schedule"]["active_hours"]) == 6
    assert body["schedule"]["completion_hour"] <= 48
    assert body["emissions_predicted"]["scheduled_kgco2"] <= body["emissions_predicted"]["immediate_kgco2"] + 0.5
    assert body["emissions_actual"] is not None


def test_schedule_rejects_impossible_deadline():
    resp = client.post("/schedule/optimize", json={"duration_hours": 10, "deadline_hours": 6})
    assert resp.status_code == 422


def test_metrics_summary_endpoint():
    resp = client.get("/metrics/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["m1_validation"]["m1_average_difference_under_5pct"] is True
    assert body["phase5_scheduler_simulation"]["milestone_m4"]["m4_passed"] is True
