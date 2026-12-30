import * as React from "react";
import { TurkiyeGridMap } from "./TurkiyeGridMap";
import type { ScheduleResponse } from "@/lib/api";
import { cn } from "@/lib/utils";

interface AdvancedEvidenceViewProps {
  metrics: Record<string, any> | null;
  advanced: Record<string, any> | null;
  data: ScheduleResponse | null;
  powerKw: number;
}

type ChapterId = "all" | "thermal" | "conformal" | "pareto" | "grid" | "frontier";
type CityKey = "ankara" | "izmir" | "konya";

const CHAPTERS: { id: ChapterId; num?: string; label: string }[] = [
  { id: "all", label: "Tümü" },
  { id: "thermal", num: "01", label: "Yaz & Su Paradoksu" },
  { id: "conformal", num: "02", label: "Güvenilirlik (Conformal)" },
  { id: "pareto", num: "03", label: "Karbon & PTF Dengesi" },
  { id: "grid", num: "04", label: "Model & Şebeke" },
  { id: "frontier", num: "05", label: "Güç Tavanı, BESS & ISO SCI" },
];

export function AdvancedEvidenceView({
  metrics,
  advanced,
  data,
  powerKw,
}: AdvancedEvidenceViewProps) {
  const [chapter, setChapter] = React.useState<ChapterId>("all");
  const [city, setCity] = React.useState<CityKey>("ankara");
  const [hoverHour, setHoverHour] = React.useState<number>(14);
  const [hoverConeIdx, setHoverConeIdx] = React.useState<number>(23);
  const [selectedAlpha, setSelectedAlpha] = React.useState<number>(0.7);

  const m1 = metrics?.m1_validation?.overall;
  const p4 = metrics?.phase4_dl_and_stress_test;
  const shap = metrics?.shap_top_features;

  const mef = advanced?.marginal_emissions;
  const seas = advanced?.seasonal_cv_and_ensemble;
  const pareto = advanced?.carbon_cost_pareto;
  const roi = advanced?.turkiye_impact_roi;
  const thermal = advanced?.thermal_water_nexus;
  const conformal = advanced?.conformal_risk;
  const gpuTtk = advanced?.gpu_power_cap_ttk;
  const isoSci = advanced?.iso_sci_embodied;
  const bessCfe = advanced?.bess_cfe_247;

  const p48: any[] = pareto?.pareto_simulation?.by_deadline?.["48h"]?.pause_resume ?? [];
  const dc10 = roi?.single_10mw_ai_datacenter;
  const nat = roi?.national_scale_win_win_alpha_0_6 ?? roi?.["national_scale_win_win_alpha_0.6"];
  const folds24 = seas?.walk_forward_4season_cv?.["24h"]?.folds;
  const slices = seas?.hard_regime_slice_analysis_h24?.slices;
  const ensHf = seas?.hybrid_ensemble?.historical_forecast;

  const ankNexus = thermal?.facility_10mw_ankara_nexus;
  const cityMeta = thermal?.cities?.[city];
  const citySummer = cityMeta?.air_evaporative?.summer_jja;
  const cityDiurnal: any[] =
    thermal?.summer_diurnal_by_city?.[city] ?? thermal?.summer_diurnal_paradox_ankara ?? [];
  const activeDiurnalPt = cityDiurnal[Math.min(Math.max(hoverHour, 0), Math.max(cityDiurnal.length - 1, 0))];

  const confPrAll = conformal?.risk_aware_scheduling_48h?.pause_resume?.all_test_windows;
  const confPrVol = conformal?.risk_aware_scheduling_48h?.pause_resume?.high_uncertainty_top20pct_windows;
  const confCone: any[] = conformal?.sample_72h_conformal_cone ?? [];
  const activeConePt = confCone[Math.min(Math.max(hoverConeIdx, 0), Math.max(confCone.length - 1, 0))];
  const confRegimes = conformal?.regime_diagnostics_24h;

  const activeParetoRow =
    p48.find((r) => Math.abs(r.carbon_weight_alpha - selectedAlpha) < 0.01) ??
    p48.find((r) => r.carbon_weight_alpha === 0.7) ??
    p48[0];

  // Dynamic 10 MW Turkiye DC scaling for any clicked alpha on the Pareto frontier
  // Base 10 MW IT * PUE 1.25 * 8760h = 109,500 MWh/yr total, 60% flexible share
  const est10Mw = React.useMemo(() => {
    if (!activeParetoRow) return null;
    if (Math.abs(activeParetoRow.carbon_weight_alpha - 0.7) < 0.01 && dc10?.["balanced_alpha_0.7"]) {
      const b = dc10["balanced_alpha_0.7"];
      return {
        co2Tonnes: Math.round(b.saved_tonnes_co2_year),
        billMnTry: b.saved_bill_million_try_year,
        cbamEur: Math.round(b.eu_cbam_carbon_value_eur_year),
        trees: Math.round(b.equivalents.mature_trees_absorbed_year),
      };
    }
    if (Math.abs(activeParetoRow.carbon_weight_alpha - 0.6) < 0.01 && dc10?.["win_win_alpha_0.6"]) {
      const b = dc10["win_win_alpha_0.6"];
      return {
        co2Tonnes: Math.round(b.saved_tonnes_co2_year),
        billMnTry: b.saved_bill_million_try_year,
        cbamEur: Math.round(b.eu_cbam_carbon_value_eur_year),
        trees: Math.round(b.equivalents.mature_trees_absorbed_year),
      };
    }
    const flexMwh = 10 * 1.25 * 8760 * 0.6;
    const baseCo2T = flexMwh * 0.4343;
    const baseBillMnTry = (flexMwh * 2619.8) / 1e6;
    const co2T = Math.round(baseCo2T * (activeParetoRow.co2_savings_pct / 100));
    const billMn = baseBillMnTry * (activeParetoRow.cost_savings_pct / 100);
    return {
      co2Tonnes: co2T,
      billMnTry: billMn,
      cbamEur: Math.round(co2T * 80),
      trees: Math.round(co2T * 45.9),
    };
  }, [activeParetoRow, dc10]);

  const show = (id: Exclude<ChapterId, "all">) => chapter === "all" || chapter === id;

  const cityDisplayName: Record<CityKey, string> = {
    ankara: "Ankara",
    izmir: "İzmir",
    konya: "Konya",
  };
  const cityLocative: Record<CityKey, string> = {
    ankara: "Ankara'da",
    izmir: "İzmir'de",
    konya: "Konya'da",
  };

  return (
    <article className="mx-auto max-w-[1160px] pt-2 pb-16 text-[var(--ink)]">
      {/* Editorial Masthead */}
      <header className="pb-6">
        <p className="font-mono-num text-[11px] tracking-[0.14em] uppercase text-[var(--muted)]">
          EPİAŞ + OPEN-METEO · 2023–2025 · 26.304 SAAT · TÜRKİYE ŞEBEKESİ (TR)
        </p>
        <h1 className="mt-2 font-display text-2xl sm:text-[30px] font-semibold tracking-tight leading-tight text-[var(--ink)]">
          Deneysel Bulgular ve Doğrulama
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-[var(--muted)] leading-relaxed">
          Tüm ölçümler sızıntısız kronolojik test aralıklarında, gerçekçi meteoroloji tahminleri ve EPİAŞ PTF piyasa fiyatlarıyla üretildi. Grafiklerin üzerinde gezinerek saatlik değerleri veya şehir/ağırlık seçimlerini canlı inceleyebilirsiniz.
        </p>

        {/* Architectural Hairline Ledger Strip (Zero cards, zero decorative icons) */}
        <dl className="mt-6 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 border-y border-[var(--border)] divide-y sm:divide-y-0 sm:divide-x divide-[var(--border)]">
          {[
            {
              val: m1 ? `+${m1.average_difference_pct}%` : "+0.35%",
              lbl: "Electricity Maps farkı",
              note: m1 ? `r = ${m1.pearson_r} · 26.301s` : "r = 0.9987 · 26.301s",
            },
            {
              val: seas ? `%${Number(seas.walk_forward_4season_cv["24h"].four_season_mean.mape_pct).toFixed(2)}` : "%4.00",
              lbl: "4 mevsim ortalama MAPE",
              note: "8.760s walk-forward",
            },
            {
              val: "−%7.9 / −%12.4",
              lbl: "CO₂ ve PTF birlikte",
              note: "Pareto diz noktası (α=0.70)",
            },
            {
              val: ankNexus
                ? `${ankNexus.modern_nvl72_liquid_dry_cooler.water_eliminated_vs_evaporative_million_liters_yr} Mn L`
                : "37.56 Mn L",
              lbl: "10 MW yıllık su tasarrufu",
              note: "15 olimpik havuz · Net-0 Su",
            },
            {
              val: confPrAll ? `%${confPrAll.cqr_gated_zero_regret.zero_regret_rate_pct}` : "%97.02",
              lbl: "Sıfır-pişmanlık oranı",
              note: conformal ? `Online ACI %${conformal.aci_online_24h.empirical_coverage_pct.toFixed(1)}` : "Online ACI %88.9",
            },
          ].map((item, idx) => (
            <div key={item.lbl} className={cn("py-3.5", idx === 0 ? "pr-4" : "sm:px-4")}>
              <dt className="text-[11px] text-[var(--muted)]">{item.lbl}</dt>
              <dd className="mt-1 font-mono-num text-xl font-semibold tracking-tight text-[var(--ink)]">
                {item.val}
              </dd>
              <dd className="mt-0.5 font-mono-num text-[11px] text-[var(--muted)]">{item.note}</dd>
            </div>
          ))}
        </dl>
      </header>

      {/* Minimal Underline Chapter Filter Bar */}
      <nav
        aria-label="Araştırma bölümleri"
        className="sticky top-14 z-20 -mx-4 px-4 sm:mx-0 sm:px-0 bg-[var(--bg)]/95 backdrop-blur-sm border-b border-[var(--border)] flex flex-wrap items-center gap-x-6 gap-y-1"
      >
        {CHAPTERS.map((ch) => {
          const active = chapter === ch.id;
          return (
            <button
              key={ch.id}
              type="button"
              onClick={() => setChapter(ch.id)}
              className={cn(
                "relative py-3 text-xs font-medium whitespace-nowrap transition-colors cursor-pointer",
                active ? "text-[var(--ink)]" : "text-[var(--muted)] hover:text-[var(--ink)]"
              )}
            >
              {ch.num && (
                <span className="mr-1.5 font-mono-num text-[10px] text-[var(--muted)]">{ch.num}</span>
              )}
              {ch.label}
              {active && (
                <span className="absolute inset-x-0 bottom-0 h-[2px] bg-[var(--ink)]" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Editorial Research Chapters */}
      <div className="mt-10 space-y-16">
        {/* ===================================================================
            CHAPTER 01 — THERMAL & WATER NEXUS (INTERACTIVE CITY + HOUR HOVER)
           =================================================================== */}
        {show("thermal") && thermal && (
          <section aria-labelledby="ch-thermal" className="scroll-mt-28">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-5 border-b border-[var(--border)]">
              <div className="max-w-2xl">
                <p className="font-mono-num text-[11px] tracking-[0.1em] uppercase text-[var(--muted)]">
                  01 — ISIL &amp; SU NEXUS · CO₂ = IT × PUE(T) × CI(t)
                </p>
                <h2 id="ch-thermal" className="mt-1.5 font-display text-xl sm:text-2xl font-semibold tracking-tight leading-snug">
                  Yazın öğlen güneşi kovalamak {cityLocative[city]} su tüketimini{" "}
                  <span className="text-[var(--warn)]">
                    +%{Math.abs(citySummer?.grid_only?.water_savings_pct ?? 19).toFixed(1)}
                  </span>{" "}
                  artırıyor
                </h2>
                <p className="mt-1.5 text-sm text-[var(--muted)] leading-relaxed">
                  Sadece şebeke karbonunu izleyen zamanlayıcı, yaz öğle saatlerinde güneş enerjisi bol diye AI yükünü 34–38°C sıcağa yığar. Soğutma PUE&apos;sini ve buharlaşmalı suyu hesaba katan Isıl-Farkında zamanlama hem gerçek tesis karbonunu daha çok düşürür hem suyu korur.
                </p>
              </div>

              {/* Clean Segmented City Switcher */}
              <div className="inline-flex items-center border-b border-[var(--border)] self-start sm:self-end">
                {(["ankara", "izmir", "konya"] as const).map((ck) => (
                  <button
                    key={ck}
                    type="button"
                    onClick={() => setCity(ck)}
                    className={cn(
                      "px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer border-b-2 -mb-px",
                      city === ck
                        ? "border-[var(--ink)] text-[var(--ink)]"
                        : "border-transparent text-[var(--muted)] hover:text-[var(--ink)]"
                    )}
                  >
                    {cityDisplayName[ck]}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-6 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Left 8 cols: Large Interactive 24h Summer Paradox Chart */}
              <div className="lg:col-span-8">
                {/* Live Hover Readout Bar */}
                {activeDiurnalPt && (
                  <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 text-xs font-mono-num">
                    <span className="text-[var(--ink)] font-semibold">
                      {cityDisplayName[city]} Yaz · {String(activeDiurnalPt.hour).padStart(2, "0")}:00{" "}
                      <span className="font-normal text-[var(--muted)]">
                        ({activeDiurnalPt.temp_c.toFixed(1)}°C dış hava)
                      </span>
                    </span>
                    <div className="flex flex-wrap items-center gap-4 text-[11px]">
                      <span className="text-[var(--warn)]">
                        Evap {activeDiurnalPt.eff_ci_evap} g (PUE {activeDiurnalPt.pue_evap.toFixed(2)} · {activeDiurnalPt.wue_evap_l_kwh.toFixed(2)} L/kWh)
                      </span>
                      <span className="text-[var(--accent)]">
                        NVL72 {activeDiurnalPt.eff_ci_liq} g (PUE {activeDiurnalPt.pue_liq.toFixed(2)} · 0 L)
                      </span>
                      <span className="text-[var(--wind)]">Şebeke {activeDiurnalPt.grid_ci} g</span>
                    </div>
                  </div>
                )}

                {cityDiurnal.length > 0 && (
                  <div className="relative">
                    <svg
                      viewBox="0 0 640 250"
                      className="w-full h-auto select-none cursor-crosshair"
                      role="img"
                      aria-label={`${cityDisplayName[city]} yaz saatlik karbon ve soğutma PUE eğrisi`}
                      onMouseMove={(e) => {
                        const rect = e.currentTarget.getBoundingClientRect();
                        const relX = ((e.clientX - rect.left) / rect.width) * 640;
                        const padL = 44;
                        const plotW = 640 - padL - 18;
                        const hr = Math.round(((relX - padL) / plotW) * 23);
                        setHoverHour(Math.min(23, Math.max(0, hr)));
                      }}
                    >
                      {(() => {
                        const pad = { l: 44, r: 18, t: 26, b: 28 };
                        const w = 640 - pad.l - pad.r;
                        const h = 250 - pad.t - pad.b;
                        const allV = cityDiurnal.flatMap((r) => [r.grid_ci, r.eff_ci_evap, r.eff_ci_liq]);
                        const minV = Math.floor((Math.min(...allV) - 20) / 50) * 50;
                        const maxV = Math.ceil((Math.max(...allV) + 20) / 50) * 50;
                        const xMap = (hr: number) => pad.l + (hr / 23) * w;
                        const yMap = (v: number) => pad.t + h - ((v - minV) / Math.max(maxV - minV, 1)) * h;

                        const gridPath = cityDiurnal
                          .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.hour).toFixed(1)},${yMap(r.grid_ci).toFixed(1)}`)
                          .join(" ");
                        const effPath = cityDiurnal
                          .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.hour).toFixed(1)},${yMap(r.eff_ci_evap).toFixed(1)}`)
                          .join(" ");
                        const liqPath = cityDiurnal
                          .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.hour).toFixed(1)},${yMap(r.eff_ci_liq).toFixed(1)}`)
                          .join(" ");

                        const ticks = [];
                        for (let v = minV + 50; v <= maxV; v += 50) {
                          if (v % 100 === 0) ticks.push(v);
                        }

                        return (
                          <>
                            {/* Midday Heat Penalty Window (12-16h) */}
                            <rect
                              x={xMap(12)}
                              y={pad.t}
                              width={xMap(16) - xMap(12)}
                              height={h}
                              fill="var(--solar)"
                              opacity="0.1"
                            />
                            <text
                              x={(xMap(12) + xMap(16)) / 2}
                              y={pad.t + h - 8}
                              textAnchor="middle"
                              fontSize="9.5"
                              fontWeight="600"
                              fill="var(--solar)"
                              className="font-mono-num"
                            >
                              ÖĞLE ISI CEZASI (12–16s)
                            </text>

                            {/* Horizontal hairline grid */}
                            {ticks.map((v) => (
                              <g key={v}>
                                <line
                                  x1={pad.l}
                                  y1={yMap(v)}
                                  x2={640 - pad.r}
                                  y2={yMap(v)}
                                  stroke="var(--border)"
                                  strokeWidth="1"
                                  strokeDasharray="2 3"
                                />
                                <text
                                  x={pad.l - 8}
                                  y={yMap(v) + 3.5}
                                  textAnchor="end"
                                  fontSize="10"
                                  fill="var(--muted)"
                                  className="font-mono-num"
                                >
                                  {v}
                                </text>
                              </g>
                            ))}

                            {/* Data lines */}
                            <path d={effPath} fill="none" stroke="var(--warn)" strokeWidth="2.4" />
                            <path d={liqPath} fill="none" stroke="var(--accent)" strokeWidth="2.1" strokeDasharray="5 3" />
                            <path d={gridPath} fill="none" stroke="var(--wind)" strokeWidth="2.1" />

                            {/* Interactive Hover Crosshair */}
                            {activeDiurnalPt && (
                              <g>
                                <line
                                  x1={xMap(activeDiurnalPt.hour)}
                                  y1={pad.t}
                                  x2={xMap(activeDiurnalPt.hour)}
                                  y2={pad.t + h}
                                  stroke="var(--ink)"
                                  strokeWidth="1"
                                  strokeDasharray="3 3"
                                  opacity="0.55"
                                />
                                <circle cx={xMap(activeDiurnalPt.hour)} cy={yMap(activeDiurnalPt.eff_ci_evap)} r="4" fill="var(--warn)" stroke="var(--bg)" strokeWidth="1.5" />
                                <circle cx={xMap(activeDiurnalPt.hour)} cy={yMap(activeDiurnalPt.eff_ci_liq)} r="3.8" fill="var(--accent)" stroke="var(--bg)" strokeWidth="1.5" />
                                <circle cx={xMap(activeDiurnalPt.hour)} cy={yMap(activeDiurnalPt.grid_ci)} r="3.8" fill="var(--wind)" stroke="var(--bg)" strokeWidth="1.5" />
                              </g>
                            )}

                            {/* X-axis ticks */}
                            {[0, 3, 6, 9, 12, 15, 18, 21, 23].map((hr) => (
                              <text
                                key={hr}
                                x={xMap(hr)}
                                y={244}
                                textAnchor="middle"
                                fontSize="10"
                                fill="var(--muted)"
                                className="font-mono-num"
                              >
                                {String(hr).padStart(2, "0")}:00
                              </text>
                            ))}

                            {/* Top Legend (dedicated lane, zero overlap) */}
                            <g className="font-mono-num" fontSize="10">
                              <line x1={pad.l} y1={11} x2={pad.l + 18} y2={11} stroke="var(--warn)" strokeWidth="2.4" />
                              <text x={pad.l + 24} y={14.5} fill="var(--ink)">Geleneksel Kule (PUE×CI)</text>
                              <line x1={pad.l + 188} y1={11} x2={pad.l + 206} y2={11} stroke="var(--accent)" strokeWidth="2.1" strokeDasharray="5 3" />
                              <text x={pad.l + 212} y={14.5} fill="var(--ink)">NVL72 Kapalı Devre</text>
                              <line x1={pad.l + 350} y1={11} x2={pad.l + 368} y2={11} stroke="var(--wind)" strokeWidth="2.1" />
                              <text x={pad.l + 374} y={14.5} fill="var(--ink)">Sadece Şebeke CI</text>
                            </g>
                          </>
                        );
                      })()}
                    </svg>
                    <p className="mt-1 text-[11px] text-[var(--muted)]">
                      Saatlik değerleri incelemek için grafiğin üzerinde gezinin (Haziran–Ağustos 2025 ortalaması, gCO₂eq / IT kWh).
                    </p>
                  </div>
                )}
              </div>

              {/* Right 4 cols: Editorial Takeaways + Clean Hairline 3-City Table */}
              <div className="lg:col-span-4 space-y-5">
                {citySummer && (
                  <div className="space-y-4 border-l-2 border-[var(--border)] pl-4">
                    <div>
                      <div className="text-[11px] text-[var(--muted)]">Gerçek tesis CO₂ tasarrufu ({cityDisplayName[city]} · Yaz)</div>
                      <div className="mt-0.5 font-mono-num text-lg font-semibold">
                        <span className="text-[var(--muted)] line-through decoration-[var(--muted)]/60 mr-2">
                          −%{citySummer.grid_only.facility_co2_savings_pct.toFixed(2)}
                        </span>
                        <span className="text-[var(--accent)]">
                          −%{citySummer.thermal_aware.facility_co2_savings_pct.toFixed(2)}
                        </span>
                      </div>
                      <div className="text-[11px] text-[var(--muted)]">
                        Yaz işlerinin %{citySummer.thermal_over_grid_only.jobs_re_scheduled_pct}&apos;i serin saatlere kaydırıldı
                      </div>
                    </div>

                    <div>
                      <div className="text-[11px] text-[var(--muted)]">Buharlaşmalı su farkı (Isıl vs. Saf Şebeke)</div>
                      <div className="mt-0.5 font-mono-num text-lg font-semibold text-[var(--wind)]">
                        −%{citySummer.thermal_over_grid_only.extra_water_reduction_pct.toFixed(1)} daha az su
                      </div>
                      <div className="text-[11px] text-[var(--muted)]">
                        Ortalama çalışma sıcaklığı {citySummer.thermal_over_grid_only.temp_drop_vs_grid_only_c.toFixed(1)}°C düştü
                      </div>
                    </div>

                    {ankNexus && (
                      <div className="pt-3 border-t border-[var(--border)]">
                        <div className="text-[11px] text-[var(--muted)]">10 MW Ankara · NVL72 Kapalı Devre Etkisi</div>
                        <div className="mt-0.5 font-mono-num text-base font-semibold text-[var(--ink)]">
                          {ankNexus.legacy_air_evaporative.baseline_water_million_liters_yr} Mn L/yıl → 0 L
                        </div>
                        <div className="text-[11px] text-[var(--muted)]">
                          {ankNexus.modern_nvl72_liquid_dry_cooler.olympic_pools_saved_yr} olimpik havuz/yıl su +{" "}
                          {Math.round(ankNexus.modern_nvl72_liquid_dry_cooler.combined_hardware_plus_ai_co2_saved_tonnes_yr).toLocaleString("tr-TR")} tCO₂/yıl
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Minimal Hairline 3-City Summary */}
                <table className="w-full text-xs border-collapse font-mono-num">
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[var(--muted)] font-sans text-[11px]">
                      <th className="text-left py-2 font-medium">Şehir (Yaz)</th>
                      <th className="text-right py-2 font-medium">Isıl CO₂</th>
                      <th className="text-right py-2 font-medium">Saf Su</th>
                      <th className="text-right py-2 font-medium">Su Kazancı</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]/70">
                    {(["ankara", "izmir", "konya"] as const).map((ck) => {
                      const s = thermal.cities?.[ck]?.air_evaporative?.summer_jja;
                      if (!s) return null;
                      const active = ck === city;
                      return (
                        <tr
                          key={ck}
                          onClick={() => setCity(ck)}
                          className={cn(
                            "cursor-pointer transition-colors hover:bg-[var(--surface-subtle)]/60",
                            active && "font-semibold"
                          )}
                        >
                          <td className="py-2 font-sans text-[var(--ink)]">
                            {active ? "→ " : ""}
                            {cityDisplayName[ck]}
                          </td>
                          <td className="py-2 text-right text-[var(--accent)]">
                            −%{s.thermal_aware.facility_co2_savings_pct.toFixed(1)}
                          </td>
                          <td className="py-2 text-right text-[var(--warn)]">
                            +%{Math.abs(s.grid_only.water_savings_pct).toFixed(1)}
                          </td>
                          <td className="py-2 text-right text-[var(--wind)]">
                            −%{s.thermal_over_grid_only.extra_water_reduction_pct.toFixed(1)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {/* ===================================================================
            CHAPTER 02 — CONFORMAL PREDICTION & ZERO-REGRET RELIABILITY
           =================================================================== */}
        {show("conformal") && conformal && (
          <section aria-labelledby="ch-conformal" className="scroll-mt-28 pt-10 border-t border-[var(--border)]">
            <div className="max-w-3xl pb-5 border-b border-[var(--border)]">
              <p className="font-mono-num text-[11px] tracking-[0.1em] uppercase text-[var(--muted)]">
                02 — BELİRSİZLİK &amp; RİSK · SPLIT CQR + ONLINE ACI (GIBBS &amp; CANDÈS)
              </p>
              <h2 id="ch-conformal" className="mt-1.5 font-display text-xl sm:text-2xl font-semibold tracking-tight leading-snug">
                Tahmin yanıldığında bile kararların{" "}
                <span className="text-[var(--accent)]">
                  %{confPrAll?.cqr_gated_zero_regret?.zero_regret_rate_pct ?? "97.02"}
                </span>
                &apos;si zarara sokmuyor
              </h2>
              <p className="mt-1.5 text-sm text-[var(--muted)] leading-relaxed">
                Gerçekçi hava tahminleri üzerinde mevsim geçişinde statik CQR kapsaması %{conformal.coverage_by_horizon["All 1-72h"].cqr_90_coverage_pct}&apos;e gerilerken, Online Adaptive Conformal Inference (ACI) 24 saatlik nedensel geri bildirimle kapsamayı{" "}
                <strong className="font-medium text-[var(--ink)]">%{conformal.aci_online_24h.empirical_coverage_pct}</strong> bandında tutar. CQR-Gated koruma, en oynak %20 pencerede en kötü durum kaybını (P99) %78 azaltır.
              </p>
            </div>

            <div className="mt-6 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Left 8 cols: Interactive 72h Conformal Uncertainty Cone */}
              <div className="lg:col-span-8">
                {activeConePt && (
                  <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 text-xs font-mono-num">
                    <span className="font-semibold text-[var(--ink)]">
                      Ufuk +{activeConePt.hour} saat
                    </span>
                    <div className="flex flex-wrap items-center gap-4 text-[11px]">
                      <span className="text-[var(--ink)]">Gerçek EPİAŞ {activeConePt.actual} g</span>
                      <span className="text-[var(--wind)]">P50 {activeConePt.p50} g</span>
                      <span className="text-[var(--muted)]">
                        CQR %90 [{activeConePt.cqr90_lo}–{activeConePt.cqr90_hi} g]
                      </span>
                      <span
                        className={
                          activeConePt.actual >= activeConePt.cqr90_lo &&
                          activeConePt.actual <= activeConePt.cqr90_hi
                            ? "text-[var(--accent)]"
                            : "text-[var(--warn)]"
                        }
                      >
                        {activeConePt.actual >= activeConePt.cqr90_lo &&
                        activeConePt.actual <= activeConePt.cqr90_hi
                          ? "Bant içinde"
                          : "Bant dışı"}
                      </span>
                    </div>
                  </div>
                )}

                {confCone.length > 0 && (
                  <div>
                    <svg
                      viewBox="0 0 640 245"
                      className="w-full h-auto select-none cursor-crosshair"
                      role="img"
                      aria-label="72 saatlik kalibreli conformal tahmin belirsizlik konisi"
                      onMouseMove={(e) => {
                        const rect = e.currentTarget.getBoundingClientRect();
                        const relX = ((e.clientX - rect.left) / rect.width) * 640;
                        const padL = 44;
                        const plotW = 640 - padL - 18;
                        const idx = Math.round(((relX - padL) / plotW) * (confCone.length - 1));
                        setHoverConeIdx(Math.min(confCone.length - 1, Math.max(0, idx)));
                      }}
                    >
                      {(() => {
                        const pad = { l: 44, r: 18, t: 26, b: 28 };
                        const w = 640 - pad.l - pad.r;
                        const h = 245 - pad.t - pad.b;
                        const vals = confCone.flatMap((r) => [r.cqr90_lo, r.cqr90_hi, r.actual]);
                        const minV = Math.floor((Math.min(...vals) - 10) / 25) * 25;
                        const maxV = Math.ceil((Math.max(...vals) + 10) / 25) * 25;
                        const xMap = (hr: number) => pad.l + ((hr - 1) / Math.max(confCone.length - 1, 1)) * w;
                        const yMap = (v: number) => pad.t + h - ((v - minV) / Math.max(maxV - minV, 1)) * h;

                        const poly90 =
                          confCone.map((r) => `${xMap(r.hour).toFixed(1)},${yMap(r.cqr90_hi).toFixed(1)}`).join(" ") +
                          " " +
                          [...confCone]
                            .reverse()
                            .map((r) => `${xMap(r.hour).toFixed(1)},${yMap(r.cqr90_lo).toFixed(1)}`)
                            .join(" ");
                        const poly80 =
                          confCone.map((r) => `${xMap(r.hour).toFixed(1)},${yMap(r.cqr80_hi).toFixed(1)}`).join(" ") +
                          " " +
                          [...confCone]
                            .reverse()
                            .map((r) => `${xMap(r.hour).toFixed(1)},${yMap(r.cqr80_lo).toFixed(1)}`)
                            .join(" ");
                        const p50Path = confCone
                          .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.hour).toFixed(1)},${yMap(r.p50).toFixed(1)}`)
                          .join(" ");
                        const actPath = confCone
                          .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.hour).toFixed(1)},${yMap(r.actual).toFixed(1)}`)
                          .join(" ");

                        const yTicks = [minV + (maxV - minV) * 0.25, (minV + maxV) / 2, minV + (maxV - minV) * 0.75];

                        return (
                          <>
                            {yTicks.map((v) => (
                              <g key={v}>
                                <line x1={pad.l} y1={yMap(v)} x2={640 - pad.r} y2={yMap(v)} stroke="var(--border)" strokeDasharray="2 3" />
                                <text x={pad.l - 8} y={yMap(v) + 3.5} textAnchor="end" fontSize="10" fill="var(--muted)" className="font-mono-num">
                                  {Math.round(v)}
                                </text>
                              </g>
                            ))}
                            <polygon points={poly90} fill="var(--wind)" opacity="0.12" />
                            <polygon points={poly80} fill="var(--wind)" opacity="0.20" />
                            <path d={p50Path} fill="none" stroke="var(--wind)" strokeWidth="2.2" />
                            <path d={actPath} fill="none" stroke="var(--ink)" strokeWidth="1.7" strokeDasharray="4 2.5" />

                            {activeConePt && (
                              <g>
                                <line
                                  x1={xMap(activeConePt.hour)}
                                  y1={pad.t}
                                  x2={xMap(activeConePt.hour)}
                                  y2={pad.t + h}
                                  stroke="var(--ink)"
                                  strokeWidth="1"
                                  strokeDasharray="3 3"
                                  opacity="0.5"
                                />
                                <circle cx={xMap(activeConePt.hour)} cy={yMap(activeConePt.p50)} r="3.8" fill="var(--wind)" stroke="var(--bg)" strokeWidth="1.5" />
                                <circle cx={xMap(activeConePt.hour)} cy={yMap(activeConePt.actual)} r="3.8" fill="var(--ink)" stroke="var(--bg)" strokeWidth="1.5" />
                              </g>
                            )}

                            {[1, 12, 24, 36, 48, 60, 72].map((hr) => (
                              <text key={hr} x={xMap(hr)} y={239} textAnchor="middle" fontSize="10" fill="var(--muted)" className="font-mono-num">
                                +{hr}s
                              </text>
                            ))}

                            <g className="font-mono-num" fontSize="10">
                              <rect x={pad.l} y={6} width="14" height="8" fill="var(--wind)" opacity="0.25" />
                              <text x={pad.l + 20} y={13.5} fill="var(--ink)">CQR %90 / %80 Güven Bandı</text>
                              <line x1={pad.l + 195} y1={10} x2={pad.l + 213} y2={10} stroke="var(--wind)" strokeWidth="2.2" />
                              <text x={pad.l + 219} y={13.5} fill="var(--ink)">Ensemble P50</text>
                              <line x1={pad.l + 322} y1={10} x2={pad.l + 340} y2={10} stroke="var(--ink)" strokeWidth="1.7" strokeDasharray="4 2.5" />
                              <text x={pad.l + 346} y={13.5} fill="var(--ink)">Gerçek EPİAŞ CI</text>
                            </g>
                          </>
                        );
                      })()}
                    </svg>
                    <p className="mt-1 text-[11px] text-[var(--muted)]">
                      Kronolojik kalibrasyon (72s embargo · 2.615 görülmemiş test penceresi · Historical Forecast).
                    </p>
                  </div>
                )}

                {/* Regime-Wise Online ACI Coverage Strip */}
                {confRegimes && (
                  <div className="mt-5 pt-4 border-t border-[var(--border)] grid grid-cols-2 sm:grid-cols-4 gap-4 font-mono-num">
                    {[
                      ["Normal İş Günleri", confRegimes["Normal Workdays"]],
                      ["Hafta Sonu", confRegimes["Weekends"]],
                      ["Sert Rüzgâr Rampası", confRegimes["High Wind Ramps (Top 15%)"]],
                      ["29 Ekim Tatili", confRegimes["Public Holidays (29 Ekim)"]],
                    ].map(([lbl, obj]: any) =>
                      obj ? (
                        <div key={lbl}>
                          <div className="text-[11px] font-sans text-[var(--muted)]">{lbl}</div>
                          <div className="mt-0.5 text-base font-semibold text-[var(--ink)]">
                            %{obj.aci_90_coverage_pct.toFixed(1)}
                            <span className="ml-1.5 text-[11px] font-normal text-[var(--muted)]">
                              (statik %{obj.cqr_90_coverage_pct.toFixed(1)})
                            </span>
                          </div>
                        </div>
                      ) : null
                    )}
                  </div>
                )}
              </div>

              {/* Right 4 cols: Policy Reliability Comparison */}
              <div className="lg:col-span-4 space-y-5">
                {confPrVol && (
                  <div className="border-l-2 border-[var(--accent)] pl-4 space-y-3">
                    <div>
                      <div className="text-[11px] text-[var(--muted)]">En belirsiz %20 pencerede en kötü kayıp (P99)</div>
                      <div className="mt-0.5 font-mono-num text-lg font-semibold">
                        <span className="text-[var(--muted)] line-through mr-2">
                          {confPrVol.point_p50.p99_worst_case_savings_pct.toFixed(2)}%
                        </span>
                        <span className="text-[var(--accent)]">
                          {confPrVol.cqr_gated_zero_regret.p99_worst_case_savings_pct.toFixed(2)}%
                        </span>
                      </div>
                      <div className="text-[11px] text-[var(--muted)]">
                        Ciddi pişmanlık (&gt;%2) oranı yarıya indi (%{confPrVol.point_p50.severe_regret_gt2pct_rate_pct} → %{confPrVol.cqr_gated_zero_regret.severe_regret_gt2pct_rate_pct})
                      </div>
                    </div>
                  </div>
                )}

                {confPrAll && (
                  <table className="w-full text-xs border-collapse font-mono-num">
                    <thead>
                      <tr className="border-b border-[var(--border)] text-[var(--muted)] font-sans text-[11px]">
                        <th className="text-left py-2 font-medium">Karar Kuralı</th>
                        <th className="text-right py-2 font-medium">CO₂</th>
                        <th className="text-right py-2 font-medium">Sıfır-Pişm.</th>
                        <th className="text-right py-2 font-medium">P99</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]/70">
                      {[
                        ["Nokta Tahmin (P50)", "point_p50", false],
                        ["CQR-Dengeli", "cqr_balanced", false],
                        ["CQR-U90 Üst Sınır", "cqr_u90_conservative", false],
                        ["CQR-Gated Korumalı", "cqr_gated_zero_regret", true],
                      ].map(([lbl, key, hl]: any) => {
                        const a = confPrAll[key];
                        const v = confPrVol?.[key];
                        return (
                          <tr key={key} className={cn(hl && "font-semibold")}>
                            <td className={cn("py-2 font-sans text-[var(--ink)]", hl && "border-l-2 border-[var(--accent)] pl-2")}>
                              {lbl}
                            </td>
                            <td className="py-2 text-right text-[var(--accent)]">−%{a.mean_realized_savings_pct.toFixed(2)}</td>
                            <td className="py-2 text-right text-[var(--ink)]">%{a.zero_regret_rate_pct.toFixed(2)}</td>
                            <td className="py-2 text-right text-[var(--muted)]">
                              {(v ? v.p99_worst_case_savings_pct : a.p99_worst_case_savings_pct).toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </section>
        )}

        {/* ===================================================================
            CHAPTER 03 — CARBON + EPİAŞ PTF PARETO & 10 MW TURKIYE DC ROI
           =================================================================== */}
        {show("pareto") && pareto && (
          <section aria-labelledby="ch-pareto" className="scroll-mt-28 pt-10 border-t border-[var(--border)]">
            <div className="max-w-3xl pb-5 border-b border-[var(--border)]">
              <p className="font-mono-num text-[11px] tracking-[0.1em] uppercase text-[var(--muted)]">
                03 — ÇİFT AMAÇLI OPTİMİZASYON · 2025 EPİAŞ PTF + AB SKDM (CBAM)
              </p>
              <h2 id="ch-pareto" className="mt-1.5 font-display text-xl sm:text-2xl font-semibold tracking-tight leading-snug">
                Sadece karbona bakmak faturayı %10,5 büyütüyor —{" "}
                <span className="text-[var(--accent)]">α = 0.70</span> ikisini birlikte düşürüyor
              </h2>
              <p className="mt-1.5 text-sm text-[var(--muted)] leading-relaxed">
                Eğri üzerindeki herhangi bir ağırlık noktasına (α) tıklayarak hem gerçekleşen karbon-maliyet ödünleşimini hem de 10 MW&apos;lık bir Türkiye AI veri merkezindeki yıllık finansal etkiyi canlı görün.
              </p>
            </div>

            <div className="mt-6 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Left 7 cols: Clickable Pareto Frontier SVG */}
              <div className="lg:col-span-7">
                {p48.length > 0 && (
                  <svg viewBox="0 0 580 245" className="w-full h-auto select-none" role="img" aria-label="Tıklanabilir Karbon ve PTF Pareto eğrisi">
                    {(() => {
                      const pad = { l: 46, r: 24, t: 18, b: 34 };
                      const w = 580 - pad.l - pad.r;
                      const h = 245 - pad.t - pad.b;
                      const xMap = (v: number) => pad.l + ((v - -3.5) / 15) * w;
                      const yMap = (v: number) => pad.t + h - ((v - -14) / 48) * h;
                      const pathD = p48
                        .map((r, i) => `${i === 0 ? "M" : "L"}${xMap(r.co2_savings_pct).toFixed(1)},${yMap(r.cost_savings_pct).toFixed(1)}`)
                        .join(" ");
                      return (
                        <>
                          {/* Win-Win Quadrant */}
                          <rect
                            x={xMap(0)}
                            y={pad.t}
                            width={580 - pad.r - xMap(0)}
                            height={yMap(0) - pad.t}
                            fill="var(--accent)"
                            opacity="0.06"
                          />
                          <text x={580 - pad.r - 8} y={pad.t + 14} textAnchor="end" fontSize="9.5" fontWeight="600" fill="var(--accent)" className="font-mono-num">
                            KAZAN-KAZAN BÖLGESİ (CO₂ ↓ &amp; FATURA ↓)
                          </text>

                          {/* Zero reference axes */}
                          <line x1={pad.l} y1={yMap(0)} x2={580 - pad.r} y2={yMap(0)} stroke="var(--muted)" strokeDasharray="3 3" strokeWidth="1" />
                          <line x1={xMap(0)} y1={pad.t} x2={xMap(0)} y2={245 - pad.b} stroke="var(--muted)" strokeDasharray="3 3" strokeWidth="1" />

                          {/* Y & X axis ticks */}
                          {[-10, 0, 10, 20, 30].map((v) => (
                            <text key={v} x={pad.l - 8} y={yMap(v) + 3.5} textAnchor="end" fontSize="9.5" fill="var(--muted)" className="font-mono-num">
                              {v > 0 ? `+${v}%` : `${v}%`}
                            </text>
                          ))}
                          {[-2, 0, 4, 8, 10].map((v) => (
                            <text key={v} x={xMap(v)} y={245 - pad.b + 14} textAnchor="middle" fontSize="9.5" fill="var(--muted)" className="font-mono-num">
                              {v > 0 ? `+${v}%` : `${v}%`}
                            </text>
                          ))}

                          <path d={pathD} fill="none" stroke="var(--ink)" strokeWidth="2" opacity="0.75" />

                          {p48.map((r) => {
                            const cx = xMap(r.co2_savings_pct);
                            const cy = yMap(r.cost_savings_pct);
                            const isSel = Math.abs(r.carbon_weight_alpha - (activeParetoRow?.carbon_weight_alpha ?? 0.7)) < 0.01;
                            const isTrap = r.carbon_weight_alpha === 1.0 || r.carbon_weight_alpha === 0.0;
                            return (
                              <g
                                key={r.carbon_weight_alpha}
                                onClick={() => setSelectedAlpha(r.carbon_weight_alpha)}
                                className="cursor-pointer"
                              >
                                <circle cx={cx} cy={cy} r={14} fill="transparent" />
                                {isSel && (
                                  <circle cx={cx} cy={cy} r={9.5} fill="none" stroke="var(--accent)" strokeWidth="1.5" opacity="0.75" />
                                )}
                                <circle
                                  cx={cx}
                                  cy={cy}
                                  r={isSel ? 5.5 : 4}
                                  fill={isSel ? "var(--accent)" : isTrap ? "var(--warn)" : "var(--ink)"}
                                  stroke="var(--bg)"
                                  strokeWidth="1.5"
                                />
                                {(isSel || isTrap || r.carbon_weight_alpha === 0.6 || r.carbon_weight_alpha === 0.7) && (
                                  <text
                                    x={r.carbon_weight_alpha === 1.0 ? cx - 14 : cx + 12}
                                    y={r.carbon_weight_alpha === 1.0 ? cy + 3.5 : cy - 7}
                                    textAnchor={r.carbon_weight_alpha === 1.0 ? "end" : "start"}
                                    fontSize="9.5"
                                    fontWeight={isSel ? "700" : "500"}
                                    fill={isSel ? "var(--accent)" : isTrap ? "var(--warn)" : "var(--muted)"}
                                    className="font-mono-num"
                                  >
                                    α={r.carbon_weight_alpha.toFixed(1)}
                                  </text>
                                )}
                              </g>
                            );
                          })}

                          <text x={pad.l + w / 2} y={241} textAnchor="middle" fontSize="10" fill="var(--muted)" className="font-mono-num">
                            Gerçekleşen CO₂ Tasarrufu (%)
                          </text>
                          <text x={12} y={pad.t + h / 2} textAnchor="middle" fontSize="10" fill="var(--muted)" transform={`rotate(-90, 12, ${pad.t + h / 2})`} className="font-mono-num">
                            Fatura Tasarrufu (%)
                          </text>
                        </>
                      );
                    })()}
                  </svg>
                )}

                {/* Quick Alpha Selector Buttons */}
                <div className="mt-2 flex flex-wrap items-center gap-1.5 font-mono-num text-[11px]">
                  <span className="text-[var(--muted)] font-sans mr-1">Nokta seç:</span>
                  {p48.map((r) => {
                    const isSel = Math.abs(r.carbon_weight_alpha - (activeParetoRow?.carbon_weight_alpha ?? 0.7)) < 0.01;
                    return (
                      <button
                        key={r.carbon_weight_alpha}
                        type="button"
                        onClick={() => setSelectedAlpha(r.carbon_weight_alpha)}
                        className={cn(
                          "px-2 py-0.5 rounded border transition-colors cursor-pointer",
                          isSel
                            ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]"
                            : "border-[var(--border)] text-[var(--muted)] hover:text-[var(--ink)]"
                        )}
                      >
                        α={r.carbon_weight_alpha.toFixed(2)}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Right 5 cols: Live 10 MW Turkiye DC Financial & Carbon Impact for Selected Alpha */}
              <div className="lg:col-span-5 space-y-5">
                {activeParetoRow && est10Mw && (
                  <div className="border-l-2 border-[var(--ink)] pl-4 space-y-4">
                    <div>
                      <div className="font-mono-num text-[11px] tracking-wider text-[var(--muted)]">
                        <span className="uppercase">Seçili Strateji</span> · α = {activeParetoRow.carbon_weight_alpha.toFixed(2)}
                      </div>
                      <div className="mt-0.5 font-display text-base font-semibold text-[var(--ink)]">
                        {activeParetoRow.carbon_weight_alpha === 0
                          ? "Sadece Maliyet (PTF) — Kömür Tuzağı"
                          : activeParetoRow.carbon_weight_alpha === 1
                            ? "Sadece Karbon (CI) — Fatura Tuzağı"
                            : activeParetoRow.carbon_weight_alpha === 0.7
                              ? "Önerilen Dengeli Diz Noktası (70/30)"
                              : activeParetoRow.carbon_weight_alpha === 0.6
                                ? "Kazan-Kazan Dengesi (60/40)"
                                : activeParetoRow.label}
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4 font-mono-num">
                      <div>
                        <div className="text-[11px] font-sans text-[var(--muted)]">CO₂ Değişimi</div>
                        <div className={cn("text-xl font-semibold", activeParetoRow.co2_savings_pct >= 0 ? "text-[var(--accent)]" : "text-[var(--warn)]")}>
                          {activeParetoRow.co2_savings_pct >= 0
                            ? `−%${activeParetoRow.co2_savings_pct.toFixed(2)}`
                            : `+%${Math.abs(activeParetoRow.co2_savings_pct).toFixed(2)}`}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] font-sans text-[var(--muted)]">EPİAŞ PTF Fatura</div>
                        <div className={cn("text-xl font-semibold", activeParetoRow.cost_savings_pct >= 0 ? "text-[var(--accent)]" : "text-[var(--warn)]")}>
                          {activeParetoRow.cost_savings_pct >= 0
                            ? `−%${activeParetoRow.cost_savings_pct.toFixed(2)}`
                            : `+%${Math.abs(activeParetoRow.cost_savings_pct).toFixed(2)}`}
                        </div>
                      </div>
                    </div>

                    <div className="pt-3 border-t border-[var(--border)] space-y-2 text-xs">
                      <div className="text-[11px] text-[var(--muted)]">10 MW Türkiye AI Veri Merkezi (%60 esnek portföy · yıllık)</div>
                      <div className="flex justify-between font-mono-num">
                        <span className="font-sans text-[var(--muted)]">Yıllık CO₂ etkisi</span>
                        <span className={cn("font-semibold", est10Mw.co2Tonnes >= 0 ? "text-[var(--accent)]" : "text-[var(--warn)]")}>
                          {est10Mw.co2Tonnes >= 0 ? `−${est10Mw.co2Tonnes.toLocaleString("tr-TR")}` : `+${Math.abs(est10Mw.co2Tonnes).toLocaleString("tr-TR")}`} ton/yıl
                        </span>
                      </div>
                      <div className="flex justify-between font-mono-num">
                        <span className="font-sans text-[var(--muted)]">Yıllık elektrik faturası</span>
                        <span className={cn("font-semibold", est10Mw.billMnTry >= 0 ? "text-[var(--solar)]" : "text-[var(--warn)]")}>
                          {est10Mw.billMnTry >= 0 ? `−${est10Mw.billMnTry.toFixed(2)}` : `+${Math.abs(est10Mw.billMnTry).toFixed(2)}`} Mn TL/yıl
                        </span>
                      </div>
                      <div className="flex justify-between font-mono-num">
                        <span className="font-sans text-[var(--muted)]">AB SKDM (CBAM) karşılığı</span>
                        <span className="font-semibold text-[var(--ink)]">
                          €{est10Mw.cbamEur.toLocaleString("tr-TR")}/yıl
                        </span>
                      </div>
                      <div className="flex justify-between font-mono-num">
                        <span className="font-sans text-[var(--muted)]">Ortalama iş beklemesi</span>
                        <span className="text-[var(--muted)]">{activeParetoRow.mean_wait_hours} saat</span>
                      </div>
                    </div>
                  </div>
                )}

                {nat && (
                  <p className="text-xs text-[var(--muted)] leading-relaxed pt-2 border-t border-[var(--border)]">
                    <strong className="font-medium text-[var(--ink)]">500 MW Türkiye 2030 ölçeği (α=0.60):</strong>{" "}
                    Yılda{" "}
                    <span className="font-mono-num text-[var(--ink)]">
                      {(nat.turkiye_2030_500mw.saved_tonnes_co2_year / 1000).toFixed(1)} bin ton CO₂
                    </span>{" "}
                    ve{" "}
                    <span className="font-mono-num text-[var(--ink)]">
                      €{(nat.turkiye_2030_500mw.total_economic_value_eur_year_with_cbam / 1e6).toFixed(2)}M
                    </span>{" "}
                    toplam ekonomik değer.
                  </p>
                )}
              </div>
            </div>
          </section>
        )}

        {/* ===================================================================
            CHAPTER 04 — 4-SEASON CV, MARGINAL EMISSIONS, MAP & SHAP
           =================================================================== */}
        {show("grid") && (
          <section aria-labelledby="ch-grid" className="scroll-mt-28 pt-10 border-t border-[var(--border)] space-y-10">
            <div className="max-w-3xl pb-5 border-b border-[var(--border)]">
              <p className="font-mono-num text-[11px] tracking-[0.1em] uppercase text-[var(--muted)]">
                04 — MODEL GENELLEMESİ, MARJİNAL EMİSYON (MEF) &amp; ŞEBEKE FİZİĞİ
              </p>
              <h2 id="ch-grid" className="mt-1.5 font-display text-xl sm:text-2xl font-semibold tracking-tight leading-snug">
                4 mevsimin tamamında %4,00 ortalama hata — ek yükü hidro (%47) ve doğalgaz (%37) karşılıyor
              </h2>
              <p className="mt-1.5 text-sm text-[var(--muted)] leading-relaxed">
                Kömür santralleri büyük ölçüde baz yük (%9) çalıştığı için Türkiye&apos;de saatlik yük kaydırmanın gerçek marjinal emisyon faktörü (MEF){" "}
                <strong className="font-medium text-[var(--ink)]">{mef?.overall?.mef_net_load_gco2_kwh ?? "268.9"} gCO₂eq/kWh</strong> düzeyindedir (R² = {mef?.overall?.mef_net_load_r2 ?? "0.682"}).
              </p>
            </div>

            {/* Row A: 4-Season CV & Slices (Left) + MEF & Historical Forecast Model Table (Right) */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              <div className="lg:col-span-6 space-y-6">
                {folds24 && (
                  <div>
                    <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider mb-3">
                      4 Mevsim Walk-Forward CV (2025 · 24s MAPE)
                    </h3>
                    <div className="grid grid-cols-4 border-y border-[var(--border)] divide-x divide-[var(--border)] font-mono-num">
                      {(["Winter", "Spring", "Summer", "Autumn"] as const).map((s, idx) => {
                        const trName = { Winter: "Kış", Spring: "İlkbahar", Summer: "Yaz", Autumn: "Sonbahar" }[s];
                        const f = folds24[s];
                        return (
                          <div key={s} className={cn("py-3", idx === 0 ? "pr-3" : "px-3")}>
                            <div className="text-[11px] font-sans text-[var(--muted)]">{trName}</div>
                            <div className="mt-0.5 text-lg font-semibold text-[var(--ink)]">
                              %{f.lightgbm.mape_pct.toFixed(2)}
                            </div>
                            <div className="text-[10px] text-[var(--accent)]">
                              +{f.rmse_improvement_vs_naive_pct.toFixed(0)}% vs Naive
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {slices && (
                  <div className="space-y-2.5">
                    <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider">
                      Zor Gün &amp; Rejim Dilimleri (24s MAPE)
                    </h3>
                    {[
                      ["Normal İş Günleri", slices["Regular Workdays"]],
                      ["Yaz Öğle Pikleri (13–17h)", slices["Summer Peak Afternoons (13-17h)"]],
                      ["Sert Rüzgâr Rampaları (%10)", slices["High Wind Ramps (Top 10%)"]],
                      ["Resmi Tatiller", slices["Turkish Public Holidays"]],
                      ["Dini Bayramlar (En Zor)", slices["Religious Bayrams"]],
                    ].map(([label, obj]: any) => (
                      <div key={label} className="flex items-center gap-3 text-xs">
                        <span className="w-44 truncate text-[var(--ink)]">{label}</span>
                        <div className="flex-1 h-[5px] bg-[var(--border)]/70 overflow-hidden">
                          <div
                            className={cn(
                              "h-full",
                              obj.mape_pct < 6
                                ? "bg-[var(--accent)]"
                                : obj.mape_pct < 9.5
                                  ? "bg-[var(--solar)]"
                                  : "bg-[var(--warn)]"
                            )}
                            style={{ width: `${Math.min(100, (obj.mape_pct / 12) * 100)}%` }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono-num text-[var(--ink)]">
                          %{obj.mape_pct.toFixed(2)}
                        </span>
                      </div>
                    ))}

                    {ensHf && (
                      <p className="pt-2 text-xs text-[var(--muted)] font-mono-num">
                        <span className="font-sans text-[var(--ink)] font-medium">Hibrit Tree+DL Ensemble:</span>{" "}
                        48s RMSE {ensHf["48h"].hybrid_ensemble.rmse} (+%{ensHf["48h"].rmse_gain_vs_best_single_pct}) · 72s RMSE{" "}
                        {ensHf["72h"].hybrid_ensemble.rmse} (+%{ensHf["72h"].rmse_gain_vs_best_single_pct})
                      </p>
                    )}
                  </div>
                )}
              </div>

              <div className="lg:col-span-6 space-y-6">
                {mef && (
                  <div>
                    <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider mb-3">
                      +1 MW Ek Yükün Marjinal Kaynak Payları (Hawkes / Callaway)
                    </h3>
                    <div className="grid grid-cols-3 border-y border-[var(--border)] divide-x divide-[var(--border)] font-mono-num">
                      <div className="py-3 pr-3">
                        <div className="text-[11px] font-sans text-[var(--muted)]">Barajlı Hidro</div>
                        <div className="mt-0.5 text-lg font-semibold text-[var(--wind)]">
                          %{mef.overall.marginal_fuel_shares_pct.dammed_hydro}
                        </div>
                        <div className="text-[10px] text-[var(--muted)]">~24 gCO₂/kWh</div>
                      </div>
                      <div className="py-3 px-3">
                        <div className="text-[11px] font-sans text-[var(--muted)]">Doğalgaz</div>
                        <div className="mt-0.5 text-lg font-semibold text-[var(--solar)]">
                          %{mef.overall.marginal_fuel_shares_pct.natural_gas}
                        </div>
                        <div className="text-[10px] text-[var(--muted)]">~490 gCO₂/kWh</div>
                      </div>
                      <div className="py-3 pl-3">
                        <div className="text-[11px] font-sans text-[var(--muted)]">Kömür (Baz Yük)</div>
                        <div className="mt-0.5 text-lg font-semibold text-[var(--muted)]">
                          %{mef.overall.marginal_fuel_shares_pct.coal_all}
                        </div>
                        <div className="text-[10px] text-[var(--muted)]">~820 gCO₂/kWh</div>
                      </div>
                    </div>
                  </div>
                )}

                {p4?.historical_forecast_stress_test && (
                  <div>
                    <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider mb-2">
                      Gerçekçi Hava Tahmini Stres Testi (MAPE)
                    </h3>
                    <table className="w-full text-xs border-collapse font-mono-num">
                      <thead>
                        <tr className="border-b border-[var(--border)] text-[var(--muted)] font-sans text-[11px]">
                          <th className="text-left py-2 font-medium">Model</th>
                          <th className="text-right py-2 font-medium">24s</th>
                          <th className="text-right py-2 font-medium">48s</th>
                          <th className="text-right py-2 font-medium">72s</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]/70">
                        {[
                          ["LightGBM (Optuna)", "lightgbm"],
                          ["XGBoost (Optuna)", "xgboost"],
                          ["CNN-LSTM (1–72h)", "cnn_lstm"],
                          ["TFT + CQR (1–72h)", "tft"],
                        ].map(([lbl, key]) => {
                          const m = p4.historical_forecast_stress_test[key];
                          return (
                            <tr key={key}>
                              <td className="py-2 font-sans text-[var(--ink)]">{lbl}</td>
                              <td className="py-2 text-right">%{m["24h"].mape_pct.toFixed(2)}</td>
                              <td className="py-2 text-right">%{m["48h"].mape_pct.toFixed(2)}</td>
                              <td className="py-2 text-right">%{m["72h"].mape_pct.toFixed(2)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>

            {/* Row B: Turkiye Grid Map + SHAP Feature Attribution */}
            <div className="pt-8 border-t border-[var(--border)] grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              <div className="lg:col-span-7">
                {data && (
                  <TurkiyeGridMap
                    data={data}
                    jobName="Ankara NVL72 Pod B"
                    powerKw={powerKw}
                    cursorHour={null}
                    isPlaying={false}
                  />
                )}
              </div>
              <div className="lg:col-span-5">
                <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider">
                  SHAP Açıklanabilirlik (72s Ufku)
                </h3>
                <p className="mt-1 text-xs text-[var(--muted)] leading-relaxed mb-4">
                  3 gün sonrasını öngörürken bölgesel 100m rüzgâr tahmini ve 7 günlük yenilenebilir üretim trendi kararın ana belirleyicisi olur.
                </p>
                <div className="space-y-2.5">
                  {(shap?.h72_top10 ?? []).slice(0, 7).map((item: any) => {
                    const maxV = shap?.h72_top10?.[0]?.mean_abs_shap ?? 14;
                    return (
                      <div key={item.feature} className="space-y-1">
                        <div className="flex justify-between text-xs font-mono-num">
                          <span className="text-[var(--ink)]">{item.feature}</span>
                          <span className="text-[var(--muted)]">{item.mean_abs_shap.toFixed(2)}</span>
                        </div>
                        <div className="h-[4px] bg-[var(--border)]/70 overflow-hidden">
                          <div
                            className="h-full bg-[var(--ink)]"
                            style={{ width: `${(item.mean_abs_shap / maxV) * 100}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </section>
        )}

        {/* ===================================================================
            CHAPTER 05 — GPU POWER CAPPING + TEİAŞ TTK, ISO 21031 & 24/7 BESS
           =================================================================== */}
        {show("frontier") && (gpuTtk || isoSci || bessCfe) && (
          <section aria-labelledby="ch-frontier" className="scroll-mt-28 pt-10 border-t border-[var(--border)] space-y-10">
            <div className="max-w-3xl pb-5 border-b border-[var(--border)]">
              <p className="font-mono-num text-[11px] tracking-[0.1em] uppercase text-[var(--muted)]">
                05 — ŞEBEKE ESNEKLİĞİ, GÖMÜLÜ KARBON &amp; 2030 1 GW HİT-30 ÖLÇEĞİ
              </p>
              <h2 id="ch-frontier" className="mt-1.5 font-display text-xl sm:text-2xl font-semibold tracking-tight leading-snug">
                Yazılım destekli esneklik batarya yatırımını{" "}
                <span className="text-[var(--accent)]">
                  %{bessCfe?.software_vs_battery_capex_headline?.bess_size_reduction_pct ?? "60.4"}
                </span>{" "}
                küçültüyor ve canlı inference&apos;ı da optimize ediyor
              </h2>
              <p className="mt-1.5 text-sm text-[var(--muted)] leading-relaxed">
                GPU güç tavanı (Zeus/Perseus) ile tesisin daha önce dokunulmayan %40 canlı inference katmanı devreye alınıyor; TEİAŞ Talep Tarafı Katılımı (TTK) ek gelir üretiyor; ISO/IEC 21031 gömülü karbon kırılma noktası ve 24/7 saatlik CFE batarya ekonomisi Türkiye&apos;nin 2030 1 GW resmi hedefine ölçekleniyor.
              </p>
            </div>

            {/* 3-Column Cardless Hairline Synthesis */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
              {/* Column A: GPU Power Capping + TEİAŞ TTK */}
              {gpuTtk && (
                <div className="space-y-4">
                  <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider">
                    GPU Güç Tavanı (Pod A) &amp; TEİAŞ TTK
                  </h3>
                  <div className="border-l-2 border-[var(--accent)] pl-4 space-y-3 font-mono-num">
                    <div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">Pod A Canlı Inference (%40 sabit yük)</div>
                      <div className="text-lg font-semibold text-[var(--accent)]">
                        −%{gpuTtk.pod_a_realtime_inference_4mw_it.adaptive_cap_co2_savings_pct} CO₂ · −%{gpuTtk.pod_a_realtime_inference_4mw_it.adaptive_cap_cost_savings_pct} PTF
                      </div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">
                        Ort. gecikme sadece +%{gpuTtk.pod_a_realtime_inference_4mw_it.mean_latency_overhead_pct} · {gpuTtk.pod_a_realtime_inference_4mw_it.saved_bill_million_try_yr} Mn TL/yıl
                      </div>
                    </div>
                    <div className="pt-2 border-t border-[var(--border)]">
                      <div className="text-[11px] font-sans text-[var(--muted)]">TEİAŞ TTK Esneklik Geliri (3.13 MW · &lt;60sn)</div>
                      <div className="text-lg font-semibold text-[var(--solar)]">
                        +{gpuTtk.teias_ttk_demand_response_10mw_dc.total_ttk_economic_value_million_try_yr} Mn TL/yıl
                      </div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">
                        €{Math.round(gpuTtk.teias_ttk_demand_response_10mw_dc.total_ttk_economic_value_eur_yr).toLocaleString("tr-TR")}/yıl · En pik 150 saatte %25 yük düşüşü
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Column B: ISO/IEC 21031 Embodied Carbon Trade-Off */}
              {isoSci && (
                <div className="space-y-4">
                  <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider">
                    ISO/IEC 21031 · Gömülü Karbon (Scope 3)
                  </h3>
                  <table className="w-full text-xs border-collapse font-mono-num">
                    <thead>
                      <tr className="border-b border-[var(--border)] text-[var(--muted)] font-sans text-[11px]">
                        <th className="text-left py-1.5 font-medium">Ufuk</th>
                        <th className="text-right py-1.5 font-medium">Paylaşımlı Küme</th>
                        <th className="text-right py-1.5 font-medium">Boş Bekleyen GPU</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]/70">
                      {(isoSci.horizon_tradeoff ?? [])
                        .filter((r: any) => [12, 24, 48, 72].includes(r.deadline_hours))
                        .map((r: any) => (
                          <tr key={r.deadline_hours} className={cn(r.deadline_hours === 24 && "font-semibold")}>
                            <td className="py-1.5 text-[var(--ink)]">{r.deadline_hours}s</td>
                            <td className="py-1.5 text-right text-[var(--accent)]">−%{r.net_sci_savings_shared_pct.toFixed(2)}</td>
                            <td className={cn("py-1.5 text-right", r.deadline_hours === 24 ? "text-[var(--ink)]" : "text-[var(--warn)]")}>
                              −%{r.net_sci_savings_dedicated_pct.toFixed(2)}
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                  <p className="text-[11px] text-[var(--muted)] leading-relaxed">
                    Özel (paylaşımsız) kümede 24s sonrası boşta bekleyen GPU&apos;ların üretim karbonu (M) operasyonel kazancı eritir; çok kiracılı backfill ile 48–72s&apos;de −%11.7 net SCI sağlanır.
                  </p>
                </div>
              )}

              {/* Column C: 24/7 CFE vs LFP Battery CAPEX + Official 1 GW HIT-30 */}
              {bessCfe && (
                <div className="space-y-4">
                  <h3 className="text-xs font-medium text-[var(--muted)] uppercase tracking-wider">
                    24/7 CFE Batarya CAPEX &amp; 2030 1 GW Hedefi
                  </h3>
                  <div className="border-l-2 border-[var(--wind)] pl-4 space-y-3 font-mono-num">
                    <div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">
                        %{bessCfe.software_vs_battery_capex_headline.target_247_cfe_pct} Saatlik 24/7 CFE İçin LFP Batarya
                      </div>
                      <div className="text-lg font-semibold text-[var(--wind)]">
                        {bessCfe.software_vs_battery_capex_headline.rigid_required_bess_mwh} → {bessCfe.software_vs_battery_capex_headline.flex_required_bess_mwh} MWh
                      </div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">
                        Tek 10 MW tesiste <strong className="text-[var(--ink)]">${bessCfe.software_vs_battery_capex_headline.saved_capex_million_usd}M ({Math.round(bessCfe.software_vs_battery_capex_headline.saved_capex_million_try)} Mn TL)</strong> CAPEX tasarrufu
                      </div>
                    </div>
                    <div className="pt-2 border-t border-[var(--border)]">
                      <div className="text-[11px] font-sans text-[var(--muted)]">Resmi 2030 HIT-30 · 1 GW (1.000 MW) Ölçeği</div>
                      <div className="text-base font-semibold text-[var(--ink)]">
                        {bessCfe.national_1gw_hit30_impact.turkiye_2030_1gw_full_stack_annual.total_co2_saved_kt_yr} bin ton CO₂ · {bessCfe.national_1gw_hit30_impact.turkiye_2030_1gw_full_stack_annual.total_financial_value_billion_try_yr} Milyar TL/yıl
                      </div>
                      <div className="text-[11px] font-sans text-[var(--muted)]">
                        €{bessCfe.national_1gw_hit30_impact.turkiye_2030_1gw_full_stack_annual.total_economic_value_million_eur_yr}M/yıl · {bessCfe.national_1gw_hit30_impact.turkiye_2030_1gw_full_stack_annual.flex_down_grid_capacity_mw} MW şebeke rezervi · {bessCfe.national_1gw_hit30_impact.turkiye_2030_1gw_full_stack_annual.water_saved_billion_liters_yr} Milyar L su
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </section>
        )}
      </div>
    </article>
  );
}
