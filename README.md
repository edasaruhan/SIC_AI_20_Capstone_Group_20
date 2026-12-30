# Carbon & Cost-Aware AI Workload Scheduling for Turkiye

Forecasting Turkiye's electricity grid carbon intensity (`gCO₂eq/kWh`) 1 to 72 hours ahead and scheduling flexible AI training jobs into cleaner, cheaper, and cooler operating windows.

Built as an individual **Samsung Innovation Campus AI Capstone** project by **Irmak Yılmaz** (Grid Zone: `TR` · UN SDGs 6, 7, 9, 13).

![3D AI Data Center Studio — Live 48h Replay, NVL72 Hall, and Liquid Cooling CDU](docs/media/demo_3d_studio.gif)

*Interactive 3D simulator (`frontend/`) showing a 10 MW Ankara AI data center reacting in real time to 48-hour EPİAŞ carbon intensity, Day-Ahead PTF electricity prices, and ambient cooling load. [Download full 720p video (MP4, 1.5 MB)](docs/media/demo_3d_studio.mp4).*

---

## The Problem in Plain Terms

Turkiye's electricity carbon intensity can swing by more than **200 gCO₂eq/kWh within a single day** as solar, wind, hydro, and gas plants ramp up and down. Large AI training runs are flexible enough to pause, resume, or shift by 12–48 hours, yet most data centers start jobs immediately regardless of grid emissions, electricity prices, or outside cooling temperatures.

Scheduling blindly on a single metric also creates hidden traps:

- **Carbon-only scheduling** pushes jobs into high-price evening/midday windows and increases wholesale electricity bills (**+10.5%**).
- **Cost-only scheduling** shifts jobs to cheap coal-heavy overnight hours and increases emissions (**+2.2%**).
- **Grid-only scheduling in summer** chases midday solar right during Ankara's 34–38 °C heat peaks, driving up cooling PUE and evaporative water use (**+19.0%**).

This project solves all three together using real Turkish grid, market, and weather data.

---

## How It Works

1. **Data (`src/data/`)** — Pulls 3 full years (2023–2025, `26,304` hours) of hourly source-level generation and Day-Ahead PTF prices from EPİAŞ, paired with hourly Open-Meteo ERA5 & Historical Forecast weather across 5 Turkish regions (Konya, İzmir, Balıkesir, Çanakkale, Ankara).
2. **Forecasting (`src/models/`)** — Trains Optuna-tuned LightGBM, XGBoost, PyTorch CNN-LSTM, and Temporal Fusion Transformer (TFT) models with leakage-free chronological splits and **Online Adaptive Conformal Prediction (CQR + ACI)** for calibrated 80%/90% uncertainty bands.
3. **Scheduling (`src/scheduler/`, `src/analysis/`)** — Uses dynamic programming (`Flexible Start` and `Pause & Resume` with checkpoint overhead) to co-optimize grid carbon, EPİAŞ PTF cost, ambient cooling `PUE(T)`, and conformal tail risk, while exporting ready-to-run **Slurm `sbatch`** scripts and **Kubernetes `CronJob` YAML**.
4. **API & 3D Studio (`src/api/`, `frontend/`)** — Serves live 72h forecasts in Green Software Foundation (GSF) Carbon Aware SDK format and drives an interactive Three.js 3D data center simulator plus a scientific evidence dashboard.

---

## Key Results (2023–2025 Real Data)

| Area | What Was Tested | Verified Finding |
|---|---|---|
| **Dataset Accuracy (M1)** | Calculated EPİAŞ CI vs. Electricity Maps TR (`26,301` hrs) | **+0.35% avg diff**, MAE `2.24 g`, Pearson `r = 0.9987` |
| **4-Season Forecast (M2–M3)** | Expanding-window walk-forward CV (`8,760` hrs, all 4 seasons) | **4.00% mean MAPE** at 24h (`+25%` to `+48%` RMSE vs. Naive); Hybrid Tree+DL ensemble beats all single models at 48h & 72h under realistic weather forecasts |
| **Carbon + PTF Pareto** | Co-optimizing CI and EPİAŞ PTF across 48h deadlines | Balanced knee (`α = 0.70`) cuts **CO₂ by 7.89% and electricity bills by 12.38% simultaneously** (`100%` deadlines met) |
| **Marginal Emissions (MEF)** | Hawkes/Callaway net-load regression across 15 fuel types | Net-load MEF is **268.9 gCO₂eq/kWh** (`R² = 0.682`): Dammed Hydro (`47.3%`) and Natural Gas (`37.2%`) absorb hourly shifts while Coal (`9.0%`) runs mostly as baseload |
| **Thermal & Water Nexus** | Facility `PUE(T) × CI(t)` across Ankara, İzmir, and Konya | In Ankara summer, thermal-aware scheduling lifts true facility CO₂ cuts (`7.88% → 9.68%`) and cuts evaporative water by **15.5%** vs. grid-only; closed-loop NVL72 liquid cooling saves **37.56M L/yr** (15 Olympic pools) on a 10 MW site |
| **Zero-Regret Reliability** | Split CQR + Online ACI across `1,308` unseen 48h test jobs | Online ACI keeps **88.9%** coverage across seasonal drift (vs. `83.4%` static); CQR-Gated scheduling achieves **97.02% zero-regret rate** and cuts worst-case `P99` tail loss on volatile windows from `-1.36%` to **`-0.30%`** |
| **GPU Power Cap & TEİAŞ TTK** | Zeus/Perseus DVFS on 40% live inference (Pod A) + 3.13 MW `<60s` grid flex | Optimizes 100% of facility: cuts live inference CO₂ by **11.1%** & PTF bill by **11.2%** (`+1.8%` avg latency); TEİAŞ TTK adds **+7.26M TL/yr** (`€175k/yr`) |
| **ISO/IEC 21031 Scope 3 SCI** | Operational + GPU manufacturing embodied carbon (`M`) over `0h–72h` | Dedicated idle GPUs hit optimal net SCI at **24h** (`-5.38%`) before idle Scope 3 erodes gains at `72h` (`-0.67%`); multi-tenant backfill achieves **`-11.73%`** net SCI + live `POST /schedule/certificate` export |
| **24/7 CFE BESS & 1 GW HIT-30** | Hourly 24/7 CFE vs. annual YEK-G + LFP battery sizing & 2030 `1 GW` target | Flexible AI load cuts LFP battery size by **60.4%** (**`$17.03M` / `673M TL`** CAPEX saved per 10 MW site); 1 GW national fleet saves **396 ktCO₂/yr**, **3.19 Bn TL/yr** (`€108.5M/yr`), **312 MW** grid reserve, and **3.76 Bn L/yr** water |

![Evidence Dashboard — Thermal-Water Nexus, Conformal Prediction Cone, and Pareto Frontier](docs/media/evidence_dashboard.png)

*Live Evidence tab (`Kanıtlar`) inside the web app showing the Ankara summer cooling paradox, 72-hour calibrated conformal uncertainty cone, zero-regret table, and Carbon–PTF Pareto curve.*

---

## Project Layout

```text
├── src/
│   ├── data/          # EPİAŞ generation & PTF fetchers, Open-Meteo weather, Electricity Maps validation
│   ├── features/      # 119 leakage-free calendar, holiday/Bayram, lag, and regional weather features
│   ├── models/        # LightGBM, XGBoost, CNN-LSTM, TFT, 4-season CV, and Hybrid Ensemble
│   ├── scheduler/     # Pause-Resume DP, Carbon-PTF Pareto optimizer, Slurm & Kubernetes exporters
│   ├── analysis/      # Marginal emissions (MEF), Thermal/Water Nexus, Conformal Risk, and DC ROI
│   ├── api/           # FastAPI service (GSF Carbon Aware SDK schema + live inference engine)
│   └── dashboard/     # Secondary Plotly/Streamlit analytics dashboard
├── frontend/          # React 19 + TypeScript + Three.js 3D Data Center Studio & Evidence UI
├── tests/             # 20 unit & API integration tests (pytest)
├── reports/           # Verified JSON benchmark metrics and publication PNG figures
└── docs/              # Submitted Word reports (.docx) and README demo media
```

---

## Running Locally

### 1. Python Environment & Tests
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Optional: add EPİAŞ credentials for live mode (replay works offline)

pytest -q                     # 20 passing tests
```

### 2. Start Backend API (Port `8088`)
```powershell
uvicorn src.api.main:app --host 127.0.0.1 --port 8088 --reload
```
- Swagger API docs: `http://127.0.0.1:8088/docs`
- GSF-compatible forecast: `http://127.0.0.1:8088/emissions/forecasts/current?location=TR&mode=replay`

### 3. Start 3D Data Center Studio (Port `5173`)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173/` (proxies `/api` to port `8088`).

### 4. Optional: Streamlit Dashboard or Docker
```powershell
streamlit run src/dashboard/app.py          # http://127.0.0.1:8501
docker compose up --build                   # Full containerized stack
```

---

## Reports, Presentation & Documentation (`docs/`)

- [`docs/presentation/sunum.html`](docs/presentation/sunum.html) — 10-slide bespoke Swiss-editorial interactive keynote (100% Turkish native animated SVG charts, embedded 720p 3D Studio video, `G` slide grid, `N` speaker cues, `F` fullscreen, `P` PDF)
- [`docs/presentation/Turkiye_AI_Karbon_Sunum.pptx`](docs/presentation/Turkiye_AI_Karbon_Sunum.pptx) — Native editable 10-slide PowerPoint with synced 2× Retina Turkish vector charts
- [`docs/Idea_Proposal.docx`](docs/Idea_Proposal.docx) — Problem statement, motivation, and scope
- [`docs/Concept_Note_and_Implementation_Plan.docx`](docs/Concept_Note_and_Implementation_Plan.docx) — System architecture, data sources, and milestones (M1–M5)
- [`docs/Data_Preparation_Feature_Engineering_and_Model_Exploration.docx`](docs/Data_Preparation_Feature_Engineering_and_Model_Exploration.docx) — Data validation, EDA, feature engineering, ML/DL experiments, and scheduling results
- [`docs/Model_Refinement_and_Test_Submission.docx`](docs/Model_Refinement_and_Test_Submission.docx) — Model refinement, 4-season CV, Hybrid Ensemble, Carbon–PTF Pareto, Thermal/Conformal/Power-Cap/ISO-21031/BESS validations, and deployment summary
