"""Unified 72-hour carbon intensity forecast engine (Live EPİAŞ + Open-Meteo & Test Replay).

Supports:
- ``mode="live"``   : Pulls the latest 168h generation from EPİAŞ (eptr2) and matching
                      past + 72h forecast weather from Open-Meteo across all 5 Turkish
                      regions, then runs CNN-LSTM or TFT with CQR-calibrated P10/P50/P90.
                      Falls back cleanly to the latest historical window if offline or
                      EPİAŞ credentials are not configured.
- ``mode="replay"`` : Serves realistic Historical Forecast test-set trajectories along
                      with ground-truth actual carbon intensity for interactive verification.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
import requests
import torch
from dotenv import load_dotenv

from src.data.preprocess import add_carbon_intensity, add_fuel_groups, clean_generation
from src.features.build_features import add_derived_weather, calendar_features
from src.models.dl_architectures import CNNLSTMForecaster, TemporalFusionTransformer
from src.models.train_dl_models import apply_cqr_margins
from src.utils.config import ROOT, load_config, load_emission_factors, path_from_config

TZ = "Europe/Istanbul"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class ForecastEngine:
    """Loads trained Phase 4 deep learning models and serves 72h P10/P50/P90 forecasts."""

    def __init__(self) -> None:
        load_dotenv(ROOT / ".env")
        self.cfg = load_config()
        self.ef = load_emission_factors()
        self.device = torch.device("cpu")  # Single-sample inference is <15ms on CPU
        models_dir = ROOT / "models"

        self.scalers = joblib.load(models_dir / "dl_scalers.joblib")
        self.past_cols: list[str] = self.scalers["past_cols"]
        self.future_cols: list[str] = self.scalers["future_cols"]
        self.cqr: dict[str, np.ndarray] = self.scalers.get("cqr_margins", {})

        past_dim, future_dim = len(self.past_cols), len(self.future_cols)

        self.cnn_lstm = CNNLSTMForecaster(
            past_dim=past_dim, future_dim=future_dim, hidden_size=96, num_layers=2, dropout=0.25
        ).to(self.device)
        self.cnn_lstm.load_state_dict(
            torch.load(models_dir / "cnn_lstm.pt", map_location=self.device, weights_only=True)
        )
        self.cnn_lstm.eval()

        self.tft = TemporalFusionTransformer(
            past_dim=past_dim, future_dim=future_dim, d_model=64, n_heads=4, num_lstm_layers=2, dropout=0.25
        ).to(self.device)
        self.tft.load_state_dict(
            torch.load(models_dir / "tft.pt", map_location=self.device, weights_only=True)
        )
        self.tft.eval()

        # Pre-load unseen test replay trajectories (realistic Historical Forecast weather)
        npz_path = path_from_config("processed_dir") / "trajectories_dl_test_hist_forecast.npz"
        npz = np.load(npz_path, allow_pickle=True)
        self.replay_origins: np.ndarray = npz["origin_times"]
        self.replay_y_true: np.ndarray = npz["y_true"]
        self.replay_cnn_lstm: np.ndarray = npz["cnn_lstm"]
        self.replay_tft: np.ndarray = npz["tft"]

        # Load hourly dataset summary columns for replay grid telemetry snapshot
        hourly_path = path_from_config("processed_dir") / "hourly_dataset.parquet"
        h_cols = [
            "carbon_intensity",
            "share_renewable",
            "share_wind",
            "share_solar",
            "share_hydro_dam",
            "share_fossil",
            "konya_shortwave_radiation",
            "izmir_wind_speed_100m",
            "balikesir_wind_speed_100m",
            "canakkale_wind_speed_100m",
            "ankara_temperature_2m",
        ]
        self.hourly_telemetry = pd.read_parquet(hourly_path, columns=h_cols)

    @property
    def has_epias_credentials(self) -> bool:
        return bool(os.getenv("EPTR_USERNAME") and os.getenv("EPTR_PASSWORD"))

    @property
    def num_replay_origins(self) -> int:
        return int(len(self.replay_origins))

    def _run_model(self, model_name: str, past_raw: np.ndarray, future_raw: np.ndarray) -> np.ndarray:
        """Run CNN-LSTM or TFT on (168, P) & (72, F) arrays -> calibrated (72, 3) gCO2eq/kWh."""
        past_s = self.scalers["past_scaler"].transform(past_raw).astype(np.float32)
        fut_s = self.scalers["future_scaler"].transform(future_raw).astype(np.float32)

        x_p = torch.from_numpy(past_s).unsqueeze(0).to(self.device)
        x_f = torch.from_numpy(fut_s).unsqueeze(0).to(self.device)

        model = self.tft if model_name == "tft" else self.cnn_lstm
        with torch.no_grad():
            out = model(x_p, x_f).cpu().numpy()  # (1, 72, 3)

        preds = out * float(self.scalers["target_std"]) + float(self.scalers["target_mean"])
        preds = np.sort(preds, axis=-1)
        if model_name in self.cqr:
            preds = apply_cqr_margins(preds, self.cqr[model_name])
        return preds[0]  # (72, 3) -> P10, P50, P90

    def _fetch_live_inputs(self) -> tuple[pd.Timestamp, np.ndarray, np.ndarray]:
        """Fetch latest 168h EPİAŞ generation + past/72h-forecast Open-Meteo weather."""
        from eptr2 import EPTR2

        now_tr = pd.Timestamp.now(tz=TZ).floor("h")
        start_str = (now_tr - pd.Timedelta(days=9)).strftime("%Y-%m-%d")
        end_str = now_tr.strftime("%Y-%m-%d")

        client = EPTR2(use_dotenv=True, recycle_tgt=True)
        raw_epias = client.call("rt-gen", start_date=start_str, end_date=end_str)
        raw_epias["date"] = pd.to_datetime(raw_epias["date"]).dt.tz_convert(TZ)
        raw_epias = (
            raw_epias.drop(columns=["hour"], errors="ignore")
            .drop_duplicates(subset="date")
            .set_index("date")
            .sort_index()
        )
        full_idx = pd.date_range(raw_epias.index.min(), raw_epias.index.max(), freq="h", tz=TZ)
        raw_epias = raw_epias.reindex(full_idx)

        source_cols = [c for c in self.ef if c in raw_epias.columns]
        report: dict = {}
        gen_df = clean_generation(raw_epias, source_cols, max_gap=6, report=report)
        gen_df[source_cols] = gen_df[source_cols].ffill().bfill()
        gen_df = add_carbon_intensity(gen_df, source_cols, self.ef)
        gen_df = add_fuel_groups(gen_df)

        origin_ts = gen_df.index.max()
        past_idx = pd.date_range(origin_ts - pd.Timedelta(hours=167), origin_ts, freq="h", tz=TZ)
        future_idx = pd.date_range(origin_ts + pd.Timedelta(hours=1), origin_ts + pd.Timedelta(hours=72), freq="h", tz=TZ)
        combined_idx = past_idx.union(future_idx)

        # Fetch live Open-Meteo weather (past 10 days + 5 forecast days covers past 168h & next 72h)
        w_vars = ",".join(self.cfg["open_meteo"]["hourly_variables"])
        weather_frames = []
        for region, r_cfg in self.cfg["weather_regions"].items():
            resp = requests.get(
                OPEN_METEO_FORECAST_URL,
                params={
                    "latitude": r_cfg["latitude"],
                    "longitude": r_cfg["longitude"],
                    "hourly": w_vars,
                    "past_days": 10,
                    "forecast_days": 5,
                    "timezone": TZ,
                },
                timeout=30,
            )
            resp.raise_for_status()
            w = pd.DataFrame(resp.json()["hourly"])
            w["date"] = pd.to_datetime(w["time"]).dt.tz_localize(TZ)
            w = w.drop(columns=["time"]).set_index("date").add_prefix(f"{region}_")
            weather_frames.append(w)

        weather = pd.concat(weather_frames, axis=1).reindex(combined_idx).interpolate(
            method="time", limit_direction="both"
        )
        weather = add_derived_weather(weather, self.cfg)
        cal = calendar_features(combined_idx)

        past_df = gen_df.reindex(past_idx).join(weather.reindex(past_idx)).join(cal.reindex(past_idx))
        future_df = weather.reindex(future_idx).join(cal.reindex(future_idx))
        last = past_df.iloc[-1]
        snapshot = {
            "carbon_intensity": round(float(last["carbon_intensity"]), 1),
            "renewable_share_pct": round(float(last["share_renewable"]) * 100.0, 1),
            "fossil_share_pct": round(float(last["share_fossil"]) * 100.0, 1),
            "wind_share_pct": round(float(last["share_wind"]) * 100.0, 1),
            "solar_share_pct": round(float(last["share_solar"]) * 100.0, 1),
            "hydro_share_pct": round(float(last["share_hydro_dam"]) * 100.0, 1),
            "wind_100m_kmh": round(float(last["wind100_mean"]), 1),
            "konya_solar_wm2": round(float(last["solar_radiation_mean"]), 0),
            "ankara_temp_c": round(float(last["temp_ankara"]), 1),
        }

        return (
            origin_ts,
            past_df[self.past_cols].to_numpy(dtype=np.float32),
            future_df[self.future_cols].to_numpy(dtype=np.float32),
            snapshot,
        )

    def forecast(
        self,
        model_name: str = "cnn_lstm",
        mode: str = "replay",
        origin_index: int | None = None,
    ) -> dict:
        """Return a 72-hour forecast dictionary with timestamps, P10/P50/P90, and optional actuals."""
        if model_name not in ("cnn_lstm", "tft"):
            raise ValueError("model_name must be 'cnn_lstm' or 'tft'")

        fallback_reason = None
        if mode == "live":
            if not self.has_epias_credentials:
                fallback_reason = "EPİAŞ credentials (.env) not found; serving latest replay window."
            else:
                try:
                    origin_ts, past_raw, future_raw, snapshot = self._fetch_live_inputs()
                    preds = self._run_model(model_name, past_raw, future_raw)
                    timestamps = [
                        (origin_ts + pd.Timedelta(hours=h)).isoformat() for h in range(1, 73)
                    ]
                    return {
                        "source": "live_epias_open_meteo",
                        "model": model_name,
                        "location": "TR",
                        "generated_at": datetime.now().astimezone().isoformat(),
                        "origin_time": origin_ts.isoformat(),
                        "timestamps": timestamps,
                        "p10": np.round(preds[:, 0].astype(float), 2).tolist(),
                        "p50": np.round(preds[:, 1].astype(float), 2).tolist(),
                        "p90": np.round(preds[:, 2].astype(float), 2).tolist(),
                        "actual": None,
                        "grid_snapshot": snapshot,
                        "fallback_reason": None,
                    }
                except Exception as exc:
                    fallback_reason = f"Live fetch unavailable ({exc}); serving latest replay window."

        # Replay mode (unseen test set with realistic Historical Forecast weather)
        if origin_index is None:
            idx = len(self.replay_origins) - 1
        else:
            idx = max(0, min(int(origin_index), len(self.replay_origins) - 1))

        origin_ts = pd.Timestamp(self.replay_origins[idx])
        preds = self.replay_tft[idx] if model_name == "tft" else self.replay_cnn_lstm[idx]
        actual = self.replay_y_true[idx]
        timestamps = [(origin_ts + pd.Timedelta(hours=h)).isoformat() for h in range(1, 73)]

        row = self.hourly_telemetry.loc[origin_ts]
        wind_mean = float(
            np.mean([row["izmir_wind_speed_100m"], row["balikesir_wind_speed_100m"], row["canakkale_wind_speed_100m"]])
        )
        snapshot = {
            "carbon_intensity": round(float(row["carbon_intensity"]), 1),
            "renewable_share_pct": round(float(row["share_renewable"]) * 100.0, 1),
            "fossil_share_pct": round(float(row["share_fossil"]) * 100.0, 1),
            "wind_share_pct": round(float(row["share_wind"]) * 100.0, 1),
            "solar_share_pct": round(float(row["share_solar"]) * 100.0, 1),
            "hydro_share_pct": round(float(row["share_hydro_dam"]) * 100.0, 1),
            "wind_100m_kmh": round(wind_mean, 1),
            "konya_solar_wm2": round(float(row["konya_shortwave_radiation"]), 0),
            "ankara_temp_c": round(float(row["ankara_temperature_2m"]), 1),
        }

        return {
            "source": "replay_fallback" if fallback_reason else "unseen_test_replay_hist_forecast",
            "model": model_name,
            "location": "TR",
            "generated_at": datetime.now().astimezone().isoformat(),
            "origin_time": origin_ts.isoformat(),
            "origin_index": idx,
            "timestamps": timestamps,
            "p10": np.round(preds[:, 0].astype(float), 2).tolist(),
            "p50": np.round(preds[:, 1].astype(float), 2).tolist(),
            "p90": np.round(preds[:, 2].astype(float), 2).tolist(),
            "actual": np.round(actual.astype(float), 2).tolist(),
            "grid_snapshot": snapshot,
            "fallback_reason": fallback_reason,
        }


@lru_cache(maxsize=1)
def get_engine() -> ForecastEngine:
    return ForecastEngine()
