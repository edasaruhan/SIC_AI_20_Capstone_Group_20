# Carbon Footprint Optimization for AI and Data Centers in Turkiye

Multi-horizon (1h–72h) probabilistic electricity grid carbon intensity forecasting and carbon-aware workload scheduling system tailored for Turkiye's national electricity grid (Zone: `TR`).

**Author:** Irmak Yılmaz (Samsung Innovation Campus AI Capstone — Individual Project)  
**Aligned UN SDGs:** SDG 7 (Affordable and Clean Energy) · SDG 9 (Industry, Innovation, and Infrastructure) · SDG 13 (Climate Action)

---

## Verified Milestone Results (M1 – M5)

| Milestone | Target | Verified Result | Status |
|---|---|---|---|
| **M1: Verified Turkiye Dataset** | 2–3 yr hourly data, `< 5%` avg diff vs Electricity Maps TR | 26,304 hours (2023–2025, 0 missing); **+0.35% avg diff**, MAE `2.24`, MAPE `0.53%`, Pearson `r = 0.9987` | Passed |
| **M2: ML Baselines (MLflow)** | Trees beat Seasonal Naive by `>= 20%` RMSE (24h–72h) | LightGBM & XGBoost beat Seasonal Naive by **+43.6% to +51.5% RMSE** across 24h, 48h, and 72h | Passed |
| **M3: Best Forecasting Model** | CNN-LSTM & TFT tested; best `< 10%` MAPE + P10/P50/P90 + SHAP | All 4 models achieve **3.17%–3.94% MAPE** (ERA5) and **3.80%–4.56% MAPE** under realistic Open-Meteo Historical Forecasts; CQR-calibrated TFT PI80 coverage = **81.0%** | Passed |
| **M4: Workload Simulator** | `8%–18%` CO2 savings (24h–48h deadlines), `100%` deadlines met | **9.27%–9.87% CO2 saved** (6h GPU job, 48h deadline, realistic forecast; up to **11.19%** for 2h jobs), **85.8% of Oracle**, **100% deadlines met** | Passed |
| **M5: Working API & Dashboard** | FastAPI (GSF SDK format) + Streamlit + Docker on live data | FastAPI (`/emissions/forecasts/current`, `/schedule/optimize`), Plotly Streamlit dashboard, live EPİAŞ + Open-Meteo inference, Docker Compose & `15/15` passing tests | Passed |

---

## Five-Layer System Architecture

1. **Data Collection (`src/data/fetch_epias.py`, `src/data/fetch_weather.py`)**: Monthly-cached EPİAŞ Transparency Platform (`rt-gen` via `eptr2`) and Open-Meteo ERA5 + Historical Forecast weather across 5 Turkish regions (**Konya**, **İzmir**, **Balıkesir**, **Çanakkale**, **Ankara**).
2. **Preprocessing, Validation & Feature Engineering (`src/data/preprocess.py`, `src/data/validate_electricity_maps.py`, `src/features/build_features.py`)**: UTC+3 alignment, IPCC AR5 weighted lifecycle carbon intensity (`gCO2eq/kWh`), Electricity Maps TR audit, 119 leakage-free features (lags, rolling stats, cyclical sin/cos, Turkish holidays & Bayrams, regional weather + $v^3$ wind proxy), and `70/15/15` chronological embargo splits.
3. **Forecasting Models (`src/models/`)**:
   - Tabular ML (`train_ml_baselines.py`, `evaluate_ml.py`): Seasonal Naive (24h/168h), Ridge (`StandardScaler`), Optuna-tuned LightGBM (+ P10/P50/P90 quantile regressors) & XGBoost, MLflow SQLite tracking, TreeSHAP explanations.
   - Deep Learning (`sequence_dataset.py`, `dl_architectures.py`, `train_dl_models.py`, `stress_test_weather.py`): PyTorch **CNN-LSTM** (CarbonCast-inspired) and **Temporal Fusion Transformer (TFT)** predicting continuous `1h..72h` trajectories with Split Conformal Quantile Regression (CQR) calibration and Historical Forecast stress testing.
4. **Workload Shifting Simulator (`src/scheduler/policies.py`, `src/scheduler/simulate.py`)**: `Immediate`, `Flexible Start`, exact dynamic-programming `Pause & Resume` (minimum continuous block + checkpoint energy penalty), P90 risk-aware scheduling, and multi-job `ClusterCapacityCap` rebound-effect prevention.
5. **Serving & UI (`src/api/`, `src/dashboard/`, `frontend/`, `Dockerfile`, `docker-compose.yml`)**: FastAPI REST service (Green Software Foundation Carbon Aware SDK compatible), live EPİAŞ + Open-Meteo 72h inference engine, custom React/TypeScript prototype (`VOLT // ANKARA`), and interactive Plotly Streamlit dashboard with CSV/JSON report export.

---

## Project Documents (`docs/`)

- `docs/Idea_Proposal.docx` — Initial project proposal and problem framing
- `docs/Concept_Note_and_Implementation_Plan.docx` — Architecture, milestones (M1–M5), and implementation plan
- `docs/Data_Preparation_Feature_Engineering_and_Model_Exploration.docx` — Full technical report covering data preparation, EDA, feature engineering, ML/DL benchmarks, and workload scheduling results

---

## Quick Start

### 1. Local Setup & Pipeline
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Configure EPİAŞ Transparency Platform credentials for live forecasts
Copy-Item .env.example .env

# Run unit & API integration tests
pytest -v
```

### 2. Run FastAPI Service (Port 8088)
```powershell
uvicorn src.api.main:app --host 127.0.0.1 --port 8088 --reload
# Interactive Swagger docs: http://127.0.0.1:8088/docs
# GSF-compatible forecast:  http://127.0.0.1:8088/emissions/forecasts/current?location=TR&mode=live
```

### 3. Run Interactive Web Prototype — VOLT // ANKARA (React + Vite, Port 5173)
```powershell
cd frontend
npm install
npm run dev
# Prototype URL: http://localhost:5173 (proxies /api -> http://127.0.0.1:8088)
```

### 4. Run Interactive Streamlit Dashboard (Port 8501)
```powershell
streamlit run src/dashboard/app.py
# Dashboard URL: http://localhost:8501
```

### 5. Run with Docker Compose
```powershell
docker compose up --build
```
