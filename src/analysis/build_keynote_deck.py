"""Build a bespoke, visual-first 10-slide Swiss Editorial Keynote Presentation (docs/presentation/sunum.html).

Design Philosophy (Zero AI Slop · Zero Matplotlib Screenshots · 100% Real 2025 EPİAŞ/Open-Meteo Data):
- Every chart is hand-crafted native Turkish vector SVG computed directly from reports/*.json,
  with animated SVG path-draw choreography on slide entry.
- Architectural paper (#F5F4EF) contrasted with deliberate stark charcoal cinema slides (#0D1014).
- Zero rounded card soup, zero purple/cyan neon gradients, zero decorative icon grids.
- Built-in presenter tools:
    ← / → / Space : Navigate slides
    F             : Fullscreen presentation mode
    G             : Visual Slide Overview Grid (instant jump during Jury Q&A)
    N             : Toggle natural 25-second Turkish Speaker Cues
    P             : Clean 16:9 PDF print export

Usage:
    python -m src.analysis.build_keynote_deck
"""

from __future__ import annotations

import json
from pathlib import Path

from src.utils.config import ROOT

REPORTS = ROOT / "reports"
OUT_HTML = ROOT / "docs" / "presentation" / "sunum.html"


def _load(name: str) -> dict:
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


# =============================================================================
# BESPOKE NATIVE TURKISH VECTOR SVG GENERATORS (100% REAL 2025 DATA)
# =============================================================================


def svg_diurnal_opportunity(pareto: dict) -> str:
    """Slide 02: 2025 Hourly EPİAŞ Carbon Intensity vs. PTF Price Dual-Axis Bespoke SVG."""
    pts = pareto["merit_order_analysis"]["hourly_profile_2025"]
    W, H = 640, 310
    pl, pr, pt, pb = 50, 56, 36, 40
    pw, ph = W - pl - pr, H - pt - pb

    ci_vals = [p["mean_ci"] for p in pts]
    ptf_vals = [p["mean_ptf_try"] for p in pts]
    ci_min, ci_max = 350.0, 505.0
    ptf_min, ptf_max = 1350.0, 3550.0

    xm = lambda h: pl + (h / 23.0) * pw
    ym_ci = lambda v: pt + ph - ((v - ci_min) / (ci_max - ci_min)) * ph
    ym_ptf = lambda v: pt + ph - ((v - ptf_min) / (ptf_max - ptf_min)) * ph

    ci_path = " ".join(f"{'M' if i == 0 else 'L'}{xm(p['hour']):.1f},{ym_ci(p['mean_ci']):.1f}" for i, p in enumerate(pts))
    ptf_path = " ".join(f"{'M' if i == 0 else 'L'}{xm(p['hour']):.1f},{ym_ptf(p['mean_ptf_try']):.1f}" for i, p in enumerate(pts))

    # Area under CI curve for soft depth
    ci_area = f"{ci_path} L{xm(23):.1f},{pt + ph:.1f} L{xm(0):.1f},{pt + ph:.1f} Z"

    # Find midday solar trough (min CI) & evening PTF peak
    min_ci_pt = min(pts, key=lambda p: p["mean_ci"])
    max_ptf_pt = max(pts, key=lambda p: p["mean_ptf_try"])
    max_ptf_str = f"{max_ptf_pt['mean_ptf_try']:,.0f}".replace(",", ".")

    grid_lines = ""
    for v in [360, 400, 440, 480]:
        y = ym_ci(v)
        grid_lines += f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="#d9d8d0" stroke-dasharray="2 4" stroke-width="1"/>'
        grid_lines += f'<text x="{pl - 9}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#0369a1" class="mono">{v} g</text>'
    for v in [1600, 2200, 2800, 3400]:
        y = ym_ptf(v)
        v_tr = f"{v:,}".replace(",", ".")
        grid_lines += f'<text x="{W - pr + 9}" y="{y + 4:.1f}" text-anchor="start" font-size="11" fill="#b45309" class="mono">{v_tr}₺</text>'

    x_ticks = ""
    for h in [0, 4, 8, 12, 16, 20, 23]:
        x = xm(h)
        x_ticks += f'<text x="{x:.1f}" y="{H - 14}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">{h:02d}:00</text>'

    return f"""
    <svg viewBox="0 0 {W} {H}" class="svg-chart" role="img" aria-label="2025 Türkiye Saatlik Karbon Yoğunluğu ve EPİAŞ PTF Eğrisi">
      <defs>
        <linearGradient id="ciGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#0369a1" stop-opacity="0.14"/>
          <stop offset="100%" stop-color="#0369a1" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      <!-- Legend top row -->
      <g class="mono" font-size="11">
        <line x1="{pl}" y1="14" x2="{pl + 20}" y2="14" stroke="#0369a1" stroke-width="2.8"/>
        <text x="{pl + 26}" y="18" fill="#14171a" font-weight="600">Şebeke Karbonu (gCO₂/kWh)</text>
        <line x1="{pl + 230}" y1="14" x2="{pl + 250}" y2="14" stroke="#b45309" stroke-width="2.6" stroke-dasharray="6 3"/>
        <text x="{pl + 256}" y="18" fill="#14171a" font-weight="600">EPİAŞ PTF Fiyatı (TL/MWh)</text>
      </g>
      <!-- Sweet spot midday band -->
      <rect x="{xm(11):.1f}" y="{pt}" width="{xm(15) - xm(11):.1f}" height="{ph}" fill="#047857" opacity="0.08"/>
      <text x="{(xm(11) + xm(15)) / 2:.1f}" y="{pt + 16}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#047857" class="mono">GÜNEŞ PENCERE</text>
      <!-- Evening peak band -->
      <rect x="{xm(17):.1f}" y="{pt}" width="{xm(21) - xm(17):.1f}" height="{ph}" fill="#b91c1c" opacity="0.07"/>
      <text x="{(xm(17) + xm(21)) / 2:.1f}" y="{pt + ph - 9}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#b91c1c" class="mono">AKŞAM PTF PİKİ</text>
      {grid_lines}
      <line x1="{pl}" y1="{pt + ph}" x2="{W - pr}" y2="{pt + ph}" stroke="#14171a" stroke-width="1"/>
      <path d="{ci_area}" fill="url(#ciGrad)"/>
      <path d="{ci_path}" fill="none" stroke="#0369a1" stroke-width="3" class="draw-line"/>
      <path d="{ptf_path}" fill="none" stroke="#b45309" stroke-width="2.6" stroke-dasharray="7 4" class="fade-line"/>
      <!-- Highlight key extrema -->
      <circle cx="{xm(min_ci_pt['hour']):.1f}" cy="{ym_ci(min_ci_pt['mean_ci']):.1f}" r="5.5" fill="#047857" stroke="#f5f4ef" stroke-width="2"/>
      <text x="{xm(min_ci_pt['hour']):.1f}" y="{ym_ci(min_ci_pt['mean_ci']) + 20:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#047857" class="mono">{min_ci_pt['hour']:02d}:00 · {min_ci_pt['mean_ci']:.0f} g</text>
      <circle cx="{xm(max_ptf_pt['hour']):.1f}" cy="{ym_ptf(max_ptf_pt['mean_ptf_try']):.1f}" r="5.5" fill="#b91c1c" stroke="#f5f4ef" stroke-width="2"/>
      <text x="{xm(max_ptf_pt['hour']):.1f}" y="{ym_ptf(max_ptf_pt['mean_ptf_try']) - 11:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#b91c1c" class="mono">{max_ptf_pt['hour']:02d}:00 · {max_ptf_str}₺</text>
      {x_ticks}
    </svg>
    """


def svg_architecture_flow() -> str:
    """Slide 04: Clean 4-Layer Architectural Pipeline SVG (zero generic clip-art!)."""
    return """
    <svg viewBox="0 0 1120 215" class="svg-chart" role="img" aria-label="4 Katmanlı Karbon ve Maliyet Optimizasyon Mimarisi">
      <defs>
        <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#14171a"/>
        </marker>
      </defs>
      <!-- Connecting hairline spine -->
      <line x1="252" y1="100" x2="294" y2="100" stroke="#14171a" stroke-width="1.6" marker-end="url(#arr)"/>
      <line x1="538" y1="100" x2="580" y2="100" stroke="#14171a" stroke-width="1.6" marker-end="url(#arr)"/>
      <line x1="824" y1="100" x2="866" y2="100" stroke="#14171a" stroke-width="1.6" marker-end="url(#arr)"/>

      <!-- Stage 01 -->
      <g transform="translate(0, 12)">
        <line x1="0" y1="0" x2="246" y2="0" stroke="#14171a" stroke-width="2.5"/>
        <text x="0" y="26" font-size="11" font-weight="700" fill="#5a6169" class="mono">01 · VERİ &amp; DOĞRULAMA</text>
        <text x="0" y="56" font-size="19" font-weight="700" fill="#14171a" class="display">EPİAŞ + Open-Meteo</text>
        <text x="0" y="84" font-size="12.5" fill="#5a6169">26.304 saat (2023–2025)</text>
        <text x="0" y="104" font-size="12.5" fill="#5a6169">15 kaynak + PTF + 5 şehir</text>
        <text x="0" y="124" font-size="12.5" fill="#5a6169">119 sızıntısız öznitelik</text>
        <line x1="0" y1="146" x2="246" y2="146" stroke="#d5d5ce" stroke-width="1"/>
        <text x="0" y="168" font-size="12" font-weight="700" fill="#047857" class="mono">+0,35% fark · r = 0,9987</text>
      </g>

      <!-- Stage 02 -->
      <g transform="translate(298, 12)">
        <line x1="0" y1="0" x2="236" y2="0" stroke="#0369a1" stroke-width="2.5"/>
        <text x="0" y="26" font-size="11" font-weight="700" fill="#0369a1" class="mono">02 · 72S TAHMİN MOTORU</text>
        <text x="0" y="56" font-size="19" font-weight="700" fill="#14171a" class="display">Hibrit Tree + DL</text>
        <text x="0" y="84" font-size="12.5" fill="#5a6169">LightGBM &amp; XGBoost</text>
        <text x="0" y="104" font-size="12.5" fill="#5a6169">PyTorch CNN-LSTM &amp; TFT</text>
        <text x="0" y="124" font-size="12.5" fill="#5a6169">Online Conformal (ACI)</text>
        <line x1="0" y1="146" x2="236" y2="146" stroke="#d5d5ce" stroke-width="1"/>
        <text x="0" y="168" font-size="12" font-weight="700" fill="#0369a1" class="mono">4 mevsim %4,00 MAPE</text>
      </g>

      <!-- Stage 03 -->
      <g transform="translate(584, 12)">
        <line x1="0" y1="0" x2="236" y2="0" stroke="#047857" stroke-width="2.5"/>
        <text x="0" y="26" font-size="11" font-weight="700" fill="#047857" class="mono">03 · ÇOK AMAÇLI KARAR</text>
        <text x="0" y="56" font-size="19" font-weight="700" fill="#14171a" class="display">Optimizasyon Çekirdeği</text>
        <text x="0" y="84" font-size="12.5" fill="#5a6169">Karbon + PTF Pareto (α=0,70)</text>
        <text x="0" y="104" font-size="12.5" fill="#5a6169">Isıl PUE(T) &amp; Su Nexus</text>
        <text x="0" y="124" font-size="12.5" fill="#5a6169">GPU Güç Tavanı &amp; TTK</text>
        <line x1="0" y1="146" x2="236" y2="146" stroke="#d5d5ce" stroke-width="1"/>
        <text x="0" y="168" font-size="12" font-weight="700" fill="#047857" class="mono">%97,02 Sıfır-Pişmanlık</text>
      </g>

      <!-- Stage 04 -->
      <g transform="translate(870, 12)">
        <line x1="0" y1="0" x2="250" y2="0" stroke="#14171a" stroke-width="2.5"/>
        <text x="0" y="26" font-size="11" font-weight="700" fill="#5a6169" class="mono">04 · CANLI ÜRETİM ÇIKTISI</text>
        <text x="0" y="56" font-size="19" font-weight="700" fill="#14171a" class="display">API · 3D İkiz · Küme</text>
        <text x="0" y="84" font-size="12.5" fill="#5a6169">GSF Carbon Aware REST API</text>
        <text x="0" y="104" font-size="12.5" fill="#5a6169">Slurm sbatch &amp; K8s CronJob</text>
        <text x="0" y="124" font-size="12.5" fill="#5a6169">ISO/IEC 21031 &amp; 7552 Sertifika</text>
        <line x1="0" y1="146" x2="250" y2="146" stroke="#d5d5ce" stroke-width="1"/>
        <text x="0" y="168" font-size="12" font-weight="700" fill="#14171a" class="mono">20/20 Test · GitHub CI</text>
      </g>
    </svg>
    """


def svg_pareto_frontier(pareto: dict) -> str:
    """Slide 06: Bespoke 100%-Turkish Carbon-Cost Pareto Frontier SVG."""
    rows = pareto["pareto_simulation"]["by_deadline"]["48h"]["pause_resume"]
    W, H = 640, 355
    pl, pr, pt, pb = 62, 34, 24, 46
    pw, ph = W - pl - pr, H - pt - pb

    xm = lambda v: pl + ((v - (-3.5)) / 15.0) * pw
    ym = lambda v: pt + ph - ((v - (-14.0)) / 50.0) * ph

    path_d = " ".join(
        f"{'M' if i == 0 else 'L'}{xm(r['co2_savings_pct']):.1f},{ym(r['cost_savings_pct']):.1f}"
        for i, r in enumerate(rows)
    )

    ticks = ""
    for v in [-10, 0, 10, 20, 30]:
        y = ym(v)
        ticks += f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="#deddd6" stroke-dasharray="2 4"/>'
        lbl = f"+{v}%" if v > 0 else f"{v}%"
        ticks += f'<text x="{pl - 10}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5a6169" class="mono">{lbl}</text>'
    for v in [-2, 0, 4, 8, 10]:
        x = xm(v)
        lbl = f"+{v}%" if v > 0 else f"{v}%"
        ticks += f'<text x="{x:.1f}" y="{H - 22}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">{lbl}</text>'

    dots = ""
    for r in rows:
        a = r["carbon_weight_alpha"]
        cx, cy = xm(r["co2_savings_pct"]), ym(r["cost_savings_pct"])
        if abs(a - 0.7) < 0.01:
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="#047857" opacity="0.16"/>'
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="#047857" stroke="#f5f4ef" stroke-width="2.2"/>'
            dots += f'<text x="{cx - 16:.1f}" y="{cy + 4:.1f}" text-anchor="end" font-size="12.5" font-weight="700" fill="#047857" class="mono">α = 0,70 · DİZ NOKTASI</text>'
            dots += f'<text x="{cx - 16:.1f}" y="{cy + 20:.1f}" text-anchor="end" font-size="11" fill="#14171a" class="mono">−%7,89 CO₂ · −%12,38 Fatura</text>'
        elif a == 1.0:
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="#b91c1c" stroke="#f5f4ef" stroke-width="2"/>'
            dots += f'<text x="{cx - 12:.1f}" y="{cy + 4:.1f}" text-anchor="end" font-size="11.5" font-weight="700" fill="#b91c1c" class="mono">α = 1,0 (Sadece Karbon: +%10,5 fatura)</text>'
        elif a == 0.0:
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="#b91c1c" stroke="#f5f4ef" stroke-width="2"/>'
            dots += f'<text x="{cx:.1f}" y="{cy + 22:.1f}" text-anchor="start" font-size="11" font-weight="700" fill="#b91c1c" class="mono">α = 0,0 (Sadece PTF)</text>'
            dots += f'<text x="{cx:.1f}" y="{cy + 37:.1f}" text-anchor="start" font-size="10.5" fill="#b91c1c" class="mono">+%2,2 CO₂ tuzağı</text>'
        else:
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="#14171a" stroke="#f5f4ef" stroke-width="1.5"/>'

    return f"""
    <svg viewBox="0 0 {W} {H}" class="svg-chart" role="img" aria-label="Karbon ve EPİAŞ PTF Çift Amaçlı Pareto Eğrisi">
      <!-- Win-Win Quadrant -->
      <rect x="{xm(0):.1f}" y="{pt}" width="{W - pr - xm(0):.1f}" height="{ym(0) - pt:.1f}" fill="#047857" opacity="0.08"/>
      <text x="{W - pr - 10}" y="{pt + 18}" text-anchor="end" font-size="11" font-weight="700" fill="#047857" class="mono">KAZAN-KAZAN BÖLGESİ (CO₂ ↓ &amp; TL ↓)</text>
      {ticks}
      <line x1="{pl}" y1="{ym(0):.1f}" x2="{W - pr}" y2="{ym(0):.1f}" stroke="#14171a" stroke-width="1.1" stroke-dasharray="4 3"/>
      <line x1="{xm(0):.1f}" y1="{pt}" x2="{xm(0):.1f}" y2="{pt + ph}" stroke="#14171a" stroke-width="1.1" stroke-dasharray="4 3"/>
      <path d="{path_d}" fill="none" stroke="#14171a" stroke-width="2.8" class="draw-line"/>
      {dots}
      <text x="{pl + pw / 2:.1f}" y="{H - 3}" text-anchor="middle" font-size="11.5" fill="#5a6169" class="mono">Gerçekleşen CO₂ Tasarrufu (%)</text>
      <text x="16" y="{pt + ph / 2:.1f}" text-anchor="middle" font-size="11.5" fill="#5a6169" transform="rotate(-90 16 {pt + ph / 2:.1f})" class="mono">Fatura Tasarrufu (%)</text>
    </svg>
    """


def svg_thermal_paradox(thermal: dict) -> str:
    """Slide 07 Left: Bespoke 100%-Turkish Ankara Summer Midday Paradox SVG."""
    pts = thermal["summer_diurnal_paradox_ankara"]
    W, H = 600, 325
    pl, pr, pt, pb = 50, 22, 34, 40
    pw, ph = W - pl - pr, H - pt - pb
    min_v, max_v = 360.0, 660.0

    xm = lambda h: pl + (h / 23.0) * pw
    ym = lambda v: pt + ph - ((v - min_v) / (max_v - min_v)) * ph

    p_evap = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['hour']):.1f},{ym(r['eff_ci_evap']):.1f}" for i, r in enumerate(pts))
    p_liq = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['hour']):.1f},{ym(r['eff_ci_liq']):.1f}" for i, r in enumerate(pts))
    p_grid = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['hour']):.1f},{ym(r['grid_ci']):.1f}" for i, r in enumerate(pts))

    # Peak midday heat point (hour 13)
    pk = pts[13]

    ticks = ""
    for v in [400, 500, 600]:
        y = ym(v)
        ticks += f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="#deddd6" stroke-dasharray="2 4"/>'
        ticks += f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5a6169" class="mono">{v}</text>'
    for h in [0, 6, 12, 18, 23]:
        ticks += f'<text x="{xm(h):.1f}" y="{H - 14}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">{h:02d}:00</text>'

    return f"""
    <svg viewBox="0 0 {W} {H}" class="svg-chart" role="img" aria-label="Ankara Yaz Öğle Karbon ve Soğutma PUE Paradoksu">
      <!-- Dedicated Top Legend -->
      <g class="mono" font-size="10.5">
        <line x1="{pl}" y1="13" x2="{pl + 18}" y2="13" stroke="#b91c1c" stroke-width="2.8"/>
        <text x="{pl + 23}" y="17" fill="#14171a" font-weight="600">Geleneksel Kule (PUE×CI)</text>
        <line x1="{pl + 195}" y1="13" x2="{pl + 213}" y2="13" stroke="#047857" stroke-width="2.4" stroke-dasharray="5 3"/>
        <text x="{pl + 218}" y="17" fill="#14171a" font-weight="600">NVL72 Kapalı</text>
        <line x1="{pl + 322}" y1="13" x2="{pl + 340}" y2="13" stroke="#0369a1" stroke-width="2.4"/>
        <text x="{pl + 345}" y="17" fill="#14171a" font-weight="600">Şebeke CI</text>
      </g>
      <!-- Midday Heat Band -->
      <rect x="{xm(12):.1f}" y="{pt}" width="{xm(16) - xm(12):.1f}" height="{ph}" fill="#b45309" opacity="0.11"/>
      <text x="{(xm(12) + xm(16)) / 2:.1f}" y="{pt + ph - 10}" text-anchor="middle" font-size="10" font-weight="700" fill="#b45309" class="mono">ÖĞLE ISI CEZASI (31–38°C)</text>
      {ticks}
      <line x1="{pl}" y1="{pt + ph}" x2="{W - pr}" y2="{pt + ph}" stroke="#14171a" stroke-width="1"/>
      <path d="{p_evap}" fill="none" stroke="#b91c1c" stroke-width="3" class="draw-line"/>
      <path d="{p_liq}" fill="none" stroke="#047857" stroke-width="2.5" stroke-dasharray="6 4" class="fade-line"/>
      <path d="{p_grid}" fill="none" stroke="#0369a1" stroke-width="2.5" class="draw-line delay-1"/>
      <!-- Midday peak callout -->
      <circle cx="{xm(13):.1f}" cy="{ym(pk['eff_ci_evap']):.1f}" r="5.5" fill="#b91c1c" stroke="#f5f4ef" stroke-width="2"/>
      <text x="{xm(13):.1f}" y="{ym(pk['eff_ci_evap']) - 11:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#b91c1c" class="mono">13:00 PİK · {pk['eff_ci_evap']:.0f} g (PUE {pk['pue_evap']:.2f})</text>
    </svg>
    """


def svg_conformal_cone(conformal: dict) -> str:
    """Slide 08 Left: Bespoke 100%-Turkish 72h Calibrated Conformal Uncertainty Cone SVG."""
    cone = conformal["sample_72h_conformal_cone"]
    W, H = 620, 325
    pl, pr, pt, pb = 48, 22, 34, 40
    pw, ph = W - pl - pr, H - pt - pb

    all_v = [v for r in cone for v in (r["cqr90_lo"], r["cqr90_hi"], r["actual"])]
    min_v = (int(min(all_v)) // 25) * 25 - 10
    max_v = ((int(max(all_v)) // 25) + 1) * 25 + 10

    xm = lambda h: pl + ((h - 1) / 71.0) * pw
    ym = lambda v: pt + ph - ((v - min_v) / (max_v - min_v)) * ph

    poly90 = " ".join(f"{xm(r['hour']):.1f},{ym(r['cqr90_hi']):.1f}" for r in cone) + " " + " ".join(
        f"{xm(r['hour']):.1f},{ym(r['cqr90_lo']):.1f}" for r in reversed(cone)
    )
    poly80 = " ".join(f"{xm(r['hour']):.1f},{ym(r['cqr80_hi']):.1f}" for r in cone) + " " + " ".join(
        f"{xm(r['hour']):.1f},{ym(r['cqr80_lo']):.1f}" for r in reversed(cone)
    )
    p50_d = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['hour']):.1f},{ym(r['p50']):.1f}" for i, r in enumerate(cone))
    act_d = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['hour']):.1f},{ym(r['actual']):.1f}" for i, r in enumerate(cone))

    ticks = ""
    for v in [450, 500, 550, 600]:
        if min_v <= v <= max_v:
            y = ym(v)
            ticks += f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="#deddd6" stroke-dasharray="2 4"/>'
            ticks += f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5a6169" class="mono">{v}</text>'
    for h in [1, 12, 24, 36, 48, 60, 72]:
        ticks += f'<text x="{xm(h):.1f}" y="{H - 14}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">+{h}s</text>'

    return f"""
    <svg viewBox="0 0 {W} {H}" class="svg-chart" role="img" aria-label="72 Saatlik Kalibreli Conformal Güven Konisi">
      <g class="mono" font-size="10.5">
        <rect x="{pl}" y="7" width="16" height="10" fill="#0369a1" opacity="0.26"/>
        <text x="{pl + 22}" y="16" fill="#14171a" font-weight="600">CQR %90 / %80 Güven Bandı</text>
        <line x1="{pl + 210}" y1="12" x2="{pl + 228}" y2="12" stroke="#0369a1" stroke-width="2.6"/>
        <text x="{pl + 234}" y="16" fill="#14171a" font-weight="600">Ensemble P50</text>
        <line x1="{pl + 340}" y1="12" x2="{pl + 358}" y2="12" stroke="#14171a" stroke-width="2" stroke-dasharray="5 3"/>
        <text x="{pl + 364}" y="16" fill="#14171a" font-weight="600">Gerçek EPİAŞ</text>
      </g>
      {ticks}
      <line x1="{pl}" y1="{pt + ph}" x2="{W - pr}" y2="{pt + ph}" stroke="#14171a" stroke-width="1"/>
      <polygon points="{poly90}" fill="#0369a1" opacity="0.14"/>
      <polygon points="{poly80}" fill="#0369a1" opacity="0.22"/>
      <path d="{p50_d}" fill="none" stroke="#0369a1" stroke-width="2.8" class="draw-line"/>
      <path d="{act_d}" fill="none" stroke="#14171a" stroke-width="2" stroke-dasharray="5 3" class="fade-line"/>
    </svg>
    """


def svg_bess_capex(bess: dict) -> str:
    """Slide 09 Left: Bespoke 100%-Turkish 24/7 CFE vs. LFP Battery CAPEX Bridge SVG."""
    rc = bess["bess_sweep_rigid_load"]
    fc = bess["bess_sweep_flexible_ai_load"]
    hl = bess["software_vs_battery_capex_headline"]

    W, H = 610, 325
    pl, pr, pt, pb = 52, 24, 34, 44
    pw, ph = W - pl - pr, H - pt - pb

    max_x = 32.0
    min_y, max_y = 61.5, 79.5
    xm = lambda v: pl + (v / max_x) * pw
    ym = lambda v: pt + ph - ((v - min_y) / (max_y - min_y)) * ph

    p_rig = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['bess_capex_million_usd']):.1f},{ym(r['hourly_247_cfe_pct']):.1f}" for i, r in enumerate(rc))
    p_flx = " ".join(f"{'M' if i == 0 else 'L'}{xm(r['bess_capex_million_usd']):.1f},{ym(r['hourly_247_cfe_pct']):.1f}" for i, r in enumerate(fc))

    tgt = hl["target_247_cfe_pct"]
    x_flex = (hl["flex_required_bess_mwh"] * 0.26)
    x_rig = (hl["rigid_required_bess_mwh"] * 0.26)
    yt = ym(tgt)

    ticks = ""
    for v in [64, 68, 72, 76]:
        y = ym(v)
        ticks += f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="#deddd6" stroke-dasharray="2 4"/>'
        ticks += f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5a6169" class="mono">%{v}</text>'
    for x in [0, 5, 10, 15, 20, 25, 30]:
        ticks += f'<text x="{xm(x):.1f}" y="{H - 20}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">${x}M</text>'

    return f"""
    <svg viewBox="0 0 {W} {H}" class="svg-chart" role="img" aria-label="24/7 Saatlik Yeşil Enerji vs LFP Batarya CAPEX">
      <defs>
        <marker id="redArr" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c"/>
        </marker>
      </defs>
      <g class="mono" font-size="10.5">
        <line x1="{pl}" y1="13" x2="{pl + 18}" y2="13" stroke="#047857" stroke-width="3"/>
        <text x="{pl + 23}" y="17" fill="#14171a" font-weight="600">AI Esnek Yük + LFP Batarya</text>
        <line x1="{pl + 218}" y1="13" x2="{pl + 236}" y2="13" stroke="#64748b" stroke-width="2.6"/>
        <text x="{pl + 241}" y="17" fill="#14171a" font-weight="600">Sabit Veri Merkezi (Sadece Donanım)</text>
      </g>
      {ticks}
      <line x1="{pl}" y1="{pt + ph}" x2="{W - pr}" y2="{pt + ph}" stroke="#14171a" stroke-width="1"/>
      <line x1="{pl}" y1="{yt:.1f}" x2="{W - pr}" y2="{yt:.1f}" stroke="#0369a1" stroke-dasharray="3 3" stroke-width="1.2"/>
      <path d="{p_rig}" fill="none" stroke="#64748b" stroke-width="2.6" class="draw-line"/>
      <path d="{p_flx}" fill="none" stroke="#047857" stroke-width="3.2" class="draw-line delay-1"/>
      <!-- Dramatic Red CAPEX Savings Bridge Arrow -->
      <line x1="{xm(x_flex) + 6:.1f}" y1="{yt:.1f}" x2="{xm(x_rig) - 6:.1f}" y2="{yt:.1f}" stroke="#b91c1c" stroke-width="2.4" marker-start="url(#redArr)" marker-end="url(#redArr)"/>
      <circle cx="{xm(x_flex):.1f}" cy="{yt:.1f}" r="5.5" fill="#047857" stroke="#f5f4ef" stroke-width="2"/>
      <circle cx="{xm(x_rig):.1f}" cy="{yt:.1f}" r="5.5" fill="#64748b" stroke="#f5f4ef" stroke-width="2"/>
      <text x="{xm(x_flex) + 6:.1f}" y="{yt + 20:.1f}" text-anchor="start" font-size="11.5" font-weight="700" fill="#b91c1c" class="mono">−$17,03M CAPEX (−%60,4)</text>
      <text x="{xm(x_flex) + 6:.1f}" y="{yt + 35:.1f}" text-anchor="start" font-size="10.5" fill="#5a6169" class="mono">108,5 → 43,0 MWh BESS</text>
      <text x="{pl + pw / 2:.1f}" y="{H - 3}" text-anchor="middle" font-size="11" fill="#5a6169" class="mono">LFP Batarya Yatırım Maliyeti (10 MW Ankara Tesisi · $260/kWh)</text>
    </svg>
    """


def build_keynote_html() -> Path:
    pareto = _load("multi_objective_pareto.json")
    thermal = _load("thermal_water_nexus.json")
    conformal = _load("conformal_risk_scheduling.json")
    bess = _load("bess_cfe_247.json")

    svg_s2 = svg_diurnal_opportunity(pareto)
    svg_s4 = svg_architecture_flow()
    svg_s6 = svg_pareto_frontier(pareto)
    svg_s7 = svg_thermal_paradox(thermal)
    svg_s8 = svg_conformal_cone(conformal)
    svg_s9 = svg_bess_capex(bess)

    speaker_notes = [
        "1) Açılış (20sn): Türkiye'de 10 MW'lık tek bir yapay zeka veri merkezi küçük bir ilçe kadar elektrik tüketiyor. Bu projede gerçek 3 yıllık EPİAŞ ve hava verileriyle, AI eğitim işlerini Türkiye'nin güneşine, rüzgârına, piyasa fiyatına ve soğutma suyuna göre otomatik zamanlayan uçtan uca bir sistem geliştirdim.",
        "2) Fırsat (25sn): Grafikte gerçek 2025 EPİAŞ saatlik verisini görüyorsunuz: Aynı gün içinde karbon yoğunluğu 200 gramın üzerinde oynuyor; en temiz %20'lik saatlerde elektrik hem %32 daha temiz hem %33 daha ucuz. 2025'te 121 saatte fiyat neredeyse 0 TL'ye indi.",
        "3) Üç Tuzak (25sn): Ancak sadece tek bir metriğe bakarsanız üç gizli tuzağa düşersiniz: Sadece karbon faturayı %10,5 büyütüyor; yazın sadece şebekeye bakmak Ankara sıcağında suyu %19 artırıyor; sadece fiyat ise kömüre kaçırıyor. Biz hepsini birlikte çözüyoruz.",
        "4) Mimari (25sn): 4 katmanlı, sızıntısız sistemimiz: 26.304 saatlik EPİAŞ verimiz Electricity Maps Türkiye ile +%0,35 tutarlılıkta doğrulandı. 4 mevsim walk-forward testinde %4,00 MAPE elde ettik; kararlar doğrudan Slurm, Kubernetes ve ISO 21031 sertifikasına dönüşüyor.",
        "5) Canlı 3D İkiz (35sn): Bu bizim canlı 3D Ankara AI Veri Merkezi ikizimiz. Sol tarafta 34.5 kV TEİAŞ trafosu, ortada sıvı soğutmalı NVIDIA GB200 NVL72 kabinleri, sağda Net-0 su tüketen kuru soğutucu var. PTF pikinde eğitim duraklayıp checkpoint alıyor, temiz pencerede tam kapasite devreye giriyor.",
        "6) Bulgu 1 — Pareto (25sn): Gerçek 2025 EPİAŞ PTF fiyatlarıyla çıkardığımız Pareto eğrisinde α=0,70 diz noktası hem karbonu %7,9 hem elektrik faturasını %12,4 aynı anda düşürüyor — %100 deadline uyumuyla tek 10 MW tesiste yılda 11,8 Mn TL tasarruf.",
        "7) Bulgu 2 — Yaz & Su Paradoksu (30sn): En çarpıcı keşiflerimizden biri: Yazın öğlen güneş var diye işi Ankara'nın 36°C sıcağına kaydıran klasik zamanlayıcı su tüketimini %19 artırıyor. PUE(T)×CI formülümüzle hem daha çok CO₂ (%9,7) hem %15,5 su kurtarıyoruz; kapalı devre NVL72 ise 15 olimpik havuz suyu sıfırlıyor.",
        "8) Bulgu 3 — Conformal Sıfır-Pişmanlık (25sn): 'Ya tahmin yanılırsa?' sorusuna yanıtımız: Mevsim geçişinde Online ACI kapsamayı %88,9'da tutuyor. CQR-Gated koruma ile 1.308 görülmemiş işte kararların %97,02'sinde sıfır pişmanlık sağlanıyor ve en oynak günlerde kuyruk kaybı %78 düşüyor.",
        "9) Bulgu 4 — %100 Tesis & Batarya CAPEX (30sn): Sadece eğitimle kalmadık: Zeus GPU güç tavanıyla dokunulmayan %40 canlı inference'tan da %11 CO₂ ve 12,8 Mn TL kazandık; TEİAŞ TTK +7,26 Mn TL ek gelir getirdi. Aynı %74,4 saatlik 24/7 yeşil enerji için gereken LFP batarya %60 küçülüp $17M CAPEX kurtarıyor.",
        "10) Ulusal Kapanış (25sn): Türkiye'nin resmi 2030 HIT-30 1 GW veri merkezi hedefi ve 7552 Sayılı İklim Kanunu/TR-ETS ölçeğinde bu yaklaşım yılda 396 bin ton CO₂, 3,19 milyar TL ekonomik değer, 312 MW anlık şebeke rezervi ve 3,76 milyar litre su demek. Teşekkürler, canlı demoyu gösterebilirim.",
    ]

    html = f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Türkiye AI Veri Merkezleri — Karbon &amp; Maliyet Optimizasyonu (Keynote)</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --paper: #f5f4ef;
      --charcoal: #0d1014;
      --ink: #14171a;
      --ink-inv: #f2f4f7;
      --muted: #5a6169;
      --muted-inv: #96a0ae;
      --rule: #d6d5ce;
      --rule-inv: #252b34;
      --green: #047857;
      --green-inv: #34d399;
      --red: #b91c1c;
      --red-inv: #f87171;
      --blue: #0369a1;
      --blue-inv: #38bdf8;
      --amber: #b45309;
      --amber-inv: #fbbf24;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    html, body {{
      width: 100%;
      height: 100%;
      background: #07090c;
      color: var(--ink);
      font-family: "Inter", -apple-system, BlinkMacSystemFont, sans-serif;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }}

    .stage {{
      position: relative;
      width: 100vw;
      height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
    }}

    .deck {{
      position: relative;
      width: min(100vw, calc(100vh * 16 / 9));
      height: min(100vh, calc(100vw * 9 / 16));
      overflow: hidden;
      background: var(--paper);
      box-shadow: 0 32px 100px rgba(0, 0, 0, 0.65);
    }}

    .slide {{
      position: absolute;
      inset: 0;
      padding: 4.8% 6.0% 6.4% 6.0%;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      opacity: 0;
      pointer-events: none;
      transform: translateY(10px);
      transition: opacity 0.34s cubic-bezier(0.22, 1, 0.36, 1), transform 0.38s cubic-bezier(0.22, 1, 0.36, 1);
      background: var(--paper);
      color: var(--ink);
    }}

    .slide.active {{
      opacity: 1;
      pointer-events: auto;
      transform: translateY(0);
    }}

    .slide.dark {{
      background: var(--charcoal);
      color: var(--ink-inv);
      background-image:
        linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px);
      background-size: 48px 48px;
    }}

    /* Kinetic SVG Path Draw Animation */
    .slide .draw-line {{
      stroke-dasharray: 2200;
      stroke-dashoffset: 2200;
    }}
    .slide.active .draw-line {{
      animation: drawPath 0.95s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    }}
    .slide.active .draw-line.delay-1 {{
      animation-delay: 0.18s;
    }}
    .slide .fade-line {{ opacity: 0; }}
    .slide.active .fade-line {{
      animation: fadeLine 0.7s ease 0.22s forwards;
    }}
    @keyframes fadeLine {{
      to {{ opacity: 1; }}
    }}
    @keyframes drawPath {{
      to {{ stroke-dashoffset: 0; }}
    }}

    .mono {{
      font-family: "JetBrains Mono", ui-monospace, monospace;
      font-variant-numeric: tabular-nums;
    }}
    .display {{ font-family: "Space Grotesk", "Inter", sans-serif; }}

    .eyebrow {{
      font-family: "JetBrains Mono", monospace;
      font-size: clamp(10px, 0.92vw, 13px);
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--muted);
    }}
    .dark .eyebrow {{ color: var(--muted-inv); }}

    .headline {{
      font-family: "Space Grotesk", sans-serif;
      font-size: clamp(23px, 2.75vw, 42px);
      font-weight: 600;
      line-height: 1.1;
      letter-spacing: -0.028em;
      margin-top: 0.45rem;
      max-width: 94%;
    }}

    .cover-title {{
      font-family: "Space Grotesk", sans-serif;
      font-size: clamp(32px, 3.8vw, 58px);
      font-weight: 600;
      line-height: 1.04;
      letter-spacing: -0.032em;
    }}

    .sub {{
      font-size: clamp(13px, 1.12vw, 16.5px);
      line-height: 1.5;
      color: var(--muted);
      max-width: 82%;
    }}
    .dark .sub {{ color: var(--muted-inv); }}

    .accent-green {{ color: var(--green); }}
    .dark .accent-green {{ color: var(--green-inv); }}
    .accent-red {{ color: var(--red); }}
    .dark .accent-red {{ color: var(--red-inv); }}
    .accent-blue {{ color: var(--blue); }}
    .dark .accent-blue {{ color: var(--blue-inv); }}
    .accent-amber {{ color: var(--amber); }}
    .dark .accent-amber {{ color: var(--amber-inv); }}

    .rule-top {{ border-top: 1px solid var(--rule); padding-top: 1rem; }}
    .dark .rule-top {{ border-top-color: var(--rule-inv); }}
    .rule-bottom {{ border-bottom: 1px solid var(--rule); padding-bottom: 0.9rem; }}
    .dark .rule-bottom {{ border-bottom-color: var(--rule-inv); }}

    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3.4%; align-items: center; }}
    .grid-60-40 {{ display: grid; grid-template-columns: 1.48fr 1fr; gap: 3.6%; align-items: center; }}
    .grid-40-60 {{ display: grid; grid-template-columns: 0.95fr 1.55fr; gap: 3.6%; align-items: center; }}
    .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); }}
    .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); }}

    .divide-x > * + * {{
      border-left: 1px solid var(--rule);
      padding-left: 1.6rem;
    }}
    .dark .divide-x > * + * {{ border-left-color: var(--rule-inv); }}
    .divide-x > *:not(:last-child) {{ padding-right: 1.4rem; }}

    .big-num {{
      font-family: "JetBrains Mono", monospace;
      font-weight: 700;
      font-size: clamp(38px, 4.7vw, 72px);
      line-height: 0.98;
      letter-spacing: -0.045em;
    }}

    .med-num {{
      font-family: "JetBrains Mono", monospace;
      font-weight: 700;
      font-size: clamp(21px, 2.25vw, 35px);
      line-height: 1.08;
      letter-spacing: -0.03em;
    }}

    .stat-label {{
      font-size: clamp(12.5px, 1.05vw, 15.5px);
      font-weight: 600;
      margin-top: 0.55rem;
    }}

    .stat-note {{
      font-size: clamp(11px, 0.92vw, 13.5px);
      line-height: 1.45;
      color: var(--muted);
      margin-top: 0.28rem;
    }}
    .dark .stat-note {{ color: var(--muted-inv); }}

    .svg-chart {{
      width: 100%;
      height: auto;
      display: block;
      overflow: visible;
    }}

    .media-frame {{
      width: 100%;
      border: 1px solid var(--rule);
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #d8ddd6;
    }}
    .dark .media-frame {{ border-color: var(--rule-inv); }}
    .media-frame img, .media-frame video {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }}

    .bar-track {{
      width: 100%;
      height: 6px;
      background: var(--rule);
      margin-top: 0.45rem;
      overflow: hidden;
    }}
    .bar-fill {{ height: 100%; }}

    .accent-rail {{
      border-left: 2.5px solid var(--green);
      padding-left: 1.25rem;
    }}
    .accent-rail.blue {{ border-left-color: var(--blue); }}
    .accent-rail.amber {{ border-left-color: var(--amber); }}
    .accent-rail.ink {{ border-left-color: var(--ink); }}

    .slide-foot {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: "JetBrains Mono", monospace;
      font-size: clamp(10px, 0.8vw, 12px);
      color: var(--muted);
      padding-top: 0.65rem;
      border-top: 1px solid var(--rule);
    }}
    .dark .slide-foot {{
      color: var(--muted-inv);
      border-top-color: var(--rule-inv);
    }}

    /* Subtle Bottom Progress & Presenter Controls */
    .progress-track {{
      position: absolute;
      left: 0; right: 0; bottom: 0;
      height: 3px;
      background: rgba(128, 128, 128, 0.16);
      z-index: 30;
    }}
    .progress-fill {{
      height: 100%;
      background: var(--green);
      transition: width 0.28s ease;
    }}

    .nav-controls {{
      position: absolute;
      right: 1.4%;
      bottom: 1.1%;
      z-index: 35;
      display: flex;
      align-items: center;
      gap: 5px;
      opacity: 0.35;
      transition: opacity 0.2s;
    }}
    .nav-controls:hover {{ opacity: 1; }}
    .nav-btn {{
      border: 1px solid rgba(150, 160, 174, 0.35);
      background: rgba(13, 16, 20, 0.82);
      color: #f2f4f7;
      font-family: "JetBrains Mono", monospace;
      font-size: 10.5px;
      padding: 3px 8px;
      cursor: pointer;
    }}
    .nav-btn:hover, .nav-btn.on {{ background: #047857; border-color: #047857; }}

    /* Speaker Notes Drawer (Toggle via N) */
    .notes-bar {{
      position: absolute;
      left: 6%;
      right: 22%;
      bottom: 1.2%;
      z-index: 36;
      background: rgba(13, 16, 20, 0.94);
      color: #e5e7eb;
      border: 1px solid #2b3340;
      padding: 10px 14px;
      font-size: 12px;
      line-height: 1.48;
      display: none;
    }}
    .notes-bar.open {{ display: block; }}

    /* Instant Slide Overview Grid (Toggle via G) */
    .grid-overlay {{
      position: absolute;
      inset: 0;
      z-index: 50;
      background: rgba(11, 13, 16, 0.95);
      backdrop-filter: blur(8px);
      padding: 4.5% 6%;
      display: none;
      flex-direction: column;
      justify-content: center;
      gap: 1.2rem;
    }}
    .grid-overlay.open {{ display: flex; }}
    .grid-cards {{
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 14px;
    }}
    .g-card {{
      border: 1px solid #2c3440;
      background: #151921;
      color: #eef2f6;
      padding: 16px 14px;
      text-align: left;
      cursor: pointer;
      transition: border-color 0.15s, background 0.15s;
    }}
    .g-card:hover, .g-card.curr {{
      border-color: #34d399;
      background: #1b222d;
    }}

    @media print {{
      html, body {{ overflow: visible; background: white; }}
      .stage {{ display: block; width: auto; height: auto; }}
      .deck {{ width: 100%; height: auto; box-shadow: none; overflow: visible; }}
      .slide {{
        position: relative;
        opacity: 1 !important;
        pointer-events: auto;
        transform: none !important;
        width: 100vw;
        height: 56.25vw;
        page-break-after: always;
        break-after: page;
      }}
      .slide .draw-line {{ stroke-dasharray: none !important; stroke-dashoffset: 0 !important; }}
      .nav-controls, .progress-track, .notes-bar, .grid-overlay {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <div class="stage">
    <main class="deck" id="deck">

      <!-- ===============================================================
           SLIDE 01 — COVER (STARK CHARCOAL ARCHITECTURAL MONUMENT)
           =============================================================== -->
      <section class="slide dark active" data-title="Kapak">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span class="eyebrow">SAMSUNG INNOVATION CAMPUS · AI CAPSTONE 2026</span>
          <span class="eyebrow">TÜRKİYE (TR) · UN SDG 6 · 7 · 9 · 13</span>
        </div>

        <div class="grid-40-60" style="flex:1; padding: 1.8% 0;">
          <div>
            <p class="eyebrow accent-green" style="margin-bottom:0.85rem;">01 / 10 — TEZ</p>
            <h1 class="cover-title">
              Türkiye AI Veri Merkezleri İçin <span class="accent-green">Karbon &amp; Maliyet</span> Optimizasyonu
            </h1>
            <p class="sub" style="margin-top:1.25rem; max-width:96%;">
              Yapay zekayı sadece daha hızlı değil — Türkiye&apos;nin güneşine, rüzgârına, piyasa fiyatına ve suyuna göre daha akıllı çalıştırmak.
            </p>
            <div class="rule-top" style="margin-top:1.8rem; display:flex; gap:2.2rem;">
              <div>
                <div class="mono" style="font-size:clamp(14px,1.2vw,17px); font-weight:600;">Irmak Yılmaz</div>
                <div class="stat-note">Bireysel Capstone Projesi</div>
              </div>
              <div>
                <div class="mono" style="font-size:clamp(14px,1.2vw,17px); font-weight:600;">26.304 Saat</div>
                <div class="stat-note">Gerçek 2023–2025 EPİAŞ + Open-Meteo</div>
              </div>
            </div>
          </div>

          <div class="media-frame" style="height: 100%; max-height: 60vh;">
            <img src="../media/hero_3d_studio.png" alt="3D Ankara AI Veri Merkezi Dijital İkizi" />
          </div>
        </div>

        <div class="slide-foot">
          <span>ANKARA AI DC // TR GRID</span>
          <span>01 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 02 — THE OPPORTUNITY (BESPOKE 2025 DIURNAL WAVE SVG)
           =============================================================== -->
      <section class="slide" data-title="Şebeke Fırsatı">
        <div class="rule-bottom">
          <p class="eyebrow">02 — NEDEN TÜRKİYE ŞEBEKESİ?</p>
          <h2 class="headline">
            Aynı gün içinde elektrik <span class="accent-green">%32 daha temiz</span> ve <span class="accent-amber">%33 daha ucuz</span> olabiliyor
          </h2>
        </div>

        <div class="grid-60-40" style="flex:1; padding: 1.5% 0;">
          <div>
            {svg_s2}
            <p class="stat-note" style="margin-top:0.35rem;">
              Kaynak: 2025 gerçek EPİAŞ saatlik üretim ve Gün Öncesi Piyasası (PTF) ortalaması (8.760 saat).
            </p>
          </div>

          <div style="display:flex; flex-direction:column; gap:1.35rem;">
            <div class="accent-rail">
              <div class="eyebrow">EN TEMİZ %20 vs. EN KİRLİ %20 SAAT</div>
              <div class="med-num accent-green" style="margin-top:0.35rem;">352 g vs. 521 g</div>
              <div class="stat-note">Yenilenebilir payı %53,9&apos;a çıktığında PTF 2.889₺&apos;den 1.929₺&apos;ye düşer.</div>
            </div>

            <div class="accent-rail amber">
              <div class="eyebrow">2025 SIFIR-FİYAT FIRSATI</div>
              <div class="med-num accent-amber" style="margin-top:0.35rem;">121 Saat ≈ 0₺</div>
              <div class="stat-note">Güneş ve rüzgâr fazlasıyla EPİAŞ PTF neredeyse sıfıra indiği pencereler.</div>
            </div>

            <div class="accent-rail ink">
              <div class="eyebrow">ESNEK YÜK GERÇEĞİ</div>
              <div class="stat-label" style="margin-top:0.2rem;">AI eğitimi 12–48 saat kayabilir</div>
              <div class="stat-note">Buna rağmen bugün kümelerin neredeyse tamamı işleri T=0 anında körlemesine başlatıyor.</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>2025 GERÇEK EPİAŞ MERIT-ORDER ANALİZİ · R = −0,455 (YENİLENEBİLİR vs. PTF)</span>
          <span>02 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 03 — THE 3 HIDDEN TRAPS (MONUMENTAL SWISS TYPOGRAPHY)
           =============================================================== -->
      <section class="slide" data-title="Üç Gizli Tuzak">
        <div class="rule-bottom">
          <p class="eyebrow">03 — PROBLEMİN DERİN FİZİĞİ</p>
          <h2 class="headline">
            Tek bir metriğe bakan zamanlama, <span class="accent-red">başka bir krizi</span> büyütür
          </h2>
          <p class="sub" style="margin-top:0.45rem;">
            2025 Türkiye verisiyle 3 klasik tek-amaçlı politikayı test ettik ve literatürde sıkça gözden kaçan 3 çarpıcı ödünleşimi ölçtük:
          </p>
        </div>

        <div class="grid-3 divide-x" style="flex:1; align-items:center; padding: 1.8% 0;">
          <div>
            <div class="eyebrow">TUZAK A · SADECE KARBON (<span style="text-transform:none">α</span> = 1,0)</div>
            <div class="big-num accent-red" style="margin-top:0.6rem;">+10,5%</div>
            <div class="stat-label">Elektrik Faturası Artışı</div>
            <div class="bar-track"><div class="bar-fill" style="width:65%; background:var(--red);"></div></div>
            <p class="stat-note" style="margin-top:0.65rem;">
              Temiz akşam saatlerine kayan AI işleri yüksek EPİAŞ PTF fiyat pikine yakalanır; CFO projeyi veto eder.
            </p>
          </div>

          <div>
            <div class="eyebrow">TUZAK B · SADECE ŞEBEKE (YAZ)</div>
            <div class="big-num accent-amber" style="margin-top:0.6rem;">+19,0%</div>
            <div class="stat-label">Buharlaşmalı Su Artışı</div>
            <div class="bar-track"><div class="bar-fill" style="width:92%; background:var(--amber);"></div></div>
            <p class="stat-note" style="margin-top:0.65rem;">
              Yazın öğlen güneşi kovalamak işi Ankara&apos;nın 34–38°C sıcağına yığar; soğutma PUE ve su tüketimi patlar.
            </p>
          </div>

          <div>
            <div class="eyebrow">TUZAK C · SADECE MALİYET (<span style="text-transform:none">α</span> = 0,0)</div>
            <div class="big-num accent-red" style="margin-top:0.6rem;">+2,2%</div>
            <div class="stat-label">Karbon Emisyonu Artışı</div>
            <div class="bar-track"><div class="bar-fill" style="width:34%; background:var(--red);"></div></div>
            <p class="stat-note" style="margin-top:0.65rem;">
              En ucuz gece saatleri kömür baz yükünün yoğunlaştığı saatlerdir; fatura düşerken karbon artar.
            </p>
          </div>
        </div>

        <div class="slide-foot">
          <span>ÇÖZÜM: KARBON + PTF + ISIL PUE + CONFORMAL RİSK + GPU GÜÇ TAVANI TEK MOTORDA</span>
          <span>03 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 04 — 4-LAYER ARCHITECTURE & VERIFIED RIGOR (BESPOKE SVG)
           =============================================================== -->
      <section class="slide" data-title="Sistem Mimarisi">
        <div class="rule-bottom">
          <p class="eyebrow">04 — SİSTEM MİMARİSİ &amp; BİLİMSEL DOĞRULAMA</p>
          <h2 class="headline">
            Veriden çalışan kümeye: 4 mevsimde <span class="accent-green">%4,00 MAPE</span>, sıfır sızıntı
          </h2>
        </div>

        <div style="flex:1; display:flex; flex-direction:column; justify-content:space-evenly; padding:1.2% 0;">
          {svg_s4}

          <div class="grid-4 divide-x rule-top">
            <div>
              <div class="eyebrow">4 MEVSİM WALK-FORWARD</div>
              <div class="med-num accent-green" style="margin-top:0.25rem;">+%25–48</div>
              <div class="stat-note">Kış %4,0 · Bahar %4,4 · Yaz %3,7 · Güz %3,9 (Naive üzeri RMSE)</div>
            </div>
            <div>
              <div class="eyebrow">HİBRİT ENSEMBLE (72S)</div>
              <div class="med-num accent-blue" style="margin-top:0.25rem;">#1 Model</div>
              <div class="stat-note">Gerçekçi hava tahmininde her tekil modeli 48s ve 72s&apos;de geçer</div>
            </div>
            <div>
              <div class="eyebrow">MARJİNAL EMİSYON (MEF)</div>
              <div class="med-num" style="margin-top:0.25rem;">268,9 g</div>
              <div class="stat-note">Hawkes/Callaway (R²=0,682): Hidro %47,3 · Gaz %37,2 · Kömür %9</div>
            </div>
            <div>
              <div class="eyebrow">ZOR GÜN ŞEFFAFLIĞI</div>
              <div class="med-num accent-amber" style="margin-top:0.25rem;">%3,45–10,2</div>
              <div class="stat-note">İş günü %3,45 · Rüzgâr rampası %5,24 · Bayram %10,22 denetimi</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>M1–M5 TAMAMLANDI · OPEN-METEO HISTORICAL FORECAST STRES TESTİ (&lt;%4,6 MAPE)</span>
          <span>04 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 05 — LIVE 3D DIGITAL TWIN STAGE (FULL-BLEED DARK CINEMA)
           =============================================================== -->
      <section class="slide dark" data-title="Canlı 3D Dijital İkiz">
        <div style="display:flex; justify-content:space-between; align-items:flex-end;" class="rule-bottom">
          <div>
            <p class="eyebrow accent-green">05 — CANLI ÜRÜN DEMOSU · THREE.JS 3D VERİ MERKEZİ İKİZİ</p>
            <h2 class="headline" style="font-size:clamp(22px,2.45vw,36px);">
              TEİAŞ trafosundan NVIDIA GB200 NVL72 kabinlerine canlı fiziksel simülasyon
            </h2>
          </div>
          <span class="eyebrow">720P CANLI KAYIT</span>
        </div>

        <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:0.85rem; padding: 1.0% 0;">
          <div class="media-frame" style="height: 49vh;">
            <video src="../media/demo_3d_studio.mp4" autoplay loop muted playsinline controls></video>
          </div>

          <div class="grid-4 divide-x">
            <div>
              <div class="mono accent-green" style="font-size:11.5px; font-weight:700;">01 · TEİAŞ 34.5 kV</div>
              <div class="stat-note">Canlı trafo yükü, PTF fiyat sinyali ve Rebound koruması</div>
            </div>
            <div>
              <div class="mono accent-green" style="font-size:11.5px; font-weight:700;">02 · 8× 42U KABİN</div>
              <div class="stat-note">Pod A (%40 sabit) · Pod B (NVL72) · Pod C (24s esnek)</div>
            </div>
            <div>
              <div class="mono accent-blue" style="font-size:11.5px; font-weight:700;">03 · CDU &amp; 4 FAN</div>
              <div class="stat-note">Ankara sıcaklığına bağlı canlı PUE(T) ve Net-0 su soğutması</div>
            </div>
            <div>
              <div class="mono accent-amber" style="font-size:11.5px; font-weight:700;">04 · SLURM &amp; ISO 21031</div>
              <div class="stat-note">Hazır sbatch, K8s CronJob ve 7552/TR-ETS JSON sertifikası</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>FASTAPI (GSF SDK) · REACT 19 · THREE.JS · 20/20 PYTEST · DOCKER COMPOSE</span>
          <span>05 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 06 — DISCOVERY #1: CARBON + PTF PARETO (BESPOKE SVG)
           =============================================================== -->
      <section class="slide" data-title="Karbon & PTF Pareto">
        <div class="rule-bottom">
          <p class="eyebrow">06 — BULGU #1 · KARBON + EPİAŞ PTF ÇİFT AMAÇLI OPTİMİZASYON</p>
          <h2 class="headline">
            <span style="text-transform:none">α</span> = 0,70 ile karbonu <span class="accent-green">%7,89</span>, faturayı <span class="accent-green">%12,38</span> aynı anda düşürüyoruz
          </h2>
        </div>

        <div class="grid-60-40" style="flex:1; padding: 1.2% 0;">
          <div>
            {svg_s6}
          </div>

          <div style="display:flex; flex-direction:column; gap:1.35rem;">
            <div class="accent-rail">
              <div class="eyebrow">10 MW ANKARA AI TESİSİ · %60 ESNEK EĞİTİM</div>
              <div class="med-num accent-green" style="margin-top:0.35rem;">−1.714 ton CO₂ / yıl</div>
              <div class="stat-note">78.729 olgun ağacın yıllık emilimine eşdeğer · %100 deadline uyumu</div>
            </div>

            <div class="accent-rail amber">
              <div class="eyebrow">EPİAŞ PTF TOPTAN FATURA TASARRUFU</div>
              <div class="med-num accent-amber" style="margin-top:0.35rem;">−11,80 Mn TL / yıl</div>
              <div class="stat-note">Sadece karbon politikasının +%10,5&apos;lik maliyet tuzağını tamamen tersine çevirir</div>
            </div>

            <div class="accent-rail ink">
              <div class="eyebrow">AB SKDM (CBAM) KARBON DEĞERİ</div>
              <div class="med-num" style="margin-top:0.35rem;">€137.130 / yıl</div>
              <div class="stat-note">Pause &amp; Resume dinamik programlama · %2 checkpoint enerji bedeli dahil</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>2025 GERÇEK EPİAŞ PTF + HİSTORICAL FORECAST · 48 SAAT DEADLINE · PAUSE &amp; RESUME</span>
          <span>06 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 07 — DISCOVERY #2: SUMMER THERMAL & WATER PARADOX (BESPOKE SVG)
           =============================================================== -->
      <section class="slide" data-title="Yaz & Su Paradoksu">
        <div class="rule-bottom">
          <p class="eyebrow">07 — BULGU #2 · ISIL-FARKINDA SOĞUTMA &amp; SU NEXUS (CO₂ = IT × PUE(T) × CI)</p>
          <h2 class="headline">
            Yazın öğlen güneşi kovalamak suyu <span class="accent-red">+%19 artırır</span> — ısıl zamanlama ikisini kurtarır
          </h2>
        </div>

        <div class="grid-60-40" style="flex:1; padding: 1.2% 0;">
          <div>
            {svg_s7}
            <p class="stat-note" style="margin-top:0.35rem;">
              Haziran–Ağustos 2025 Ankara ortalaması (gCO₂eq / IT kWh). 12–16s arası şebeke karbonu düşerken soğutma PUE&apos;si 1,47&apos;ye fırlar.
            </p>
          </div>

          <div style="display:flex; flex-direction:column; gap:1.15rem;">
            <div>
              <div class="eyebrow" style="margin-bottom:0.55rem;">3 ŞEHİRDE YAZ DOĞRULAMASI (ISIL vs. SAF ŞEBEKE)</div>
              <div style="display:flex; flex-direction:column; gap:0.65rem; font-size:13px;">
                <div style="border-bottom:1px solid var(--rule); padding-bottom:0.45rem;">
                  <div style="display:flex; justify-content:space-between;"><strong class="display">Ankara (İç Anadolu)</strong><span class="mono accent-green" style="font-weight:700;">−%9,7 CO₂ · −%15,5 su</span></div>
                  <div class="stat-note" style="margin-top:2px;">Saf zamanlayıcı suyu +%19,0 artırırken yaz işlerinin %98,6&apos;sı serin saate alınır.</div>
                </div>
                <div style="border-bottom:1px solid var(--rule); padding-bottom:0.45rem;">
                  <div style="display:flex; justify-content:space-between;"><strong class="display">İzmir (Ege)</strong><span class="mono accent-blue" style="font-weight:700;">−%10,3 CO₂ · −%13,3 su</span></div>
                  <div class="stat-note" style="margin-top:2px;">Net su tasarrufuna (+%2,3) geçer; yaz CO₂ kazancı +%1,9 puan artar.</div>
                </div>
                <div style="border-bottom:1px solid var(--rule); padding-bottom:0.45rem;">
                  <div style="display:flex; justify-content:space-between;"><strong class="display">Konya (GES Koridoru)</strong><span class="mono accent-green" style="font-weight:700;">−%9,8 CO₂ · −%13,1 su</span></div>
                </div>
              </div>
            </div>

            <div class="accent-rail blue">
              <div class="eyebrow">10 MW ANKARA · NVL72 KAPALI DEVRE (SDG 6)</div>
              <div class="med-num accent-blue" style="margin-top:0.25rem;">37,56 Mn L → 0 L</div>
              <div class="stat-note">Yılda 15 olimpik havuz su kurtarılır (Net-0 Su) · Toplam −8.682 tCO₂/yıl.</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>GERÇEK 2025 ANKARA · İZMİR · KONYA OPEN-METEO VERİSİ · ASHRAE A1/A2 vs. W45 FİZİĞİ</span>
          <span>07 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 08 — DISCOVERY #3: CONFORMAL ONLINE ACI & ZERO-REGRET (BESPOKE SVG)
           =============================================================== -->
      <section class="slide" data-title="Conformal Sıfır-Pişmanlık">
        <div class="rule-bottom">
          <p class="eyebrow">08 — BULGU #3 · BELİRSİZLİK ÖLÇÜMÜ &amp; ÜRETİM GÜVENİLİRLİĞİ</p>
          <h2 class="headline">
            Tahmin yanıldığında bile kararların <span class="accent-green">%97,02</span>&apos;si zarara sokmuyor
          </h2>
        </div>

        <div class="grid-60-40" style="flex:1; padding: 1.2% 0;">
          <div>
            {svg_s8}
            <p class="stat-note" style="margin-top:0.35rem;">
              72 saatlik sızıntısız embargolu kronolojik test (2.615 görülmemiş pencere · Historical Forecast). İş Günü ACI %90,6 · 29 Ekim %97,9.
            </p>
          </div>

          <div style="display:flex; flex-direction:column; gap:1.3rem;">
            <div class="accent-rail blue">
              <div class="eyebrow">MEVSİM KAYMASINDA KAPSAMA (ONLINE ACI)</div>
              <div class="med-num" style="margin-top:0.3rem;">
                <span style="color:var(--muted); text-decoration:line-through; font-size:0.78em; margin-right:8px;">%83,4</span>
                <span class="accent-blue">%88,9</span>
              </div>
              <div class="stat-note">Yaz kalibrasyonlu statik CQR sonbaharda kayarken Online ACI (Gibbs &amp; Candès) %90 hedefini yakalar.</div>
            </div>

            <div class="accent-rail">
              <div class="eyebrow">SIFIR-PİŞMANLIK ORANI (1.308 İŞ)</div>
              <div class="med-num" style="margin-top:0.3rem;">
                <span style="color:var(--muted); text-decoration:line-through; font-size:0.78em; margin-right:8px;">%94,9</span>
                <span class="accent-green">%97,02</span>
              </div>
              <div class="stat-note">CQR-Gated koruma pişmanlık olaylarını %41,8 azaltır; CO₂ kazancının %99,1&apos;ini (−%8,70) korur.</div>
            </div>

            <div class="accent-rail ink">
              <div class="eyebrow">EN OYNAK %20 PENCEREDE EN KÖTÜ KAYIP (P99)</div>
              <div class="med-num" style="margin-top:0.3rem;">
                <span style="color:var(--muted); text-decoration:line-through; font-size:0.78em; margin-right:8px;">−%1,36</span>
                <span class="accent-green">−%0,30</span>
              </div>
              <div class="stat-note">Kuyruk riskinde %78 düşüş; ciddi pişmanlık (&gt;%2) yarı yarıya iner (%0,77 → %0,38).</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>SPLIT CQR (ROMANO 2019) + ONLINE ACI (GIBBS &amp; CANDÈS 2021) · 48 SAATLİK GERÇEKÇİ TEST</span>
          <span>08 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 09 — DISCOVERY #4: FULL-STACK POWER CAP, TTK, ISO 21031 & BESS CAPEX
           =============================================================== -->
      <section class="slide" data-title="Güç Tavanı & Batarya CAPEX">
        <div class="rule-bottom">
          <p class="eyebrow">09 — BULGU #4 · %100 TESİS OPTİMİZASYONU, SCOPE 3 &amp; BATARYA EKONOMİSİ</p>
          <h2 class="headline">
            Yazılım, batarya yatırımını <span class="accent-red">%60,4 küçültür</span> ve canlı inference&apos;ı da devreye alır
          </h2>
        </div>

        <div class="grid-60-40" style="flex:1; padding: 1.2% 0;">
          <div>
            {svg_s9}
            <p class="stat-note" style="margin-top:0.35rem;">
              10 MW Ankara AI Tesisi + 45 MWp Konya GES + 15 MW Ege RES PPA (%100 yıllık YEK-G eşleşmesi · gerçek 2025 saatlik 24/7 CFE simülasyonu).
            </p>
          </div>

          <div style="display:flex; flex-direction:column; gap:1.15rem;">
            <div class="accent-rail">
              <div class="eyebrow">POD A CANLI INFERENCE (%40 SABİT YÜK · ZEUS)</div>
              <div class="med-num accent-green" style="margin-top:0.25rem;">−%11,1 CO₂ · −%11,2 PTF</div>
              <div class="stat-note">75–85% TDP güç tavanıyla sadece +%1,8 gecikme · +12,80 Mn TL/yıl (artık tesisin %100&apos;ü optimize!)</div>
            </div>

            <div class="accent-rail amber">
              <div class="eyebrow">TEİAŞ TALEP TARAFI KATILIMI (TTK · &lt;60SN)</div>
              <div class="med-num accent-amber" style="margin-top:0.25rem;">+7,26 Mn TL / yıl</div>
              <div class="stat-note">3,13 MW anlık yük düşüşüyle (EPRI DCFlex modeli) tek 10 MW tesiste toplam 31,86 Mn TL/yıl değer.</div>
            </div>

            <div class="accent-rail ink">
              <div class="eyebrow">ISO/IEC 21031 GÖMÜLÜ KARBON (SCOPE 3 · M)</div>
              <div class="med-num" style="margin-top:0.25rem;">24s vs. 48s Kırılması</div>
              <div class="stat-note">Boş bekleyen özel GPU 24s&apos;de pik yapar (−%5,4 → 72s −%0,7); backfill ile −%11,7 net SCI + canlı JSON sertifika.</div>
            </div>
          </div>
        </div>

        <div class="slide-foot">
          <span>EPRI DCFLEX / ZEUS (NSDI) / ISO 21031:2024 · YAZILIM = $17,03M (673 MN TL) FİZİKSEL BATARYA TASARRUFU</span>
          <span>09 / 10</span>
        </div>
      </section>

      <!-- ===============================================================
           SLIDE 10 — MONUMENTAL CLOSING: 2030 HIT-30 1 GW (DARK BOOKEND)
           =============================================================== -->
      <section class="slide dark" data-title="2030 1 GW Kapanış">
        <div class="rule-bottom">
          <p class="eyebrow accent-green">10 — ULUSAL ÖLÇEK · TÜRKİYE 2030 HİT-30 (1 GW) &amp; 7552 İKLİM KANUNU / TR-ETS</p>
          <h2 class="cover-title" style="margin-top:0.55rem; font-size: clamp(28px, 3.35vw, 50px);">
            Yapay zeka veri merkezlerini şebeke yükünden<br />
            <span class="accent-green">esnek ve temiz güç varlığına</span> dönüştürüyoruz.
          </h2>
        </div>

        <div class="grid-4 divide-x" style="flex:1; align-items:center; padding: 1.8% 0;">
          <div>
            <div class="eyebrow">YILLIK EMİSYON AZALTIMI</div>
            <div class="big-num accent-green" style="margin-top:0.65rem;">396 kt</div>
            <div class="stat-label">CO₂eq / Yıl</div>
            <p class="stat-note">1 GW tam tesis (%60 eğitim + %40 güç tavanı + TTK)</p>
          </div>

          <div>
            <div class="eyebrow">TOPLAM EKONOMİK DEĞER</div>
            <div class="big-num accent-amber" style="margin-top:0.65rem;">3,19 Mr</div>
            <div class="stat-label">TL / Yıl (€108,5M)</div>
            <p class="stat-note">EPİAŞ PTF tasarrufu + TEİAŞ TTK + AB SKDM / TR-ETS</p>
          </div>

          <div>
            <div class="eyebrow">ANLIK ŞEBEKE REZERVİ</div>
            <div class="big-num accent-blue" style="margin-top:0.65rem;">312 MW</div>
            <div class="stat-label">&lt;60sn Esnek Düşüş</div>
            <p class="stat-note">Orta ölçekli bir santral kadar hızlı TEİAŞ pik koruması</p>
          </div>

          <div>
            <div class="eyebrow">KURTARILAN SU (SDG 6)</div>
            <div class="big-num" style="margin-top:0.65rem;">3,76 Mr</div>
            <div class="stat-label">Litre / Yıl</div>
            <p class="stat-note">1.500 olimpik havuz — kapalı devre NVL72 soğutma ile</p>
          </div>
        </div>

        <div class="slide-foot">
          <span>TEŞEKKÜRLER · IRMAK YILMAZ · CANLI DEMO &amp; SORU-CEVAP (G: HARİTA · N: NOTLAR)</span>
          <span>10 / 10</span>
        </div>
      </section>

      <!-- Progress Bar -->
      <div class="progress-track"><div class="progress-fill" id="progress"></div></div>

      <!-- Speaker Cues (N) -->
      <div class="notes-bar" id="notesBar"></div>

      <!-- Instant Slide Map Overlay (G) -->
      <div class="grid-overlay" id="gridOverlay">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span class="eyebrow" style="color:#34d399;">SLAYT HARİTASI — JÜRİ SORU-CEVAP HIZLI GEÇİŞ (ESC VEYA G İLE KAPAT)</span>
          <button class="nav-btn" id="closeGridBtn">Kapat</button>
        </div>
        <div class="grid-cards" id="gridCards"></div>
      </div>

      <!-- Compact Subtle Presenter Toolbar -->
      <div class="nav-controls" aria-label="Sunum kontrolleri">
        <button class="nav-btn" id="prevBtn" title="Önceki (←)">←</button>
        <button class="nav-btn" id="nextBtn" title="Sonraki (→)">→</button>
        <button class="nav-btn" id="gridBtn" title="Slayt Haritası (G)">Harita</button>
        <button class="nav-btn" id="notesBtn" title="Konuşmacı Notları (N)">Not</button>
        <button class="nav-btn" id="fsBtn" title="Tam Ekran (F)">Tam Ekran</button>
        <button class="nav-btn" id="pdfBtn" title="PDF Kaydet (P)">PDF</button>
      </div>
    </main>
  </div>

  <script>
    const SPEAKER_NOTES = {json.dumps(speaker_notes, ensure_ascii=False)};
    const slides = Array.from(document.querySelectorAll(".slide"));
    const progress = document.getElementById("progress");
    const notesBar = document.getElementById("notesBar");
    const notesBtn = document.getElementById("notesBtn");
    const gridOverlay = document.getElementById("gridOverlay");
    const gridCards = document.getElementById("gridCards");
    let idx = 0;

    // Build instant Q&A Slide Grid
    slides.forEach((s, i) => {{
      const card = document.createElement("button");
      card.type = "button";
      card.className = "g-card";
      card.innerHTML = `<div class="mono" style="font-size:11px; color:#34d399;">${{String(i + 1).padStart(2, "0")}} / ${{slides.length}}</div><div class="display" style="font-size:14px; font-weight:600; margin-top:6px;">${{s.dataset.title || ""}}</div>`;
      card.addEventListener("click", () => {{
        gridOverlay.classList.remove("open");
        go(i);
      }});
      gridCards.appendChild(card);
    }});

    function go(n) {{
      idx = Math.max(0, Math.min(slides.length - 1, n));
      slides.forEach((s, i) => s.classList.toggle("active", i === idx));
      Array.from(gridCards.children).forEach((c, i) => c.classList.toggle("curr", i === idx));
      progress.style.width = `${{((idx + 1) / slides.length) * 100}}%`;
      notesBar.textContent = SPEAKER_NOTES[idx] || "";
      if (location.hash !== `#${{idx + 1}}`) {{
        history.replaceState(null, "", `#${{idx + 1}}`);
      }}
      const vid = slides[idx].querySelector("video");
      if (vid) {{ vid.currentTime = 0; vid.play().catch(() => {{}}); }}
    }}

    function syncFromHash() {{
      const hashNum = parseInt(location.hash.replace("#", ""), 10);
      go(!isNaN(hashNum) && hashNum >= 1 && hashNum <= slides.length ? hashNum - 1 : 0);
    }}

    document.getElementById("prevBtn").addEventListener("click", () => go(idx - 1));
    document.getElementById("nextBtn").addEventListener("click", () => go(idx + 1));
    document.getElementById("gridBtn").addEventListener("click", () => gridOverlay.classList.toggle("open"));
    document.getElementById("closeGridBtn").addEventListener("click", () => gridOverlay.classList.remove("open"));
    notesBtn.addEventListener("click", () => {{
      notesBar.classList.toggle("open");
      notesBtn.classList.toggle("on", notesBar.classList.contains("open"));
    }});
    document.getElementById("fsBtn").addEventListener("click", () => {{
      if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
      else document.exitFullscreen?.();
    }});
    document.getElementById("pdfBtn").addEventListener("click", () => window.print());

    window.addEventListener("hashchange", syncFromHash);
    window.addEventListener("keydown", (e) => {{
      if (e.key === "Escape") {{ gridOverlay.classList.remove("open"); return; }}
      if (e.key.toLowerCase() === "g") {{ gridOverlay.classList.toggle("open"); return; }}
      if (e.key.toLowerCase() === "n") {{
        notesBar.classList.toggle("open");
        notesBtn.classList.toggle("on", notesBar.classList.contains("open"));
        return;
      }}
      if (gridOverlay.classList.contains("open")) return;
      if (["ArrowRight", "PageDown", " "].includes(e.key)) {{ e.preventDefault(); go(idx + 1); }}
      else if (["ArrowLeft", "PageUp"].includes(e.key)) {{ e.preventDefault(); go(idx - 1); }}
      else if (e.key.toLowerCase() === "f") {{
        if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
        else document.exitFullscreen?.();
      }} else if (e.key.toLowerCase() === "p") {{
        window.print();
      }} else if (e.key === "Home") go(0);
      else if (e.key === "End") go(slides.length - 1);
    }});

    syncFromHash();
  </script>
</body>
</html>
"""

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Saved bespoke 10-slide Swiss keynote -> {OUT_HTML.relative_to(ROOT)} ({OUT_HTML.stat().st_size / 1024:.1f} KB)")
    return OUT_HTML


if __name__ == "__main__":
    build_keynote_html()
