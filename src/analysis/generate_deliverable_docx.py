"""Build Data_Preparation_Feature_Engineering_and_Model_Exploration.docx.

Matches the plain academic typography and table layout of
Concept_Note_and_Implementation_Plan.docx:
- Times New Roman 11.5 pt body, pure black text, 1.0 in margins
- 16 pt bold title, 14 pt bold part headings, 12.5 pt bold section headings
- Plain Table Grid tables with light gray (#F2F2F2) header row and 10 pt text
- Plain light-gray (#F7F7F7) monospace code blocks

Usage:
    python -m src.analysis.generate_deliverable_docx
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt

from src.utils.config import ROOT

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
OUT_PATH = ROOT / "docs" / "Data_Preparation_Feature_Engineering_and_Model_Exploration.docx"


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=55, bottom=55, left=85, right=85) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_part_heading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(14)


def add_section_heading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(12.5)


def add_subheading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold = True
    r.italic = True


def add_body(doc: Document, text: str, bold_prefix: str | None = None, space_after: float = 5) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
    p.add_run(text)


def add_bullet(doc: Document, bold_prefix: str, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(3)
    r0 = p.add_run(bold_prefix)
    r0.bold = True
    p.add_run(text)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], bold_first_col: bool = True) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, "F2F2F2")
        set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(10.5)

    for r_idx, row in enumerate(rows):
        cells = table.rows[r_idx + 1].cells
        for c_idx, val in enumerate(row):
            cell = cells[c_idx]
            set_cell_margins(cell, top=48, bottom=48, left=80, right=80)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            r.font.size = Pt(10.0)
            if bold_first_col and c_idx == 0:
                r.bold = True

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, filename: str, caption: str, width_in: float = 6.2) -> None:
    path = FIGURES / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing figure: {path}")

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    r = p_cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(10.0)


def add_code_block(doc: Document, title: str, code: str) -> None:
    p_lbl = doc.add_paragraph()
    p_lbl.paragraph_format.space_before = Pt(6)
    p_lbl.paragraph_format.space_after = Pt(2)
    p_lbl.paragraph_format.keep_with_next = True
    r_lbl = p_lbl.add_run(title)
    r_lbl.bold = True
    r_lbl.font.size = Pt(10.5)

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, "F7F7F7")
    set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(code.strip("\n"))
    r.font.name = "Courier New"
    r.font.size = Pt(8.5)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def build_document() -> Path:
    dq = json.loads((REPORTS / "data_quality_report.json").read_text(encoding="utf-8"))
    val = json.loads((REPORTS / "validation_metrics.json").read_text(encoding="utf-8"))
    eda = json.loads((REPORTS / "eda_summary.json").read_text(encoding="utf-8"))
    ml = json.loads((REPORTS / "ml_baseline_metrics.json").read_text(encoding="utf-8"))
    p4 = json.loads((REPORTS / "phase4_comparison.json").read_text(encoding="utf-8"))
    dl = json.loads((REPORTS / "dl_metrics.json").read_text(encoding="utf-8"))
    shap_top = json.loads((REPORTS / "shap_top_features.json").read_text(encoding="utf-8"))

    doc = Document()

    # Exact match to Concept_Note_and_Implementation_Plan.docx: 1.0 in margins, Times New Roman 11.5 pt
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11.5)
    normal.paragraph_format.space_after = Pt(4)

    # Document Title & Metadata (matching Concept Note header exactly)
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_after = Pt(10)
    r_title = p_title.add_run("Data Preparation, Feature Engineering, and Model Exploration")
    r_title.bold = True
    r_title.font.size = Pt(16.0)

    add_body(doc, "Carbon Footprint Optimization for AI and Data Centers in Turkiye via Grid Carbon Intensity Forecasting", bold_prefix="Project Title: ", space_after=4)
    add_body(doc, "Irmak Yılmaz", bold_prefix="Team Member (Individual Project): ", space_after=4)
    add_body(doc, "SDG 7 (Affordable and Clean Energy), SDG 9 (Industry, Innovation, and Infrastructure), SDG 13 (Climate Action)", bold_prefix="Aligned UN SDGs: ", space_after=4)
    add_body(doc, "December 2026", bold_prefix="Date: ", space_after=8)

    # =========================================================================
    # PART 1: DATA PREPARATION / FEATURE ENGINEERING
    # =========================================================================
    add_part_heading(doc, "Data Preparation/Feature Engineering")

    # 1. Overview
    add_section_heading(doc, "1. Overview")
    add_body(
        doc,
        "The goal of this project is to predict the hourly carbon intensity (gCO2eq/kWh) of Turkiye's electricity grid 24 to 72 hours ahead so flexible AI and data center jobs can be moved to cleaner hours. Because hourly grid emissions depend on past generation patterns, upcoming weather (especially wind and sunlight), and calendar demand changes, preparing the raw data properly is the most important step before training any model.",
    )
    add_body(
        doc,
        "In time-series problems, small mistakes in alignment, scaling, or splitting can leak future information into the training set and produce unrealistic test scores. In this phase, we collected three full years of hourly electricity and weather records (2023 to 2025, 26,304 hours), cleaned the raw series, calculated and validated the carbon intensity target against Electricity Maps TR, explored daily and seasonal patterns, engineered 119 time-ordered features, and built a strict chronological train/validation/test split.",
    )

    # 2. Data Collection
    add_section_heading(doc, "2. Data Collection")
    add_body(
        doc,
        "The dataset combines three public time-series sources covering January 1, 2023 to December 31, 2025 (1,096 days, or 26,304 hourly rows). All files were saved locally in Apache Parquet format so the full pipeline runs repeatably without making repeated API calls.",
    )
    add_table(
        doc,
        ["Data Source", "Collection Method", "Coverage and Columns", "Purpose"],
        [
            [
                "EPİAŞ Transparency Platform",
                "Python API client eptr2 (src/data/fetch_epias.py), downloaded in 36 monthly chunks",
                "2023–2025, 26,304 hourly rows; 15 fuel types (MWh), total generation, and importExport",
                "Primary source for fuel shares and target carbon intensity",
            ],
            [
                "Open-Meteo Weather API",
                "REST API (src/data/fetch_weather.py), both ERA5 Archive and Historical Forecast",
                "26,304 hourly rows for 5 regions: Konya (solar), İzmir, Balıkesir, Çanakkale (wind), Ankara (demand)",
                "Weather inputs: radiation, cloud cover, 10m/100m wind speed, temperature",
            ],
            [
                "Electricity Maps (Zone: TR)",
                "Academic hourly CSV files (2023–2025) stored under data/raw/electricity_maps/",
                "26,301 matched hourly rows (UTC converted to UTC+3); life-cycle and direct gCO2eq/kWh",
                "External check to verify our calculated target (Milestone M1)",
            ],
            [
                "IPCC AR5 & ETKB EVÇED",
                "Local JSON config (config/emission_factors.json)",
                "Lifecycle emission factors per fuel type and official national average (434 gCO2eq/kWh)",
                "Converts hourly MWh by source into gCO2eq/kWh",
            ],
        ],
    )
    add_body(
        doc,
        "During collection, EPİAŞ timestamps were standardized to Europe/Istanbul (UTC+3), and Open-Meteo queries used timezone='Europe/Istanbul'. We also downloaded Open-Meteo's Historical Forecast archive (past actual weather forecasts) in addition to ERA5 reanalysis so we could later test how the models behave under realistic forecast weather.",
    )

    # 3. Data Cleaning
    add_section_heading(doc, "3. Data Cleaning")
    add_body(
        doc,
        "Raw electricity and weather files were checked and cleaned in src/data/preprocess.py, and every check was saved to reports/data_quality_report.json. The main findings and cleaning steps were:",
    )
    add_bullet(
        doc,
        "Missing Values and Time Alignment: ",
        f"Reindexing EPİAŞ to a complete 1-hour grid confirmed all {dq['raw_rows']:,} hours were present, with {dq['missing_hours_before_interpolation']} missing EPİAŞ hours and {dq['weather_missing_values_filled']} missing weather values. Even so, the script keeps time-based linear interpolation for short gaps up to 3 hours and flags longer outages (flag_long_gap) so live future runs stay safe.",
    )
    add_bullet(
        doc,
        "Negative Sensor Readings: ",
        f"Checking all 15 domestic generation columns showed {dq['negative_values_clipped']['sun']} small negative numbers in the solar ('sun') column (between -2.98 and -0.01 MWh) during night hours. These are small metering artifacts rather than real generation, so they were clipped to 0.0 MWh.",
    )
    add_bullet(
        doc,
        "Cross-Border Electricity Trade: ",
        "The importExport column had 11,748 negative entries representing net exports. Because our target measures Turkiye's domestic generation carbon intensity, importExport was excluded from the weighted average.",
    )
    add_bullet(
        doc,
        "Low-Generation Days (Kept as Real Events): ",
        f"Comparing hourly generation to a 7-day rolling median flagged {dq['low_generation_hours_flagged']} low-generation hours across {len(dq['low_generation_days'])} days. Checking the dates showed they fell on major national holidays such as Ramazan Bayramı and Kurban Bayramı (for example, June 5–9, 2025), when factory and office demand drops sharply. We kept these rows instead of deleting them and added Turkish holiday and Bayram features so the models can learn them.",
    )
    add_bullet(
        doc,
        "Target Calculation and Validation (Milestone M1): ",
        "Hourly carbon intensity CI_t (gCO2eq/kWh) was computed as Sum(P_i,t * EF_i) / Sum(P_i,t) using IPCC AR5 lifecycle factors (coal/lignite 820, fuel oil 733, natural gas 490, biomass 230, solar 48, geothermal 38, hydro 24, wind 11 gCO2eq/kWh). Comparing our 3-year series against Electricity Maps TR life-cycle data across 26,301 matched hours gave an average difference of +0.35% (well under our 5% target), an MAE of 2.24 gCO2eq/kWh, a MAPE of 0.53%, and a Pearson correlation of 0.9987 (Table 1 and Figure 1).",
    )

    v_all = val["overall"]
    val_rows = []
    for y in ["2023", "2024", "2025"]:
        vy = val["by_year"][y]
        val_rows.append([
            y,
            f"{vy['hours']:,}",
            f"{vy['mean_ours']:.2f}",
            f"{vy['mean_electricity_maps']:.2f}",
            f"{vy['average_difference_pct']:+.2f}%",
            f"{vy['mae']:.2f}",
            f"{vy['mape_pct']:.2f}%",
            f"{vy['pearson_r']:.4f}",
        ])
    val_rows.append([
        "Overall (2023–2025)",
        f"{v_all['hours']:,}",
        f"{v_all['mean_ours']:.2f}",
        f"{v_all['mean_electricity_maps']:.2f}",
        f"{v_all['average_difference_pct']:+.2f}%",
        f"{v_all['mae']:.2f}",
        f"{v_all['mape_pct']:.2f}%",
        f"{v_all['pearson_r']:.4f}",
    ])
    add_table(
        doc,
        ["Period", "Hours", "EPİAŞ+IPCC", "Elec. Maps", "Avg Diff", "MAE", "MAPE", "Pearson r"],
        val_rows,
    )
    add_figure(
        doc,
        "validation_electricity_maps.png",
        "Figure 1: Comparison of our calculated hourly carbon intensity (EPİAŞ + IPCC AR5) against Electricity Maps TR life-cycle data (2023–2025).",
    )

    # 4. Exploratory Data Analysis (EDA)
    add_section_heading(doc, "4. Exploratory Data Analysis (EDA)")
    ci_sum = dq["carbon_intensity_summary"]
    add_body(
        doc,
        f"Exploratory analysis was run in src/analysis/eda.py to understand daily cycles, seasonal changes, fuel-mix drivers, and autocorrelation. Over 2023–2025, Turkiye's average grid carbon intensity was {ci_sum['mean']:.2f} gCO2eq/kWh (std = {ci_sum['std']:.2f}, min = {ci_sum['min']:.1f}, max = {ci_sum['max']:.1f}), which closely matches the Ministry of Energy and Natural Resources (ETKB EVÇED) official national factor of 434 gCO2eq/kWh. Key insights from the plots include:",
    )
    add_bullet(
        doc,
        "Daily Shifting Headroom: ",
        f"Within a single day, carbon intensity swings by an average of {eda['mean_daily_swing_gco2']:.1f} gCO2eq/kWh ({eda['mean_daily_swing_pct_of_daily_max']:.1f}% of the daily high). This confirms that moving flexible workloads across hours can meaningfully cut emissions.",
    )
    add_bullet(
        doc,
        "Seasonal Changes: ",
        f"Spring has the lowest average intensity ({eda['seasonal_mean']['Spring']:.1f} gCO2eq/kWh) thanks to strong snowmelt hydropower, while Autumn is highest ({eda['seasonal_mean']['Autumn']:.1f} gCO2eq/kWh) when hydro output drops and coal and gas cover more demand. Summer averages {eda['seasonal_mean']['Summer']:.1f} and Winter {eda['seasonal_mean']['Winter']:.1f} gCO2eq/kWh.",
    )
    add_bullet(
        doc,
        "Hourly Fuel Dispatch Pattern: ",
        f"In the EPİAŞ metered data, average carbon intensity peaks around {eda['dirtiest_hour_avg']}:00 (when baseload coal forms a large share of low overnight load) and dips around {eda['cleanest_hour_avg']}:00 (when dammed hydro ramps up). Unlicensed rooftop solar ('Lisanssız GES') is only partially recorded in EPİAŞ's metered solar column, so including Open-Meteo solar radiation helps the models learn midday net demand drops.",
    )
    add_bullet(
        doc,
        "Correlations and Autocorrelation: ",
        f"Carbon intensity correlates strongly with renewable share ({eda['correlation_with_ci']['share_renewable']:.3f}), coal share (+{eda['correlation_with_ci']['share_coal']:.3f}), dammed hydro ({eda['correlation_with_ci']['share_hydro_dam']:.3f}), natural gas (+{eda['correlation_with_ci']['share_gas']:.3f}), and 100m regional wind speed ({eda['correlation_with_ci']['wind100_mean']:.3f}). Strong autocorrelation appears at 1h ({eda['autocorrelation']['lag_1h']:.3f}), 24h ({eda['autocorrelation']['lag_24h']:.3f}), 48h ({eda['autocorrelation']['lag_48h']:.3f}), 72h ({eda['autocorrelation']['lag_72h']:.3f}), and 168h ({eda['autocorrelation']['lag_168h']:.3f}).",
    )

    add_figure(doc, "eda_01_timeseries.png", "Figure 2: Daily mean, daily min–max range, and 30-day rolling mean of Turkiye's grid carbon intensity (2023–2025).")
    add_figure(doc, "eda_02_daily_profiles.png", "Figure 3: Average hourly carbon intensity by season (left) and hour-of-day by month heatmap (right).")
    add_figure(doc, "eda_03_fuel_mix.png", "Figure 4: Monthly generation mix by fuel type (left) and average hourly fuel mix against carbon intensity (right).")
    add_figure(doc, "eda_04_day_types.png", "Figure 5: Average hourly carbon intensity across weekdays, weekends, public holidays, and Bayrams.", width_in=4.8)
    add_figure(doc, "eda_05_weather_relationships.png", "Figure 6: Relationship between regional wind speed, Konya solar radiation, and carbon intensity, plus feature correlations.")
    add_figure(doc, "eda_06_autocorrelation.png", "Figure 7: Autocorrelation of hourly carbon intensity up to 14 days (336 hours), peaking at 24h, 48h, 72h, and 168h.")

    # 5. Feature Engineering
    add_section_heading(doc, "5. Feature Engineering")
    add_body(
        doc,
        "For tabular machine learning models, we used a direct multi-horizon setup (src/features/build_features.py). For each horizon h in {24, 48, 72} hours, every row at origin time t uses only past and current grid values (<= t) together with known-future calendar and weather covariates at target time t + h to predict CI(t + h). In total, 119 features were created across five groups (Table 2).",
    )
    add_table(
        doc,
        ["Feature Group", "Count", "Variables Created", "Why It Helps"],
        [
            [
                "Past Grid Lags",
                "41",
                "Current CI(t) plus lags at 1, 2, 24, 48, and 168 hours for carbon intensity, fuel shares (renewable, coal, gas, wind, solar, dammed hydro), and total generation",
                "Captures short-term grid persistence and recent plant dispatch levels",
            ],
            [
                "Rolling Statistics",
                "24",
                "Trailing 24h and 168h mean, std, min, and max (ending at t) for carbon intensity, renewable share, and total generation",
                "Summarizes multi-day hydro availability and sustained windy or calm spells without future leakage",
            ],
            [
                "Calendar & Holidays",
                "18",
                "Sine/cosine of hour, day of week, and day of year (both at t and t+h), plus weekend, Turkish public holiday, and Bayram flags",
                "Preserves smooth cyclical time and captures holiday demand drops",
            ],
            [
                "Regional Weather",
                "34",
                "Target-time temperature, cloud cover, radiation, and 10m/100m wind speed across 5 cities, plus wind100_mean, wind100_cubed_mean (v³), solar_radiation_mean, and temp_ankara",
                "Wind power scales roughly with the cube of wind speed (v³); regional solar and wind weather drive 48h–72h changes",
            ],
            [
                "Seasonal Anchors",
                "2",
                "Most recent observed CI <= t for the same hour of day and same hour of week as t + h",
                "Gives tree models direct daily and weekly reference points and acts as our Seasonal Naive baseline",
            ],
        ],
    )

    # 6. Data Transformation
    add_section_heading(doc, "6. Data Transformation")
    add_body(
        doc,
        "All data transformations were built to keep time order intact and prevent information from leaking from the validation or test sets into training:",
    )
    add_bullet(
        doc,
        "Cyclical and Binary Encoding: ",
        "Hour of day, day of week, and day of year were encoded with sine and cosine functions so midnight (23:00 to 00:00) and year-end transitions remain continuous. Weekend, public holiday, and Bayram indicators were encoded as binary 0/1 flags.",
    )
    add_bullet(
        doc,
        "Time-Ordered Split with Embargo Gap: ",
        "Instead of random shuffling, the dataset was split chronologically into 70% training (Jan 2023–Feb 2025), 15% validation (Feb–Jul 2025), and 15% test (Jul–Dec 2025). An h-hour embargo gap (24h, 48h, or 72h) was left at both boundaries so no training target t + h overlaps the validation window, and no validation target overlaps the test window.",
    )
    add_bullet(
        doc,
        "Feature Scaling (StandardScaler): ",
        "Tree models (LightGBM and XGBoost) do not require scaling. For scale-sensitive models—Ridge Regression in Phase 3 and CNN-LSTM / Temporal Fusion Transformer in Phase 4—StandardScaler was fitted strictly on the training set only (inside a scikit-learn Pipeline for Ridge, and on training rows only for sequence tensors) and then applied to validation and test data.",
    )
    add_code_block(
        doc,
        "Code Snippet 1: Chronological Split with Embargo and Train-Only StandardScaler",
        """def time_ordered_split(data: pd.DataFrame, cfg: dict, embargo_hours: int = 0):
    # Split chronologically (70/15/15) with an h-hour gap so targets never overlap
    ratios = cfg["features"]["split_ratios"]
    n = len(data)
    train_end = int(n * ratios["train"])
    val_end = int(n * (ratios["train"] + ratios["val"]))
    return {
        "train": data.iloc[:train_end],
        "val":   data.iloc[min(train_end + embargo_hours, val_end):val_end],
        "test":  data.iloc[min(val_end + embargo_hours, n):],
    }

# StandardScaler is fitted only on X_train inside the pipeline
ridge = Pipeline([
    ("scaler", StandardScaler()),
    ("ridge", RidgeCV(alphas=np.logspace(-1, 5, 25))),
])
ridge.fit(X_train, y_train)""",
    )

    # =========================================================================
    # PART 2: MODEL EXPLORATION
    # =========================================================================
    add_part_heading(doc, "Model Exploration")

    # 1. Model Selection
    add_section_heading(doc, "1. Model Selection")
    add_body(
        doc,
        "To build a fair comparison from simple rules up to deep sequence networks, we tested six model families covering statistical baselines, linear regression, gradient boosted trees, and multi-horizon deep learning models (Table 3).",
    )
    add_table(
        doc,
        ["Model", "Type", "Strengths", "Weaknesses"],
        [
            [
                "Seasonal Naive (24h & 168h)",
                "Baseline rule",
                "Zero training cost; sets a clear starting floor to verify ML value",
                "Cannot use incoming weather forecasts or upcoming holidays",
            ],
            [
                "Ridge Regression",
                "Linear model with StandardScaler",
                "Fast, stable linear baseline; confirms weather and lag features carry strong signal",
                "Cannot model nonlinear wind-power curves or fuel-switching thresholds",
            ],
            [
                "LightGBM (+ P10/P50/P90)",
                "Gradient Boosted Trees",
                "High tabular accuracy, fast CPU training, native quantile outputs, and exact TreeSHAP explanations",
                "Needs separate models per forecast horizon (e.g., 24h, 48h, 72h)",
            ],
            [
                "XGBoost (hist)",
                "Gradient Boosted Trees",
                "Strong L1/L2 regularization that stays stable at longer horizons (72h)",
                "Slightly slower than LightGBM; also trains one model per horizon",
            ],
            [
                "CNN-LSTM (PyTorch)",
                "Deep sequence network (1h–72h)",
                "Based on CarbonCast (Maji et al., 2022); outputs full 1h–72h P10/P50/P90 curves in one pass for scheduling",
                "Needs GPU training and careful regularization to avoid overfitting overlapping windows",
            ],
            [
                "Temporal Fusion Transformer (TFT)",
                "Attention sequence network (1h–72h)",
                "Separates past inputs from known-future weather/calendar via Variable Selection Networks and gives calibrated intervals",
                "More parameters and slower per epoch than CNN-LSTM on medium-sized datasets",
            ],
        ],
    )

    # 2. Model Training
    add_section_heading(doc, "2. Model Training")
    add_body(
        doc,
        "All experiments used random seed 42 and were logged in MLflow (sqlite:///mlflow.db under experiment 'turkiye-carbon-intensity-forecasting'). Training was split cleanly into two stages:",
    )
    add_bullet(
        doc,
        "Tabular ML Baselines (src/models/train_ml_baselines.py): ",
        "For each horizon (24h, 48h, 72h), LightGBM and XGBoost were tuned with Optuna (12 TPE trials minimizing validation RMSE) and early stopping (40–50 rounds) on CPU using n_jobs=4. Using the tuned LightGBM settings, three quantile models (P10, P50, P90) were also trained and sorted row-wise so intervals never cross.",
    )
    add_bullet(
        doc,
        "Deep Learning Models (src/models/train_dl_models.py): ",
        f"CNN-LSTM ({dl['models']['cnn_lstm']['training']['n_params']:,} parameters) and TFT ({dl['models']['tft']['training']['n_params']:,} parameters) were trained on an NVIDIA RTX 4050 Laptop GPU using a 168-hour lookback window to predict all 72 future hours at once with Multi-Quantile (Pinball) loss, AdamW (weight decay 0.01, lr 8e-4), dropout 0.25, training window stride of 3 hours, and early stopping (patience 6). To calibrate the P10–P90 bands, we applied Split Conformal Quantile Regression (CQR) fitted strictly on the validation set. Total GPU training took {dl['models']['cnn_lstm']['training']['train_seconds']}s for CNN-LSTM and {dl['models']['tft']['training']['train_seconds']}s for TFT (about 0.42 gCO2eq total).",
    )

    hp_rows = []
    for h_key in ["24h", "48h", "72h"]:
        lp = ml["horizons"][h_key]["models"]["lightgbm"]["best_params"]
        xp = ml["horizons"][h_key]["models"]["xgboost"]["best_params"]
        hp_rows.append([
            f"LightGBM ({h_key})",
            f"{lp['learning_rate']:.4f}",
            f"depth={lp['max_depth']}, leaves={lp['num_leaves']}",
            f"min_child={lp['min_child_samples']}",
            f"sub={lp['subsample']:.2f}, col={lp['colsample_bytree']:.2f}",
            str(lp["best_iteration"]),
        ])
        hp_rows.append([
            f"XGBoost ({h_key})",
            f"{xp['learning_rate']:.4f}",
            f"depth={xp['max_depth']}",
            f"min_wt={xp['min_child_weight']:.1f}",
            f"sub={xp['subsample']:.2f}, col={xp['colsample_bytree']:.2f}",
            str(xp["best_iteration"]),
        ])
    add_table(
        doc,
        ["Model (Horizon)", "Learning Rate", "Tree Size", "Leaf Reg.", "Subsampling", "Best Iter"],
        hp_rows,
    )

    # 3. Model Evaluation
    add_section_heading(doc, "3. Model Evaluation")
    add_body(
        doc,
        "Because carbon intensity forecasting is a continuous regression task rather than classification, models are evaluated with Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), Mean Absolute Percentage Error (MAPE), R², and 80% Prediction Interval (P10–P90) coverage rather than confusion matrices or ROC curves. Table 5 shows test results on the unseen July–December 2025 test set using ERA5 weather, and Table 6 shows the realistic stress test using Open-Meteo's Historical Forecast weather archive.",
    )

    eval_rows = []
    for h_key in ["24h", "48h", "72h"]:
        naive_key = "seasonal_naive_24h" if h_key == "24h" else "seasonal_naive_168h"
        naive_rmse = ml["horizons"][h_key]["models"][naive_key]["test"]["rmse"]
        entries = [
            (f"Seasonal Naive ({'24h' if h_key == '24h' else '168h'})", ml["horizons"][h_key]["models"][naive_key]["test"]),
            ("Ridge (StandardScaler)", ml["horizons"][h_key]["models"]["ridge"]["test"]),
            ("LightGBM (Optuna)", ml["horizons"][h_key]["models"]["lightgbm"]["test"]),
            ("XGBoost (Optuna)", ml["horizons"][h_key]["models"]["xgboost"]["test"]),
            ("CNN-LSTM (PyTorch, 1–72h)", dl["models"]["cnn_lstm"]["test"]["horizons"][h_key]["point"]),
            ("TFT (PyTorch, 1–72h)", dl["models"]["tft"]["test"]["horizons"][h_key]["point"]),
        ]
        for label, m in entries:
            gain = (naive_rmse - m["rmse"]) / naive_rmse * 100.0
            gain_str = "—" if label.startswith("Seasonal") else f"+{gain:.1f}%"
            eval_rows.append([
                label,
                h_key,
                f"{m['mae']:.2f}",
                f"{m['rmse']:.2f}",
                f"{m['mape_pct']:.2f}%",
                f"{m['r2']:.4f}",
                gain_str,
            ])
    add_table(
        doc,
        ["Model", "Horizon", "MAE", "RMSE", "MAPE", "R²", "RMSE vs Naive"],
        eval_rows,
    )

    add_body(
        doc,
        "Table 6: Operational weather stress test on the unseen test set using Open-Meteo Historical Forecast weather (actual past weather forecasts instead of ERA5 reanalysis):",
    )
    hf_rows = []
    for m_key, m_lbl in [("lightgbm", "LightGBM"), ("xgboost", "XGBoost"), ("cnn_lstm", "CNN-LSTM (1–72h)"), ("tft", "TFT (1–72h)")]:
        h24 = p4["historical_forecast_stress_test"][m_key]["24h"]
        h48 = p4["historical_forecast_stress_test"][m_key]["48h"]
        h72 = p4["historical_forecast_stress_test"][m_key]["72h"]
        hf_rows.append([
            m_lbl,
            f"{h24['rmse']:.2f} / {h24['mape_pct']:.2f}%",
            f"{h48['rmse']:.2f} / {h48['mape_pct']:.2f}%",
            f"{h72['rmse']:.2f} / {h72['mape_pct']:.2f}%",
        ])
    add_table(
        doc,
        ["Model", "24h RMSE / MAPE", "48h RMSE / MAPE", "72h RMSE / MAPE"],
        hf_rows,
    )

    add_bullet(
        doc,
        "Milestone M2 and M3 Met: ",
        "LightGBM and XGBoost reduced RMSE by 43.6% to 51.5% compared to Seasonal Naive (target >= 20%). Even under realistic Historical Forecast weather, all four ML and DL models stayed between 3.80% and 4.56% MAPE across 24h to 72h (target < 10%).",
    )
    add_bullet(
        doc,
        "Model Trade-offs: ",
        "LightGBM achieved the lowest error at 24h and 48h, while XGBoost slightly led at 72h. For full 1h–72h continuous curves needed by the workload scheduler, CNN-LSTM achieved 21.83 mean RMSE (3.64% MAPE) and TFT with CQR calibration reached 81.0% empirical PI80 coverage across all 72 hours (very close to the 80% target).",
    )
    add_bullet(
        doc,
        "Feature Importance (SHAP): ",
        f"At 24h, current carbon intensity (mean |SHAP| {shap_top['h24_top10'][0]['mean_abs_shap']:.2f}) and the previous day's same hour ({shap_top['h24_top10'][1]['mean_abs_shap']:.2f}) matter most. By 72h, future 100m wind speed ({shap_top['h72_top10'][0]['mean_abs_shap']:.2f}), 7-day rolling renewable share ({shap_top['h72_top10'][1]['mean_abs_shap']:.2f}), seasonal cycle, and dammed hydro lags become the top drivers.",
    )

    add_figure(doc, "dl_01_all_models_comparison.png", "Figure 8: Test-set MAE, RMSE, and MAPE comparison across all ML and DL models at 24h, 48h, and 72h.")
    add_figure(doc, "ml_02_forecast_vs_actual.png", "Figure 9: 14-day test-set sample showing actual carbon intensity, LightGBM and XGBoost forecasts, and P10–P90 bands.")
    add_figure(doc, "ml_03_residuals_analysis.png", "Figure 10: Residual distribution and MAE by hour of day and by month on the unseen test set.")
    add_figure(doc, "ml_04_shap_summary_h24.png", "Figure 11: SHAP feature impact summary for LightGBM at the 24h horizon.", width_in=4.8)
    add_figure(doc, "ml_05_shap_summary_h72.png", "Figure 12: SHAP feature impact summary for LightGBM at the 72h horizon.", width_in=4.8)
    add_figure(doc, "dl_02_horizon_curve_1_to_72h.png", "Figure 13: Continuous 1h–72h RMSE curve and CQR-calibrated P10–P90 interval coverage for CNN-LSTM and TFT.")
    add_figure(doc, "dl_03_tft_interpretability_and_stress.png", "Figure 14: TFT Variable Selection weights (past and known-future inputs) and ERA5 vs Historical Forecast weather stress test.")

    # 4. Code Implementation
    add_section_heading(doc, "4. Code Implementation")
    add_body(
        doc,
        "The full codebase is organized under src/ and covered by automated pytest unit tests in tests/. Below are key excerpts from the preprocessing, feature engineering, and modeling scripts.",
    )

    add_code_block(
        doc,
        "Code Snippet 2: Cleaning and Carbon Intensity Calculation (src/data/preprocess.py)",
        """def clean_generation(df: pd.DataFrame, source_cols: list[str], max_gap: int, report: dict) -> pd.DataFrame:
    df = df.copy()
    # Clip small night-time negative solar values to 0.0 MWh
    neg_mask = df[source_cols] < 0
    report["negative_values_clipped"] = {c: int(n) for c, n in neg_mask.sum().items() if n > 0}
    df[source_cols] = df[source_cols].clip(lower=0)

    # Interpolate short gaps (<= 3h) and flag longer outages
    df[source_cols] = df[source_cols].interpolate(method="time", limit=max_gap, limit_area="inside")
    df["flag_long_gap"] = df[source_cols].isna().any(axis=1).astype(int)
    return df

def add_carbon_intensity(df: pd.DataFrame, source_cols: list[str], ef: dict[str, float]) -> pd.DataFrame:
    # Weighted average gCO2eq/kWh using IPCC AR5 lifecycle factors (domestic only)
    gen = df[source_cols]
    factors = pd.Series({c: ef[c] for c in source_cols})
    df["domestic_generation_mwh"] = gen.sum(axis=1)
    df["carbon_intensity"] = (gen * factors).sum(axis=1) / df["domestic_generation_mwh"]
    return df""",
    )

    add_code_block(
        doc,
        "Code Snippet 3: Direct Multi-Horizon Feature Creation (src/features/build_features.py)",
        """def add_derived_weather(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    wind_regions = [r for r, v in cfg["weather_regions"].items() if v["role"] == "wind"]
    solar_regions = [r for r, v in cfg["weather_regions"].items() if v["role"] == "solar"]
    df["wind100_mean"] = df[[f"{r}_wind_speed_100m" for r in wind_regions]].mean(axis=1)
    # Wind turbine output scales approximately with wind speed cubed
    df["wind100_cubed_mean"] = (df[[f"{r}_wind_speed_100m" for r in wind_regions]] ** 3).mean(axis=1)
    df["solar_radiation_mean"] = df[[f"{r}_shortwave_radiation" for r in solar_regions]].mean(axis=1)
    df["temp_ankara"] = df["ankara_temperature_2m"]
    return df

def make_supervised(df: pd.DataFrame, origin_feats: pd.DataFrame, horizon: int, cfg: dict) -> pd.DataFrame:
    out = origin_feats.copy()
    future_index = df.index + pd.Timedelta(hours=horizon)
    future_cal = calendar_features(future_index, prefix="target_")
    future_cal.index = df.index
    out = out.join(future_cal)

    # Shift weather covariates by -horizon so row t uses weather at target time t + h
    w_cols = weather_columns(df, cfg) + ["wind100_mean", "wind100_cubed_mean", "solar_radiation_mean", "temp_ankara"]
    out = out.join(df[w_cols].shift(-horizon).add_prefix("target_"))
    out["ci_same_hour_last_day"] = df[TARGET].shift(seasonal_lag(horizon, 24))
    out["ci_same_hour_last_week"] = df[TARGET].shift(seasonal_lag(horizon, 168))
    out["target"] = df[TARGET].shift(-horizon)
    return out.dropna()""",
    )

    add_code_block(
        doc,
        "Code Snippet 4: Optuna-Tuned LightGBM Training (src/models/train_ml_baselines.py)",
        """def tune_lightgbm(X_train, y_train, X_val, y_val, n_trials: int, seed: int, n_jobs: int = 4):
    def objective(trial: optuna.Trial) -> float:
        params = {
            "objective": "regression", "metric": "rmse", "n_estimators": 1200,
            "learning_rate": trial.suggest_float("learning_rate", 0.015, 0.12, log=True),
            "num_leaves": trial.suggest_int("num_leaves", 15, 95),
            "max_depth": trial.suggest_int("max_depth", 4, 10),
            "min_child_samples": trial.suggest_int("min_child_samples", 20, 150),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0), "subsample_freq": 1,
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 10.0, log=True),
            "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
            "random_state": seed, "n_jobs": n_jobs, "verbose": -1,
        }
        model = lgb.LGBMRegressor(**params)
        model.fit(X_train, y_train, eval_set=[(X_val, y_val)],
                  callbacks=[lgb.early_stopping(40, verbose=False)])
        return float(np.sqrt(np.mean((y_val.values - model.predict(X_val)) ** 2)))

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best_model = lgb.LGBMRegressor(objective="regression", metric="rmse", n_estimators=1500,
                                   subsample_freq=1, random_state=seed, n_jobs=n_jobs, verbose=-1,
                                   **study.best_params)
    best_model.fit(X_train, y_train, eval_set=[(X_val, y_val)],
                   callbacks=[lgb.early_stopping(50, verbose=False)])
    return best_model, study.best_params""",
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    print(f"Saved plain academic report -> {OUT_PATH.relative_to(ROOT)} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")
    return OUT_PATH


if __name__ == "__main__":
    build_document()
