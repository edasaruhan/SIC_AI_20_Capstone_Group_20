"""Build native editable Swiss-editorial PowerPoint presentation (docs/presentation/Turkiye_AI_Karbon_Sunum.pptx).

Matches the exact visual-first, zero-AI-slop Swiss editorial design of docs/presentation/sunum.html:
- 16:9 widescreen (13.333 x 7.5 in)
- Warm architectural paper (#F4F4F0) + stark matte charcoal bookends (#111418)
- Hairline 1pt structural rules, zero floating cards, zero decorative icon grids
- Real high-resolution 3D Studio hero render + verified 2025 publication figures

Usage:
    uv run --no-project --with python-pptx python src/analysis/generate_presentation_pptx.py
"""

from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
FIGURES = ROOT / "reports" / "figures"
MEDIA = ROOT / "docs" / "media"
OUT_PPTX = ROOT / "docs" / "presentation" / "Turkiye_AI_Karbon_Sunum.pptx"

# Swiss Architectural Palette
PAPER = RGBColor(0xF4, 0xF4, 0xF0)
CHARCOAL = RGBColor(0x11, 0x14, 0x18)
INK = RGBColor(0x14, 0x17, 0x1A)
INK_INV = RGBColor(0xF2, 0xF4, 0xF7)
MUTED = RGBColor(0x5A, 0x61, 0x69)
MUTED_INV = RGBColor(0x9A, 0xA4, 0xB2)
RULE = RGBColor(0xD5, 0xD5, 0xCE)
RULE_INV = RGBColor(0x2A, 0x30, 0x3A)
GREEN = RGBColor(0x04, 0x78, 0x57)
GREEN_INV = RGBColor(0x34, 0xD3, 0x99)
RED = RGBColor(0xB9, 0x1C, 0x1C)
BLUE = RGBColor(0x03, 0x69, 0xA1)
BLUE_INV = RGBColor(0x38, 0xBD, 0xF8)
AMBER = RGBColor(0xB4, 0x53, 0x09)
AMBER_INV = RGBColor(0xFB, 0xBF, 0x24)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_HEAD = "Segoe UI Semibold"
FONT_BODY = "Segoe UI"
FONT_MONO = "Consolas"


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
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
    size: float = 14,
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


def add_footer(slide, left_text: str, num: int, total: int = 9, dark: bool = False) -> None:
    c_rule = RULE_INV if dark else RULE
    c_txt = MUTED_INV if dark else MUTED
    add_line(slide, 0.75, 6.82, 11.83, 0.015, c_rule)
    add_text(slide, 0.75, 6.92, 9.5, 0.3, left_text, size=9, color=c_txt, font=FONT_MONO)
    add_text(slide, 10.8, 6.92, 1.78, 0.3, f"{num:02d} / {total:02d}", size=9, color=c_txt, font=FONT_MONO, align=PP_ALIGN.RIGHT)


def add_header(slide, eyebrow: str, headline: str, dark: bool = False) -> None:
    add_text(slide, 0.75, 0.48, 11.8, 0.28, eyebrow, size=9.5, color=MUTED_INV if dark else MUTED, font=FONT_MONO)
    add_text(slide, 0.75, 0.78, 11.8, 0.75, headline, size=24, color=INK_INV if dark else INK, font=FONT_HEAD, bold=True)
    add_line(slide, 0.75, 1.56, 11.83, 0.015, RULE_INV if dark else RULE)


def add_image_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float, border: RGBColor | None = RULE) -> None:
    if not img_path.exists():
        return
    from PIL import Image
    with Image.open(img_path) as im:
        iw, ih = im.size
    aspect = iw / ih
    w, h = max_w, max_w / aspect
    if h > max_h:
        h = max_h
        w = max_h * aspect
    px = x + (max_w - w) / 2
    py = y + (max_h - h) / 2
    if border is not None:
        frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(px - 0.02), Inches(py - 0.02), Inches(w + 0.04), Inches(h + 0.04))
        frame.fill.solid()
        frame.fill.fore_color.rgb = WHITE
        frame.line.color.rgb = border
        frame.line.width = Pt(0.75)
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))


def build_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 01 — COVER (DARK BOOKEND)
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, CHARCOAL)
    add_text(s1, 0.75, 0.45, 7.0, 0.25, "SAMSUNG INNOVATION CAMPUS · AI CAPSTONE 2026", size=9.5, color=MUTED_INV, font=FONT_MONO)
    add_text(s1, 8.2, 0.45, 4.38, 0.25, "TÜRKİYE ŞEBEKESİ (TR) · SDG 6 · 7 · 9 · 13", size=9.5, color=MUTED_INV, font=FONT_MONO, align=PP_ALIGN.RIGHT)
    add_text(s1, 0.75, 1.45, 4.7, 0.3, "00 — PROJE ÖZETİ", size=10, color=GREEN_INV, font=FONT_MONO)
    add_text(s1, 0.75, 1.82, 4.9, 2.2, "Türkiye AI Veri Merkezleri İçin Karbon & Maliyet Optimizasyonu", size=31, color=INK_INV, font=FONT_HEAD, bold=True)
    add_text(s1, 0.75, 4.15, 4.8, 1.1, "72 saatlik olasılıksal şebeke karbon tahmini, EPİAŞ PTF maliyet dengesi, soğutma suyu fiziği ve canlı 3D veri merkezi dijital ikizi.", size=12.5, color=MUTED_INV)
    add_line(s1, 0.75, 5.45, 4.6, 0.015, RULE_INV)
    add_text(s1, 0.75, 5.62, 2.3, 0.3, "Irmak Yılmaz", size=13, color=INK_INV, font=FONT_MONO, bold=True)
    add_text(s1, 0.75, 5.92, 2.3, 0.3, "Bireysel Capstone Projesi", size=10, color=MUTED_INV)
    add_text(s1, 3.15, 5.62, 2.3, 0.3, "26.304 Saat", size=13, color=INK_INV, font=FONT_MONO, bold=True)
    add_text(s1, 3.15, 5.92, 2.5, 0.3, "2023–2025 EPİAŞ + Open-Meteo", size=10, color=MUTED_INV)
    add_image_fit(s1, MEDIA / "hero_3d_studio.png", 5.85, 1.35, 6.72, 4.9, border=RULE_INV)
    add_footer(s1, "ANKARA AI DC // TR GRID", 1, dark=True)

    # SLIDE 02 — THE 3 HIDDEN TRAPS
    s2 = prs.slides.add_slide(blank)
    set_bg(s2, PAPER)
    add_header(s2, "01 — PROBLEMİN GERÇEK FİZİĞİ", "AI iş yükünü tek bir metriğe göre zamanlamak üç gizli tuzak üretir")
    add_text(s2, 0.75, 1.72, 10.5, 0.55, "Türkiye elektrik şebekesinde karbon yoğunluğu gün içinde 200+ gCO2eq/kWh oynar. Tek bir değişkene odaklanmak faturayı, suyu veya emisyonu bozar.", size=12.5, color=MUTED)
    traps = [
        ("TUZAK A · SADECE KARBON (α = 1.0)", "+10,5%", RED, "Elektrik Faturası Artışı", "Temiz akşam/öğle saatlerine yığılan eğitim işleri EPİAŞ PTF piyasa fiyat pikine yakalanır; fatura büyür."),
        ("TUZAK B · SADECE ŞEBEKE (YAZ)", "+19,0%", AMBER, "Soğutma Suyu Tüketimi Artışı", "Yazın güneş piki uğruna işi Ankara'nın 34–38°C öğle sıcağına atmak soğutma PUE'sini ve suyu patlatır."),
        ("TUZAK C · SADECE MALİYET (α = 0.0)", "+2,2%", RED, "Karbon Salımı Artışı", "En ucuz gece saatleri kömür baz yükünün ağır bastığı saatlerdir; fatura düşerken karbon yükselir."),
    ]
    for i, (tag, num, col, lbl, desc) in enumerate(traps):
        x = 0.75 + i * 4.02
        if i > 0:
            add_line(s2, x - 0.22, 2.55, 0.015, 3.65, RULE)
        add_text(s2, x, 2.65, 3.65, 0.3, tag, size=9.5, color=MUTED, font=FONT_MONO)
        add_text(s2, x, 3.15, 3.65, 0.95, num, size=46, color=col, font=FONT_MONO, bold=True)
        add_text(s2, x, 4.25, 3.65, 0.35, lbl, size=14, color=INK, font=FONT_HEAD, bold=True)
        add_text(s2, x, 4.68, 3.6, 1.35, desc, size=11.5, color=MUTED)
    add_footer(s2, "2025 GERÇEK EPİAŞ + OPEN-METEO SİMÜLASYONU · 8.760 SAAT", 2)

    # SLIDE 03 — DATA VERIFICATION & 4-SEASON FORECAST
    s3 = prs.slides.add_slide(blank)
    set_bg(s3, PAPER)
    add_header(s3, "02 — VERİ DOĞRULAMA & 72 SAATLİK TAHMİN MOTORU", "4 mevsimin tamamında %4,00 ortalama hata — sıfır veri sızıntısı")
    rows = [
        ("Electricity Maps TR Farkı", "+0,35% (r=0,9987)", GREEN),
        ("4 Mevsim Walk-Forward", "%4,00 MAPE", INK),
        ("Naive Üzeri Kazanç", "+%25 – +%48 RMSE", GREEN),
        ("Gerçekçi Hava (72s)", "Hibrit Ensemble #1", INK),
        ("Marjinal Emisyon (MEF)", "268,9 g (R²=0,682)", BLUE),
    ]
    y = 2.05
    for k, v, col in rows:
        add_line(s3, 0.75, y, 4.45, 0.012, RULE)
        add_text(s3, 0.75, y + 0.12, 2.35, 0.32, k, size=11, color=MUTED)
        add_text(s3, 3.05, y + 0.12, 2.15, 0.32, v, size=11, color=col, font=FONT_MONO, bold=True, align=PP_ALIGN.RIGHT)
        y += 0.56
    add_line(s3, 0.75, y, 4.45, 0.012, RULE)
    add_text(s3, 0.75, y + 0.25, 4.45, 1.4, "LightGBM + XGBoost + PyTorch CNN-LSTM + TFT; 5 Türkiye bölgesinin (Konya, İzmir, Balıkesir, Çanakkale, Ankara) gerçek tarihsel hava tahminleriyle doğrulandı.", size=11, color=MUTED)
    add_image_fit(s3, FIGURES / "adv_02_seasonal_cv_and_slices.png", 5.5, 1.82, 7.08, 4.72)
    add_footer(s3, "M1–M3 DOĞRULANDI · HAWKES/CALLAWAY MEF: HİDRO %47,3 · GAZ %37,2 · KÖMÜR %9,0", 3)

    # SLIDE 04 — 3D STUDIO & SYSTEM ARCHITECTURE
    s4 = prs.slides.add_slide(blank)
    set_bg(s4, PAPER)
    add_header(s4, "03 — CANLI ÜRÜN MİMARİSİ & 3D VERİ MERKEZİ İKİZİ", "Tahminden çalışan kümeye: 3D Stüdyo, Slurm, Kubernetes & ISO 21031")
    add_image_fit(s4, MEDIA / "hero_3d_studio.png", 0.75, 1.72, 11.83, 3.78)
    pillars = [
        ("01 · GSF REST API", "Canlı EPİAŞ + Open-Meteo 72s tahmin ve PTF akışı"),
        ("02 · 3D NVL72 STÜDYO", "TEİAŞ 34.5 kV trafo, 8 kabin, canlı PUE & kuru soğutucu"),
        ("03 · SLURM & K8S", "Tek tıkla hazır sbatch & CronJob YAML üretimi"),
        ("04 · ISO 21031 SERTİFİKA", "7552 TR-ETS & AB SKDM uyumlu denetim çıktısı"),
    ]
    for i, (t, d) in enumerate(pillars):
        x = 0.75 + i * 3.02
        if i > 0:
            add_line(s4, x - 0.16, 5.72, 0.012, 0.85, RULE)
        add_text(s4, x, 5.72, 2.75, 0.28, t, size=10.5, color=INK, font=FONT_MONO, bold=True)
        add_text(s4, x, 6.02, 2.75, 0.65, d, size=10, color=MUTED)
    add_footer(s4, "FASTAPI · REACT 19 · THREE.JS · 20/20 PYTEST · GITHUB ACTIONS CI (VIDEO: docs/media/demo_3d_studio.mp4)", 4)

    # SLIDE 05 — CARBON + PTF PARETO
    s5 = prs.slides.add_slide(blank)
    set_bg(s5, PAPER)
    add_header(s5, "04 — BULGU #1 · ÇİFT AMAÇLI KARBON & EPİAŞ PTF OPTİMİZASYONU", "α = 0,70 noktasında hem karbonu %7,9 hem faturayı %12,4 birlikte düşürüyoruz")
    add_image_fit(s5, FIGURES / "adv_03_carbon_cost_pareto.png", 0.75, 1.82, 7.85, 4.72)
    add_line(s5, 8.92, 2.0, 0.03, 4.25, GREEN)
    add_text(s5, 9.18, 2.0, 3.4, 0.28, "10 MW ANKARA AI TESİSİ · α = 0,70", size=9.5, color=MUTED, font=FONT_MONO)
    add_text(s5, 9.18, 2.45, 3.4, 0.55, "−1.714 ton CO₂", size=24, color=GREEN, font=FONT_MONO, bold=True)
    add_text(s5, 9.18, 3.0, 3.4, 0.45, "Yıllık eğitim emisyonu azaltımı (78.729 ağaç)", size=10.5, color=MUTED)
    add_text(s5, 9.18, 3.68, 3.4, 0.55, "−11,80 Mn TL", size=24, color=AMBER, font=FONT_MONO, bold=True)
    add_text(s5, 9.18, 4.23, 3.4, 0.45, "Yıllık EPİAŞ PTF toptan elektrik tasarrufu", size=10.5, color=MUTED)
    add_text(s5, 9.18, 4.9, 3.4, 0.55, "€137.130 / yıl", size=24, color=INK, font=FONT_MONO, bold=True)
    add_text(s5, 9.18, 5.45, 3.4, 0.45, "AB SKDM (CBAM) değeri · %100 deadline", size=10.5, color=MUTED)
    add_footer(s5, "PAUSE & RESUME DİNAMİK PROGRAMLAMA · %2 CHECKPOINT MALİYETİ DAHİL", 5)

    # SLIDE 06 — SUMMER THERMAL & WATER PARADOX
    s6 = prs.slides.add_slide(blank)
    set_bg(s6, PAPER)
    add_header(s6, "05 — BULGU #2 · ISIL-FARKINDA SOĞUTMA & SU NEXUS (CO₂ = IT × PUE(T) × CI)", "Isıl-farkında zamanlama yazın hem daha çok CO₂ hem %15,5 su kurtarır")
    add_image_fit(s6, FIGURES / "adv_05_thermal_water_nexus.png", 0.75, 1.72, 11.83, 3.35)
    add_line(s6, 0.75, 5.25, 11.83, 0.012, RULE)
    s6_cols = [
        ("ANKARA (YAZ · HAZ–AĞU)", "−%7,9 → −%9,7 CO₂", GREEN, "Saf zamanlayıcı suyu +%19 artırırken ısıl zamanlama %15,5 su kurtarır."),
        ("İZMİR & KONYA DOĞRULAMASI", "−%10,3 / −%9,8 CO₂", BLUE, "İzmir'de net su tasarrufuna (+%2,3) geçer; yaz işlerinin %99'u yeniden planlanır."),
        ("NVL72 KAPALI DEVRE (10 MW)", "37,56 Mn L → 0 L", INK, "Yılda 15 olimpik yüzme havuzu su tasarrufu (Net-0 Su) · −8.682 tCO₂/yıl."),
    ]
    for i, (t, m, col, d) in enumerate(s6_cols):
        x = 0.75 + i * 4.02
        if i > 0:
            add_line(s6, x - 0.2, 5.38, 0.012, 1.25, RULE)
        add_text(s6, x, 5.38, 3.65, 0.25, t, size=9, color=MUTED, font=FONT_MONO)
        add_text(s6, x, 5.65, 3.65, 0.42, m, size=18, color=col, font=FONT_MONO, bold=True)
        add_text(s6, x, 6.1, 3.65, 0.6, d, size=10, color=MUTED)
    add_footer(s6, "GERÇEK 2025 ANKARA · İZMİR · KONYA OPEN-METEO SICAKLIK VERİSİ · SDG 6 TEMİZ SU", 6)

    # SLIDE 07 — CONFORMAL ONLINE ACI & ZERO-REGRET
    s7 = prs.slides.add_slide(blank)
    set_bg(s7, PAPER)
    add_header(s7, "06 — BULGU #3 · BELİRSİZLİK ÖLÇÜMÜ & ÜRETİM GÜVENİLİRLİĞİ", "Tahmin yanıldığında bile kararların %97,02'si zarara sokmuyor")
    add_image_fit(s7, FIGURES / "adv_06_conformal_zero_regret.png", 0.75, 1.72, 11.83, 3.35)
    add_line(s7, 0.75, 5.25, 11.83, 0.012, RULE)
    s7_cols = [
        ("MEVSİM KAYMASINA DİRENÇ", "%83,4 → %88,9", BLUE, "Online ACI (Gibbs & Candès), sonbahar/kış geçişinde %90 kapsamayı korur."),
        ("SIFIR-PİŞMANLIK GARANTİSİ", "%97,02 Win Rate", GREEN, "1.308 görülmemiş 48s işte pişmanlık %41,8 azalırken CO₂ kazancının %99'u korunur."),
        ("EN OYNAK %20 PENCERE (P99)", "−%1,36 → −%0,30", INK, "En kötü durum kuyruk kaybında %78 düşüş; ciddi pişmanlık (>%2) yarıya iner."),
    ]
    for i, (t, m, col, d) in enumerate(s7_cols):
        x = 0.75 + i * 4.02
        if i > 0:
            add_line(s7, x - 0.2, 5.38, 0.012, 1.25, RULE)
        add_text(s7, x, 5.38, 3.65, 0.25, t, size=9, color=MUTED, font=FONT_MONO)
        add_text(s7, x, 5.65, 3.65, 0.42, m, size=18, color=col, font=FONT_MONO, bold=True)
        add_text(s7, x, 6.1, 3.65, 0.6, d, size=10, color=MUTED)
    add_footer(s7, "SIZINTISIZ 72S EMBARGO · HISTORICAL FORECAST · İŞ GÜNÜ %90,6 · 29 EKİM %97,9", 7)

    # SLIDE 08 — GPU POWER CAP, TTK, ISO 21031 & BESS CAPEX
    s8 = prs.slides.add_slide(blank)
    set_bg(s8, PAPER)
    add_header(s8, "07 — BULGU #4 · %100 TESİS OPTİMİZASYONU, TEİAŞ TTK & BATARYA EKONOMİSİ", "Yazılım, batarya yatırımını %60,4 küçültür ve canlı inference'ı da optimize eder")
    add_image_fit(s8, FIGURES / "adv_09_bess_247_cfe.png", 0.75, 1.74, 5.8, 3.28)
    add_image_fit(s8, FIGURES / "adv_08_iso_sci_embodied.png", 6.78, 1.74, 5.8, 3.28)
    add_line(s8, 0.75, 5.22, 11.83, 0.012, RULE)
    s8_cols = [
        ("POD A INFERENCE (%40)", "−%11,1 CO₂", GREEN, "Zeus güç tavanıyla +1,8% gecikme · −12,8 Mn TL/yıl"),
        ("TEİAŞ TTK ESNEKLİK", "+7,26 Mn TL", AMBER, "3,13 MW <60sn düşüşle şebekeden yıllık ek gelir"),
        ("24/7 CFE LFP BATARYA", "−$17,03M", BLUE, "108,5 → 43,0 MWh (−673 Mn TL CAPEX tasarrufu)"),
        ("ISO 21031 SCOPE 3 (M)", "24s vs. 48s", INK, "Boş bekleyen GPU 24s pik yapar; backfill −%11,7 SCI"),
    ]
    for i, (t, m, col, d) in enumerate(s8_cols):
        x = 0.75 + i * 3.02
        if i > 0:
            add_line(s8, x - 0.16, 5.35, 0.012, 1.28, RULE)
        add_text(s8, x, 5.35, 2.75, 0.25, t, size=8.5, color=MUTED, font=FONT_MONO)
        add_text(s8, x, 5.62, 2.75, 0.42, m, size=18, color=col, font=FONT_MONO, bold=True)
        add_text(s8, x, 6.08, 2.75, 0.6, d, size=9.8, color=MUTED)
    add_footer(s8, "EPRI DCFLEX / ZEUS / ISO 21031:2024 · TEK 10 MW TESİSTE TOPLAM 31,86 MN TL/YIL DEĞER", 8)

    # SLIDE 09 — NATIONAL 1 GW HIT-30 IMPACT & CLOSING (DARK BOOKEND)
    s9 = prs.slides.add_slide(blank)
    set_bg(s9, CHARCOAL)
    add_text(s9, 0.75, 0.52, 11.8, 0.28, "08 — ULUSAL ÖLÇEK · TÜRKİYE 2030 HİT-30 (1 GW) & 7552 İKLİM KANUNU / TR-ETS", size=9.5, color=GREEN_INV, font=FONT_MONO)
    add_text(s9, 0.75, 0.92, 11.8, 1.3, "Yapay zeka veri merkezlerini şebeke yükünden\nesnek ve temiz güç varlığına dönüştürüyoruz.", size=30, color=INK_INV, font=FONT_HEAD, bold=True)
    add_line(s9, 0.75, 2.35, 11.83, 0.015, RULE_INV)
    s9_cols = [
        ("YILLIK EMİSYON AZALTIMI", "396 kt", GREEN_INV, "CO₂eq / Yıl", "1 GW tam tesis optimizasyonu (%60 eğitim + %40 güç tavanı + TTK)"),
        ("TOPLAM EKONOMİK DEĞER", "3,19 Mr", AMBER_INV, "TL / Yıl (€108,5M)", "EPİAŞ PTF fatura tasarrufu + TEİAŞ TTK + AB SKDM / TR-ETS"),
        ("ANLIK ŞEBEKE REZERVİ", "312 MW", BLUE_INV, "<60sn Esnek Düşüş", "Bir doğalgaz santrali kadar hızlı TEİAŞ pik yönetimi kapasitesi"),
        ("KURTARILAN SU (SDG 6)", "3,76 Mr", INK_INV, "Litre / Yıl", "1.500 olimpik yüzme havuzu — kapalı devre NVL72 soğutma ile"),
    ]
    for i, (tag, num, col, lbl, desc) in enumerate(s9_cols):
        x = 0.75 + i * 3.02
        if i > 0:
            add_line(s9, x - 0.16, 2.85, 0.015, 3.3, RULE_INV)
        add_text(s9, x, 2.95, 2.75, 0.25, tag, size=8.8, color=MUTED_INV, font=FONT_MONO)
        add_text(s9, x, 3.38, 2.75, 0.85, num, size=40, color=col, font=FONT_MONO, bold=True)
        add_text(s9, x, 4.32, 2.75, 0.35, lbl, size=13, color=INK_INV, font=FONT_HEAD, bold=True)
        add_text(s9, x, 4.74, 2.75, 1.2, desc, size=10.5, color=MUTED_INV)
    add_footer(s9, "TEŞEKKÜRLER · IRMAK YILMAZ · CANLI DEMO & SORU-CEVAP", 9, dark=True)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved native PowerPoint -> {OUT_PPTX.relative_to(ROOT)} ({OUT_PPTX.stat().st_size / 1024:.1f} KB)")
    return OUT_PPTX


if __name__ == "__main__":
    build_pptx()
