"""Build native editable 10-slide Swiss Editorial PowerPoint (docs/presentation/Turkiye_AI_Karbon_Sunum.pptx).

Uses 100%-Turkish, paper-matched Retina vector chart renders extracted straight from
docs/presentation/sunum.html so BOTH the interactive HTML keynote and the editable PowerPoint
share the exact same zero-AI-slop, zero-English-matplotlib Swiss editorial quality!

Usage:
    uv run --no-project --with python-pptx --with pillow python src/analysis/generate_presentation_pptx.py
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "docs" / "media"
CHARTS = ROOT / "docs" / "presentation" / "charts"
OUT_PPTX = ROOT / "docs" / "presentation" / "Turkiye_AI_Karbon_Sunum.pptx"

PAPER = RGBColor(0xF5, 0xF4, 0xEF)
CHARCOAL = RGBColor(0x0D, 0x10, 0x14)
INK = RGBColor(0x14, 0x17, 0x1A)
INK_INV = RGBColor(0xF2, 0xF4, 0xF7)
MUTED = RGBColor(0x5A, 0x61, 0x69)
MUTED_INV = RGBColor(0x96, 0xA0, 0xAE)
RULE = RGBColor(0xD6, 0xD5, 0xCE)
RULE_INV = RGBColor(0x25, 0x2B, 0x34)
GREEN = RGBColor(0x04, 0x78, 0x57)
GREEN_INV = RGBColor(0x34, 0xD3, 0x99)
RED = RGBColor(0xB9, 0x1C, 0x1C)
BLUE = RGBColor(0x03, 0x69, 0xA1)
BLUE_INV = RGBColor(0x38, 0xBD, 0xF8)
AMBER = RGBColor(0xB4, 0x53, 0x09)
AMBER_INV = RGBColor(0xFB, 0xBF, 0x24)

FONT_HEAD = "Segoe UI Semibold"
FONT_BODY = "Segoe UI"
FONT_MONO = "Consolas"


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_line(slide, x: float, y: float, w: float, h: float, color: RGBColor) -> None:
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 13,
    color: RGBColor = INK,
    font: str = FONT_BODY,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
) -> None:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color


def add_footer(slide, left_text: str, num: int, total: int = 10, dark: bool = False) -> None:
    add_line(slide, 0.78, 6.84, 11.77, 0.015, RULE_INV if dark else RULE)
    add_text(slide, 0.78, 6.94, 9.6, 0.28, left_text, size=8.8, color=MUTED_INV if dark else MUTED, font=FONT_MONO)
    add_text(slide, 10.8, 6.94, 1.75, 0.28, f"{num:02d} / {total:02d}", size=8.8, color=MUTED_INV if dark else MUTED, font=FONT_MONO, align=PP_ALIGN.RIGHT)


def add_header(slide, eyebrow: str, headline: str, dark: bool = False) -> None:
    add_text(slide, 0.78, 0.45, 11.77, 0.26, eyebrow, size=9.2, color=GREEN_INV if dark else MUTED, font=FONT_MONO)
    add_text(slide, 0.78, 0.74, 11.77, 0.78, headline, size=23.5, color=INK_INV if dark else INK, font=FONT_HEAD, bold=True)
    add_line(slide, 0.78, 1.56, 11.77, 0.015, RULE_INV if dark else RULE)


def add_rail_block(slide, x: float, y: float, w: float, rail_col: RGBColor, tag: str, stat: str, stat_col: RGBColor, note: str, h: float = 1.28) -> None:
    add_line(slide, x, y, 0.032, h, rail_col)
    add_text(slide, x + 0.18, y, w - 0.18, 0.24, tag, size=8.5, color=MUTED, font=FONT_MONO)
    add_text(slide, x + 0.18, y + 0.26, w - 0.18, 0.44, stat, size=20, color=stat_col, font=FONT_MONO, bold=True)
    add_text(slide, x + 0.18, y + 0.72, w - 0.18, 0.6, note, size=10, color=MUTED)


def add_img_fit(slide, path: Path, x: float, y: float, max_w: float, max_h: float, border: RGBColor | None = None) -> None:
    if not path.exists():
        return
    with Image.open(path) as im:
        iw, ih = im.size
    asp = iw / ih
    w, h = max_w, max_w / asp
    if h > max_h:
        h = max_h
        w = max_h * asp
    px = x + (max_w - w) / 2
    py = y + (max_h - h) / 2
    if border is not None:
        fr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(px - 0.02), Inches(py - 0.02), Inches(w + 0.04), Inches(h + 0.04))
        fr.fill.background()
        fr.line.color.rgb = border
        fr.line.width = Pt(0.75)
    slide.shapes.add_picture(str(path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))


def build_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 01 — COVER (DARK BOOKEND)
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, CHARCOAL)
    add_text(s1, 0.78, 0.44, 7.0, 0.24, "SAMSUNG INNOVATION CAMPUS · AI CAPSTONE 2026", size=9.2, color=MUTED_INV, font=FONT_MONO)
    add_text(s1, 8.2, 0.44, 4.35, 0.24, "TÜRKİYE (TR) · UN SDG 6 · 7 · 9 · 13", size=9.2, color=MUTED_INV, font=FONT_MONO, align=PP_ALIGN.RIGHT)
    add_text(s1, 0.78, 1.42, 4.7, 0.28, "01 / 10 — TEZ", size=9.5, color=GREEN_INV, font=FONT_MONO)
    add_text(s1, 0.78, 1.78, 4.9, 2.2, "Türkiye AI Veri Merkezleri İçin Karbon & Maliyet Optimizasyonu", size=31, color=INK_INV, font=FONT_HEAD, bold=True)
    add_text(s1, 0.78, 4.15, 4.7, 1.05, "Yapay zekayı sadece daha hızlı değil — Türkiye'nin güneşine, rüzgârına, piyasa fiyatına ve suyuna göre daha akıllı çalıştırmak.", size=12, color=MUTED_INV)
    add_line(s1, 0.78, 5.42, 4.6, 0.015, RULE_INV)
    add_text(s1, 0.78, 5.58, 2.2, 0.3, "Irmak Yılmaz", size=13, color=INK_INV, font=FONT_MONO, bold=True)
    add_text(s1, 0.78, 5.88, 2.2, 0.3, "Bireysel Capstone Projesi", size=10, color=MUTED_INV)
    add_text(s1, 3.05, 5.58, 2.4, 0.3, "26.304 Saat", size=13, color=INK_INV, font=FONT_MONO, bold=True)
    add_text(s1, 3.05, 5.88, 2.5, 0.3, "Gerçek 2023–2025 EPİAŞ + Open-Meteo", size=10, color=MUTED_INV)
    add_img_fit(s1, MEDIA / "hero_3d_studio.png", 5.85, 1.32, 6.7, 4.9, border=RULE_INV)
    add_footer(s1, "ANKARA AI DC // TR GRID", 1, dark=True)

    # SLIDE 02 — OPPORTUNITY (BESPOKE TURKISH DIURNAL WAVE)
    s2 = prs.slides.add_slide(blank)
    set_bg(s2, PAPER)
    add_header(s2, "02 — NEDEN TÜRKİYE ŞEBEKESİ?", "Aynı gün içinde elektrik %32 daha temiz ve %33 daha ucuz olabiliyor")
    add_img_fit(s2, CHARTS / "chart_02.png", 0.75, 1.85, 7.2, 4.25)
    add_text(s2, 0.78, 6.22, 7.1, 0.35, "Kaynak: 2025 gerçek EPİAŞ saatlik üretim ve Gün Öncesi Piyasası (PTF) ortalaması (8.760 saat).", size=9.5, color=MUTED)
    add_rail_block(s2, 8.28, 1.95, 4.25, GREEN, "EN TEMİZ %20 vs. EN KİRLİ %20 SAAT", "352 g vs. 521 g", GREEN, "Yenilenebilir payı %53,9'a çıktığında PTF 2.889₺'den 1.929₺'ye düşer.")
    add_rail_block(s2, 8.28, 3.55, 4.25, AMBER, "2025 SIFIR-FİYAT FIRSATI", "121 Saat ≈ 0₺", AMBER, "Güneş ve rüzgâr fazlasıyla EPİAŞ PTF'nin neredeyse sıfıra indiği pencereler.")
    add_rail_block(s2, 8.28, 5.15, 4.25, INK, "ESNEK YÜK GERÇEĞİ", "12–48 Saat Esnek", INK, "AI eğitimi kayabilir; buna rağmen bugün kümeler işleri T=0 anında körlemesine başlatıyor.")
    add_footer(s2, "2025 GERÇEK EPİAŞ MERIT-ORDER ANALİZİ · R = −0,455 (YENİLENEBİLİR vs. PTF)", 2)

    # SLIDE 03 — 3 HIDDEN TRAPS
    s3 = prs.slides.add_slide(blank)
    set_bg(s3, PAPER)
    add_header(s3, "03 — PROBLEMİN DERİN FİZİĞİ", "Tek bir metriğe bakan zamanlama, başka bir krizi büyütür")
    add_text(s3, 0.78, 1.72, 10.5, 0.45, "2025 Türkiye verisiyle 3 klasik tek-amaçlı politikayı test ettik ve literatürde sıkça gözden kaçan 3 çarpıcı ödünleşimi ölçtük:", size=12, color=MUTED)
    traps = [
        ("TUZAK A · SADECE KARBON (α = 1,0)", "+10,5%", RED, 0.65, "Elektrik Faturası Artışı", "Temiz akşam saatlerine kayan AI işleri yüksek EPİAŞ PTF fiyat pikine yakalanır; CFO projeyi veto eder."),
        ("TUZAK B · SADECE ŞEBEKE (YAZ)", "+19,0%", AMBER, 0.92, "Buharlaşmalı Su Artışı", "Yazın öğlen güneşi kovalamak işi Ankara'nın 34–38°C sıcağına yığar; soğutma PUE ve su tüketimi patlar."),
        ("TUZAK C · SADECE MALİYET (α = 0,0)", "+2,2%", RED, 0.34, "Karbon Emisyonu Artışı", "En ucuz gece saatleri kömür baz yükünün yoğunlaştığı saatlerdir; fatura düşerken karbon artar."),
    ]
    for i, (tag, num, col, frac, lbl, desc) in enumerate(traps):
        x = 0.78 + i * 4.02
        if i > 0:
            add_line(s3, x - 0.22, 2.55, 0.015, 3.65, RULE)
        add_text(s3, x, 2.62, 3.65, 0.28, tag, size=9.2, color=MUTED, font=FONT_MONO)
        add_text(s3, x, 3.05, 3.65, 0.95, num, size=46, color=col, font=FONT_MONO, bold=True)
        add_text(s3, x, 4.1, 3.65, 0.34, lbl, size=14, color=INK, font=FONT_HEAD, bold=True)
        add_line(s3, x, 4.52, 3.55, 0.07, RULE)
        add_line(s3, x, 4.52, 3.55 * frac, 0.07, col)
        add_text(s3, x, 4.74, 3.58, 1.3, desc, size=11.2, color=MUTED)
    add_footer(s3, "ÇÖZÜM: KARBON + PTF + ISIL PUE + CONFORMAL RİSK + GPU GÜÇ TAVANI TEK MOTORDA", 3)

    # SLIDE 04 — 4-LAYER ARCHITECTURE PIPELINE
    s4 = prs.slides.add_slide(blank)
    set_bg(s4, PAPER)
    add_header(s4, "04 — SİSTEM MİMARİSİ & BİLİMSEL DOĞRULAMA", "Veriden çalışan kümeye: 4 mevsimde %4,00 MAPE, sıfır sızıntı")
    add_img_fit(s4, CHARTS / "chart_04.png", 0.78, 1.85, 11.77, 2.6)
    add_line(s4, 0.78, 4.82, 11.77, 0.015, RULE)
    s4_cols = [
        ("4 MEVSİM WALK-FORWARD", "+%25–48", GREEN, "Kış %4,0 · Bahar %4,4 · Yaz %3,7 · Güz %3,9 (Naive üzeri RMSE)"),
        ("HİBRİT ENSEMBLE (72S)", "#1 Model", BLUE, "Gerçekçi hava tahmininde her tekil modeli 48s ve 72s'de geçer"),
        ("MARJİNAL EMİSYON (MEF)", "268,9 g", INK, "Hawkes/Callaway (R²=0,682): Hidro %47,3 · Gaz %37,2 · Kömür %9"),
        ("ZOR GÜN ŞEFFAFLIĞI", "%3,45–10,2", AMBER, "İş günü %3,45 · Rüzgâr rampası %5,24 · Bayram %10,22 denetimi"),
    ]
    for i, (t, m, col, d) in enumerate(s4_cols):
        x = 0.78 + i * 3.01
        if i > 0:
            add_line(s4, x - 0.16, 4.98, 0.012, 1.48, RULE)
        add_text(s4, x, 5.02, 2.74, 0.24, t, size=8.6, color=MUTED, font=FONT_MONO)
        add_text(s4, x, 5.3, 2.74, 0.48, m, size=20, color=col, font=FONT_MONO, bold=True)
        add_text(s4, x, 5.82, 2.74, 0.7, d, size=9.8, color=MUTED)
    add_footer(s4, "M1–M5 TAMAMLANDI · OPEN-METEO HISTORICAL FORECAST STRES TESTİ (<%4,6 MAPE)", 4)

    # SLIDE 05 — LIVE 3D DIGITAL TWIN STAGE (DARK CINEMA)
    s5 = prs.slides.add_slide(blank)
    set_bg(s5, CHARCOAL)
    add_header(s5, "05 — CANLI ÜRÜN DEMOSU · THREE.JS 3D VERİ MERKEZİ İKİZİ", "TEİAŞ trafosundan NVIDIA GB200 NVL72 kabinlerine canlı fiziksel simülasyon", dark=True)
    add_img_fit(s5, MEDIA / "hero_3d_studio.png", 0.78, 1.72, 11.77, 3.85, border=RULE_INV)
    s5_cols = [
        ("01 · TEİAŞ 34.5 kV", GREEN_INV, "Canlı trafo yükü, PTF fiyat sinyali ve Rebound koruması"),
        ("02 · 8× 42U KABİN", GREEN_INV, "Pod A (%40 sabit) · Pod B (NVL72) · Pod C (24s esnek)"),
        ("03 · CDU & 4 FAN", BLUE_INV, "Ankara sıcaklığına bağlı canlı PUE(T) ve Net-0 su soğutması"),
        ("04 · SLURM & ISO 21031", AMBER_INV, "Hazır sbatch, K8s CronJob ve 7552/TR-ETS JSON sertifikası"),
    ]
    for i, (t, col, d) in enumerate(s5_cols):
        x = 0.78 + i * 3.01
        if i > 0:
            add_line(s5, x - 0.16, 5.76, 0.012, 0.85, RULE_INV)
        add_text(s5, x, 5.76, 2.74, 0.25, t, size=9.8, color=col, font=FONT_MONO, bold=True)
        add_text(s5, x, 6.04, 2.74, 0.65, d, size=9.8, color=MUTED_INV)
    add_footer(s5, "FASTAPI (GSF SDK) · REACT 19 · THREE.JS · 20/20 PYTEST · VIDEO: docs/media/demo_3d_studio.mp4", 5, dark=True)

    # SLIDE 06 — CARBON + PTF PARETO (BESPOKE TURKISH SVG)
    s6 = prs.slides.add_slide(blank)
    set_bg(s6, PAPER)
    add_header(s6, "06 — BULGU #1 · KARBON + EPİAŞ PTF ÇİFT AMAÇLI OPTİMİZASYON", "α = 0,70 ile karbonu %7,89, faturayı %12,38 aynı anda düşürüyoruz")
    add_img_fit(s6, CHARTS / "chart_06.png", 0.72, 1.8, 7.35, 4.65)
    add_rail_block(s6, 8.32, 1.95, 4.22, GREEN, "10 MW ANKARA AI TESİSİ · %60 EĞİTİM", "−1.714 ton CO₂ / yıl", GREEN, "78.729 olgun ağacın yıllık emilimine eşdeğer · %100 deadline uyumu.")
    add_rail_block(s6, 8.32, 3.55, 4.22, AMBER, "EPİAŞ PTF TOPTAN FATURA TASARRUFU", "−11,80 Mn TL / yıl", AMBER, "Sadece karbon politikasının +%10,5'lik maliyet tuzağını tamamen tersine çevirir.")
    add_rail_block(s6, 8.32, 5.15, 4.22, INK, "AB SKDM (CBAM) KARBON DEĞERİ", "€137.130 / yıl", INK, "Pause & Resume dinamik programlama · %2 checkpoint enerji bedeli dahil.")
    add_footer(s6, "2025 GERÇEK EPİAŞ PTF + HISTORICAL FORECAST · 48 SAAT DEADLINE · PAUSE & RESUME", 6)

    # SLIDE 07 — SUMMER THERMAL & WATER PARADOX
    s7 = prs.slides.add_slide(blank)
    set_bg(s7, PAPER)
    add_header(s7, "07 — BULGU #2 · ISIL-FARKINDA SOĞUTMA & SU NEXUS (CO₂ = IT × PUE(T) × CI)", "Yazın öğlen güneşi kovalamak suyu +%19 artırır — ısıl zamanlama ikisini kurtarır")
    add_img_fit(s7, CHARTS / "chart_07.png", 0.72, 1.82, 7.15, 4.35)
    add_text(s7, 0.78, 6.22, 7.05, 0.4, "Haziran–Ağustos 2025 Ankara ortalaması (gCO2eq / IT kWh). 12–16s arası şebeke karbonu düşerken soğutma PUE'si 1,47'ye fırlar.", size=9.5, color=MUTED)
    add_text(s7, 8.22, 1.9, 4.3, 0.25, "3 ŞEHİRDE YAZ DOĞRULAMASI (ISIL vs. SAF)", size=8.8, color=MUTED, font=FONT_MONO)
    cities = [
        ("Ankara (İç Anadolu)", "−%9,7 CO₂ · −%15,5 su", GREEN, "Saf zamanlayıcı suyu +%19,0 artırırken işlerin %98,6'sı serin saate alınır."),
        ("İzmir (Ege)", "−%10,3 CO₂ · −%13,3 su", BLUE, "Net su tasarrufuna (+%2,3) geçer; yaz CO₂ kazancı +%1,9 puan artar."),
        ("Konya (GES Koridoru)", "−%9,8 CO₂ · −%13,1 su", GREEN, "Güneş koridorunda da öğle ısı cezası serin saatlere kaydırılır."),
    ]
    cy = 2.25
    for name, metric, col, desc in cities:
        add_text(s7, 8.22, cy, 2.05, 0.26, name, size=11, color=INK, font=FONT_HEAD, bold=True)
        add_text(s7, 10.22, cy, 2.33, 0.26, metric, size=10.2, color=col, font=FONT_MONO, bold=True, align=PP_ALIGN.RIGHT)
        add_text(s7, 8.22, cy + 0.26, 4.33, 0.44, desc, size=9.3, color=MUTED)
        add_line(s7, 8.22, cy + 0.78, 4.33, 0.012, RULE)
        cy += 0.9
    add_rail_block(s7, 8.22, 5.15, 4.33, BLUE, "10 MW ANKARA · NVL72 KAPALI DEVRE (SDG 6)", "37,56 Mn L → 0 L", BLUE, "Yılda 15 olimpik havuz su kurtarılır (Net-0 Su) · Toplam −8.682 tCO₂/yıl.", h=1.22)
    add_footer(s7, "GERÇEK 2025 ANKARA · İZMİR · KONYA OPEN-METEO VERİSİ · ASHRAE A1/A2 vs. W45 FİZİĞİ", 7)

    # SLIDE 08 — CONFORMAL ONLINE ACI & ZERO-REGRET
    s8 = prs.slides.add_slide(blank)
    set_bg(s8, PAPER)
    add_header(s8, "08 — BULGU #3 · BELİRSİZLİK ÖLÇÜMÜ & ÜRETİM GÜVENİLİRLİĞİ", "Tahmin yanıldığında bile kararların %97,02'si zarara sokmuyor")
    add_img_fit(s8, CHARTS / "chart_08.png", 0.72, 1.82, 7.2, 4.35)
    add_text(s8, 0.78, 6.22, 7.1, 0.4, "72 saatlik sızıntısız embargolu kronolojik test (2.615 görülmemiş pencere · Historical Forecast). İş Günü ACI %90,6 · 29 Ekim %97,9.", size=9.5, color=MUTED)
    add_rail_block(s8, 8.28, 1.95, 4.25, BLUE, "MEVSİM KAYMASINDA KAPSAMA (ONLINE ACI)", "%83,4 → %88,9", BLUE, "Yaz kalibrasyonlu statik CQR sonbaharda kayarken Online ACI (Gibbs & Candès) %90 hedefini yakalar.")
    add_rail_block(s8, 8.28, 3.55, 4.25, GREEN, "SIFIR-PİŞMANLIK ORANI (1.308 İŞ)", "%94,9 → %97,02", GREEN, "CQR-Gated koruma pişmanlık olaylarını %41,8 azaltır; CO₂ kazancının %99,1'ini (−%8,70) korur.")
    add_rail_block(s8, 8.28, 5.15, 4.25, INK, "EN OYNAK %20 PENCEREDE EN KÖTÜ KAYIP (P99)", "−%1,36 → −%0,30", GREEN, "Kuyruk riskinde %78 düşüş; ciddi pişmanlık (>%2) yarı yarıya iner (%0,77 → %0,38).")
    add_footer(s8, "SPLIT CQR (ROMANO 2019) + ONLINE ACI (GIBBS & CANDÈS 2021) · 48 SAATLİK GERÇEKÇİ TEST", 8)

    # SLIDE 09 — FULL-STACK POWER CAP, TTK, ISO 21031 & BESS CAPEX
    s9 = prs.slides.add_slide(blank)
    set_bg(s9, PAPER)
    add_header(s9, "09 — BULGU #4 · %100 TESİS OPTİMİZASYONU, SCOPE 3 & BATARYA EKONOMİSİ", "Yazılım, batarya yatırımını %60,4 küçültür ve canlı inference'ı da devreye alır")
    add_img_fit(s9, CHARTS / "chart_09.png", 0.72, 1.82, 7.2, 4.35)
    add_text(s9, 0.78, 6.22, 7.1, 0.4, "10 MW Ankara AI Tesisi + 45 MWp Konya GES + 15 MW Ege RES PPA (%100 yıllık YEK-G eşleşmesi · gerçek 2025 saatlik 24/7 CFE).", size=9.5, color=MUTED)
    add_rail_block(s9, 8.28, 1.95, 4.25, GREEN, "POD A CANLI INFERENCE (%40 · ZEUS)", "−%11,1 CO₂ · −%11,2 PTF", GREEN, "75–85% TDP güç tavanıyla sadece +%1,8 gecikme · +12,80 Mn TL/yıl (artık tesisin %100'ü optimize!).")
    add_rail_block(s9, 8.28, 3.55, 4.25, AMBER, "TEİAŞ TALEP TARAFI KATILIMI (TTK · <60SN)", "+7,26 Mn TL / yıl", AMBER, "3,13 MW anlık yük düşüşüyle (EPRI DCFlex modeli) tek 10 MW tesiste toplam 31,86 Mn TL/yıl değer.")
    add_rail_block(s9, 8.28, 5.15, 4.25, INK, "ISO/IEC 21031 GÖMÜLÜ KARBON (SCOPE 3 · M)", "24s vs. 48s Kırılması", INK, "Boş bekleyen özel GPU 24s'de pik yapar (−%5,4 → 72s −%0,7); backfill ile −%11,7 net SCI + canlı JSON sertifika.")
    add_footer(s9, "EPRI DCFLEX / ZEUS (NSDI) / ISO 21031:2024 · YAZILIM = $17,03M (673 MN TL) FİZİKSEL BATARYA TASARRUFU", 9)

    # SLIDE 10 — MONUMENTAL CLOSING: 2030 HIT-30 1 GW (DARK BOOKEND)
    s10 = prs.slides.add_slide(blank)
    set_bg(s10, CHARCOAL)
    add_text(s10, 0.78, 0.52, 11.77, 0.28, "10 — ULUSAL ÖLÇEK · TÜRKİYE 2030 HİT-30 (1 GW) & 7552 İKLİM KANUNU / TR-ETS", size=9.2, color=GREEN_INV, font=FONT_MONO)
    add_text(s10, 0.78, 0.92, 11.77, 1.32, "Yapay zeka veri merkezlerini şebeke yükünden\nesnek ve temiz güç varlığına dönüştürüyoruz.", size=30, color=INK_INV, font=FONT_HEAD, bold=True)
    add_line(s10, 0.78, 2.38, 11.77, 0.015, RULE_INV)
    s10_cols = [
        ("YILLIK EMİSYON AZALTIMI", "396 kt", GREEN_INV, "CO₂eq / Yıl", "1 GW tam tesis (%60 eğitim + %40 güç tavanı + TTK)"),
        ("TOPLAM EKONOMİK DEĞER", "3,19 Mr", AMBER_INV, "TL / Yıl (€108,5M)", "EPİAŞ PTF tasarrufu + TEİAŞ TTK + AB SKDM / TR-ETS"),
        ("ANLIK ŞEBEKE REZERVİ", "312 MW", BLUE_INV, "<60sn Esnek Düşüş", "Orta ölçekli bir santral kadar hızlı TEİAŞ pik koruması"),
        ("KURTARILAN SU (SDG 6)", "3,76 Mr", INK_INV, "Litre / Yıl", "1.500 olimpik havuz — kapalı devre NVL72 soğutma ile"),
    ]
    for i, (tag, num, col, lbl, desc) in enumerate(s10_cols):
        x = 0.78 + i * 3.01
        if i > 0:
            add_line(s10, x - 0.16, 2.88, 0.015, 3.3, RULE_INV)
        add_text(s10, x, 2.96, 2.74, 0.25, tag, size=8.6, color=MUTED_INV, font=FONT_MONO)
        add_text(s10, x, 3.4, 2.74, 0.85, num, size=40, color=col, font=FONT_MONO, bold=True)
        add_text(s10, x, 4.34, 2.74, 0.34, lbl, size=13, color=INK_INV, font=FONT_HEAD, bold=True)
        add_text(s10, x, 4.74, 2.74, 1.2, desc, size=10.5, color=MUTED_INV)
    add_footer(s10, "TEŞEKKÜRLER · IRMAK YILMAZ · CANLI DEMO & SORU-CEVAP", 10, dark=True)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved synced 10-slide Swiss PowerPoint -> {OUT_PPTX.relative_to(ROOT)} ({OUT_PPTX.stat().st_size / 1024:.1f} KB)")
    return OUT_PPTX


if __name__ == "__main__":
    build_pptx()
