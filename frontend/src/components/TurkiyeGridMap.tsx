import * as React from "react";
import { motion } from "motion/react";
import { Cpu, Droplets, Sun, Wind } from "lucide-react";
import type { ScheduleResponse } from "@/lib/api";
import { CITY_POINTS, MAP_VIEWBOX, TURKIYE_PATHS } from "@/lib/turkiyeGeo";
import { formatTrTime } from "@/lib/utils";

interface TurkiyeGridMapProps {
  data: ScheduleResponse;
  jobName: string;
  powerKw: number;
  cursorHour: number | null;
  isPlaying: boolean;
}

interface CityNode {
  id: string;
  name: string;
  shortLabel: string;
  role: "wind" | "solar" | "hydro" | "datacenter";
  coords: string;
  x: number;
  y: number;
  labelDx: number;
  labelDy: number;
  anchor: "start" | "end" | "middle";
  metricLabel: string;
  metricValue: string;
}

export function TurkiyeGridMap({
  data,
  jobName,
  powerKw,
  cursorHour,
  isPlaying,
}: TurkiyeGridMapProps) {
  const [selectedCity, setSelectedCity] = React.useState<string>("ankara");
  const { forecast, schedule } = data;
  const snap = forecast.grid_snapshot;
  const idx = cursorHour ?? 0;
  const isGpuActive = schedule.active_hours.includes(idx);

  const cities: CityNode[] = React.useMemo(
    () => [
      {
        id: "canakkale",
        name: "Çanakkale RES",
        shortLabel: "Çanakkale",
        role: "wind",
        coords: "40.15°N · 26.41°E",
        x: CITY_POINTS.canakkale[0],
        y: CITY_POINTS.canakkale[1],
        labelDx: -10,
        labelDy: -6,
        anchor: "end",
        metricLabel: "100m Rüzgar",
        metricValue: snap ? `${snap.wind_100m_kmh} km/s` : "—",
      },
      {
        id: "balikesir",
        name: "Balıkesir RES",
        shortLabel: "Balıkesir",
        role: "wind",
        coords: "39.65°N · 27.88°E",
        x: CITY_POINTS.balikesir[0],
        y: CITY_POINTS.balikesir[1],
        labelDx: -10,
        labelDy: 14,
        anchor: "end",
        metricLabel: "Rüzgar Payı",
        metricValue: snap ? `%${snap.wind_share_pct}` : "—",
      },
      {
        id: "izmir",
        name: "İzmir RES",
        shortLabel: "İzmir",
        role: "wind",
        coords: "38.42°N · 27.14°E",
        x: CITY_POINTS.izmir[0],
        y: CITY_POINTS.izmir[1],
        labelDx: -10,
        labelDy: 4,
        anchor: "end",
        metricLabel: "Ege Rüzgarı",
        metricValue: snap ? `${snap.wind_100m_kmh} km/s` : "—",
      },
      {
        id: "konya",
        name: "Konya GES",
        shortLabel: "Konya GES",
        role: "solar",
        coords: "37.87°N · 32.49°E",
        x: CITY_POINTS.konya[0],
        y: CITY_POINTS.konya[1],
        labelDx: 10,
        labelDy: 14,
        anchor: "start",
        metricLabel: "Güneş Radyasyonu",
        metricValue: snap ? `${snap.konya_solar_wm2} W/m²` : "—",
      },
      {
        id: "elazig",
        name: "Fırat / Keban Hidro",
        shortLabel: "Doğu Hidro",
        role: "hydro",
        coords: "38.67°N · 39.23°E",
        x: CITY_POINTS.elazig[0],
        y: CITY_POINTS.elazig[1],
        labelDx: 12,
        labelDy: 4,
        anchor: "start",
        metricLabel: "Barajlı Hidro Payı",
        metricValue: snap ? `%${snap.hydro_share_pct}` : "—",
      },
      {
        id: "ankara",
        name: "Ankara AI Veri Merkezi",
        shortLabel: "Ankara AI DC",
        role: "datacenter",
        coords: "39.93°N · 32.86°E",
        x: CITY_POINTS.ankara[0],
        y: CITY_POINTS.ankara[1],
        labelDx: 14,
        labelDy: -8,
        anchor: "start",
        metricLabel: "İş Yükü",
        metricValue: `${jobName} · ${powerKw.toFixed(1)} kW`,
      },
    ],
    [snap, jobName, powerKw]
  );

  const focused = cities.find((c) => c.id === selectedCity) ?? cities[5];
  const ankara = cities[5];

  const conduits = [
    { id: "c-can", from: cities[0], cx: 196, cy: 62, color: "var(--wind)", dur: "2.3s" },
    { id: "c-bal", from: cities[1], cx: 215, cy: 88, color: "var(--wind)", dur: "2.0s" },
    { id: "c-izm", from: cities[2], cx: 212, cy: 132, color: "var(--wind)", dur: "2.6s" },
    { id: "c-kon", from: cities[3], cx: 294, cy: 128, color: "var(--solar)", dur: "2.1s" },
    { id: "c-hyd", from: cities[4], cx: 358, cy: 96, color: "var(--accent)", dur: "2.5s" },
  ];

  return (
    <section
      aria-label="Gerçek coğrafi Türkiye yenilenebilir enerji iletim haritası"
      className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--surface)]"
    >
      {/* Compact Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] px-4 py-2 text-xs">
        <div className="flex items-center gap-2">
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: isGpuActive ? "var(--accent)" : "var(--solar)" }}
          />
          <span className="font-display font-semibold tracking-tight text-[var(--ink)]">
            Türkiye Şebeke Topolojisi → Ankara AI Veri Merkezi
          </span>
        </div>

        <div className="flex items-center gap-3 font-mono-num text-[11px] text-[var(--muted)]">
          <span className="hidden items-center gap-1 sm:inline-flex">
            <span className="h-2 w-2 rounded-full bg-[var(--wind)]" /> RES
          </span>
          <span className="hidden items-center gap-1 sm:inline-flex">
            <span className="h-2 w-2 rounded-full bg-[var(--solar)]" /> GES
          </span>
          <span className="hidden items-center gap-1 sm:inline-flex">
            <span className="h-2 w-2 rounded-full bg-[var(--accent)]" /> Hidro
          </span>
          <span>
            {cursorHour !== null
              ? `+${idx}s · ${formatTrTime(forecast.timestamps[idx])}`
              : formatTrTime(forecast.origin_time)}
          </span>
          {isPlaying && (
            <span className="rounded bg-[var(--accent-soft)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--accent)]">
              OYNATILIYOR
            </span>
          )}
        </div>
      </div>

      {/* Natural Earth 1:50m Map Canvas */}
      <div className="relative bg-ops-dots px-2 pb-2 pt-1 sm:px-3">
        <svg
          role="img"
          aria-label="Natural Earth 1:50m Türkiye haritası üzerinde Çanakkale, Balıkesir, İzmir rüzgar, Konya güneş ve Doğu Anadolu hidro kaynaklarından Ankara AI veri merkezine enerji akışı"
          viewBox={`0 0 ${MAP_VIEWBOX.width} ${MAP_VIEWBOX.height}`}
          className="w-full max-h-[235px] select-none overflow-visible"
        >
          <defs>
            <radialGradient id="ankara-glow" cx="50%" cy="50%" r="50%">
              <stop
                offset="0%"
                stopColor={isGpuActive ? "#10b981" : "#f59e0b"}
                stopOpacity="0.35"
              />
              <stop offset="100%" stopColor={isGpuActive ? "#10b981" : "#f59e0b"} stopOpacity="0" />
            </radialGradient>
            <linearGradient id="tr-land-fill" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="var(--surface-subtle)" stopOpacity="0.95" />
              <stop offset="100%" stopColor="var(--surface-subtle)" stopOpacity="0.55" />
            </linearGradient>
          </defs>

          {/* Subtle lat/lon reference graticule */}
          <g stroke="var(--border)" strokeOpacity={0.35} strokeWidth={0.6} strokeDasharray="2 4">
            <line x1="20" y1="70" x2="660" y2="70" />
            <line x1="20" y1="135" x2="660" y2="135" />
            <line x1="20" y1="200" x2="660" y2="200" />
            <line x1="160" y1="12" x2="160" y2="238" />
            <line x1="340" y1="12" x2="340" y2="238" />
            <line x1="520" y1="12" x2="520" y2="238" />
          </g>

          {/* Real Natural Earth 1:50m Turkiye Polygons */}
          {TURKIYE_PATHS.map((d, i) => (
            <path
              key={i}
              d={d}
              fill="url(#tr-land-fill)"
              stroke="var(--border)"
              strokeWidth={1.35}
              strokeLinejoin="round"
            />
          ))}

          {/* Subtle ambient glow around Ankara AI Data Center */}
          <circle cx={ankara.x} cy={ankara.y} r={54} fill="url(#ankara-glow)" />

          {/* Curved HV Transmission Arcs + Glowing Animated Energy Packets */}
          {conduits.map((c) => {
            const pathD = `M ${c.from.x} ${c.from.y} Q ${c.cx} ${c.cy} ${ankara.x} ${ankara.y}`;
            const active = selectedCity === c.from.id || selectedCity === "ankara";
            return (
              <g key={c.id}>
                <path
                  d={pathD}
                  fill="none"
                  stroke={c.color}
                  strokeOpacity={active ? 0.42 : 0.18}
                  strokeWidth={active ? 2 : 1.25}
                />
                <path
                  d={pathD}
                  fill="none"
                  stroke={c.color}
                  strokeOpacity={active ? 0.75 : 0.3}
                  strokeWidth={1.2}
                  className="animate-grid-flow"
                />
                {/* Smooth animated energy packet traveling along the Bezier conduit */}
                <circle r={active ? 3.2 : 2.2} fill={c.color} opacity={active ? 0.95 : 0.6}>
                  <animateMotion dur={c.dur} repeatCount="indefinite" path={pathD} />
                </circle>
              </g>
            );
          })}

          {/* Clickable City Telemetry Nodes */}
          {cities.map((city) => {
            const isDc = city.role === "datacenter";
            const isSel = selectedCity === city.id;
            const nodeColor = isDc
              ? isGpuActive
                ? "var(--accent)"
                : "var(--solar)"
              : city.role === "wind"
              ? "var(--wind)"
              : city.role === "solar"
              ? "var(--solar)"
              : "var(--accent)";

            return (
              <g
                key={city.id}
                onClick={() => setSelectedCity(city.id)}
                role="button"
                tabIndex={0}
                aria-label={`${city.name} (${city.metricLabel}: ${city.metricValue})`}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedCity(city.id);
                  }
                }}
                className="cursor-pointer outline-none"
              >
                {(isDc || isSel) && (
                  <motion.circle
                    cx={city.x}
                    cy={city.y}
                    r={isDc ? 16 : 11}
                    fill="none"
                    stroke={nodeColor}
                    strokeWidth={1.2}
                    initial={{ scale: 0.75, opacity: 0.75 }}
                    animate={{ scale: [0.85, 1.4, 0.85], opacity: [0.7, 0.08, 0.7] }}
                    transition={{ repeat: Infinity, duration: isDc ? 2.1 : 2.8 }}
                  />
                )}
                <circle
                  cx={city.x}
                  cy={city.y}
                  r={isDc ? 7.5 : 5}
                  fill="var(--surface)"
                  stroke={nodeColor}
                  strokeWidth={isSel || isDc ? 2.4 : 1.7}
                />
                <circle cx={city.x} cy={city.y} r={isDc ? 3 : 2} fill={nodeColor} />
                <text
                  x={city.x + city.labelDx}
                  y={city.y + city.labelDy}
                  textAnchor={city.anchor}
                  fill="var(--ink)"
                  fontSize={isDc ? 11 : 9.8}
                  fontWeight={isDc || isSel ? 700 : 500}
                  className="font-mono-num"
                >
                  {city.shortLabel}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Sleek Inline City Readout Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)]/95 px-3 py-1.5 text-xs">
          <div className="flex items-center gap-2">
            {focused.role === "wind" ? (
              <Wind className="h-3.5 w-3.5 text-[var(--wind)]" aria-hidden="true" />
            ) : focused.role === "solar" ? (
              <Sun className="h-3.5 w-3.5 text-[var(--solar)]" aria-hidden="true" />
            ) : focused.role === "hydro" ? (
              <Droplets className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />
            ) : (
              <Cpu className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />
            )}
            <span className="font-semibold text-[var(--ink)]">{focused.name}</span>
            <span className="hidden font-mono-num text-[10.5px] text-[var(--muted)] sm:inline">
              {focused.coords}
            </span>
          </div>
          <span className="font-mono-num text-[11px] text-[var(--muted)]">
            {focused.metricLabel}: <strong className="text-[var(--ink)]">{focused.metricValue}</strong>
          </span>
        </div>
      </div>
    </section>
  );
}
