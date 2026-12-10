import * as React from "react";
import { motion } from "motion/react";
import { Pause, Play, RotateCcw } from "lucide-react";
import type { ScheduleResponse } from "@/lib/api";
import { formatTrHour, formatTrTime } from "@/lib/utils";
import { Button } from "@/components/ui/primitives";

interface CarbonChartProps {
  data: ScheduleResponse;
  durationHours: number;
  deadlineHours: number;
  cursorHour: number | null;
  onCursorChange: (hour: number | null) => void;
  isPlaying: boolean;
  onTogglePlay: () => void;
  onResetPlay: () => void;
}

function groupBlocks(hours: number[]): Array<{ start: number; length: number }> {
  if (hours.length === 0) return [];
  const sorted = [...hours].sort((a, b) => a - b);
  const blocks: Array<{ start: number; length: number }> = [];
  let start = sorted[0];
  let prev = sorted[0];
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i] === prev + 1) {
      prev = sorted[i];
    } else {
      blocks.push({ start, length: prev - start + 1 });
      start = sorted[i];
      prev = sorted[i];
    }
  }
  blocks.push({ start, length: prev - start + 1 });
  return blocks;
}

export function CarbonChart({
  data,
  durationHours,
  deadlineHours,
  cursorHour,
  onCursorChange,
  isPlaying,
  onTogglePlay,
  onResetPlay,
}: CarbonChartProps) {
  const { forecast, schedule, risk_mode } = data;
  const n = forecast.timestamps.length;

  const activeSet = React.useMemo(() => new Set(schedule.active_hours), [schedule.active_hours]);
  const blocks = React.useMemo(() => groupBlocks(schedule.active_hours), [schedule.active_hours]);

  const W = 760;
  const H = 225;
  const pad = { top: 18, right: 14, bottom: 30, left: 42 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const allVals = [...forecast.p10, ...forecast.p90, ...(forecast.actual ?? [])];
  const minVal = Math.floor((Math.min(...allVals) - 16) / 20) * 20;
  const maxVal = Math.ceil((Math.max(...allVals) + 16) / 20) * 20;

  const xOf = (i: number) => pad.left + (i / Math.max(n - 1, 1)) * plotW;
  const yOf = (v: number) => pad.top + ((maxVal - v) / Math.max(maxVal - minVal, 1)) * plotH;

  const linePath = (vals: number[]) =>
    vals.map((v, i) => `${i === 0 ? "M" : "L"}${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");

  const areaUnderP50 =
    linePath(forecast.p50) +
    ` L${xOf(n - 1).toFixed(1)},${(H - pad.bottom).toFixed(1)} L${xOf(0).toFixed(1)},${(H - pad.bottom).toFixed(1)} Z`;

  const areaBand =
    forecast.p90.map((v, i) => `${i === 0 ? "M" : "L"}${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ") +
    " " +
    forecast.p10
      .map((v, i) => ({ v, i }))
      .reverse()
      .map(({ v, i }) => `L${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`)
      .join(" ") +
    " Z";

  const yTicks = React.useMemo(
    () => Array.from({ length: 4 }, (_, k) => Math.round(minVal + ((maxVal - minVal) * k) / 3)),
    [minVal, maxVal]
  );
  const xTicks = [0, 12, 24, 36, 48, 60, 71];
  const stepW = plotW / Math.max(n - 1, 1);

  const pickIndex = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * W - pad.left;
    const idx = Math.round((relX / plotW) * (n - 1));
    return idx >= 0 && idx < n ? idx : null;
  };

  const inspected =
    cursorHour !== null
      ? {
          idx: cursorHour,
          ts: forecast.timestamps[cursorHour],
          p10: forecast.p10[cursorHour],
          p50: forecast.p50[cursorHour],
          p90: forecast.p90[cursorHour],
          actual: forecast.actual ? forecast.actual[cursorHour] : null,
          isActive: activeSet.has(cursorHour),
        }
      : null;

  return (
    <figure className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 sm:p-4">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-sm font-semibold tracking-tight text-[var(--ink)]">
            72 Saatlik Karbon Dalga Formu
          </h2>
          {inspected ? (
            <span className="font-mono-num text-[11px] text-[var(--muted)]">
              +{inspected.idx}s ({formatTrTime(inspected.ts)}) ·{" "}
              <strong className="text-[var(--ink)]">{inspected.p50.toFixed(0)} g/kWh</strong>
              {inspected.actual !== null && (
                <>
                  {" "}· Gerçek <strong className="text-[var(--warn)]">{inspected.actual.toFixed(0)}</strong>
                </>
              )}
            </span>
          ) : (
            <span className="text-xs text-[var(--muted)]">
              Gezinerek veya oynatarak üstteki haritayı ve GPU kümesini canlı sürün
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <Button
            size="sm"
            variant={isPlaying ? "accent" : "outline"}
            onClick={onTogglePlay}
            className="h-7 px-2.5 text-xs"
          >
            {isPlaying ? (
              <>
                <Pause className="h-3 w-3" aria-hidden="true" />
                Durdur
              </>
            ) : (
              <>
                <Play className="h-3 w-3" aria-hidden="true" />
                72s Oynat
              </>
            )}
          </Button>
          {cursorHour !== null && (
            <Button
              size="sm"
              variant="ghost"
              onClick={onResetPlay}
              aria-label="Simülasyonu sıfırla"
              className="h-7 w-7 p-0"
            >
              <RotateCcw className="h-3 w-3" aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>

      <svg
        role="img"
        aria-label="72 saatlik Türkiye şebeke karbon yoğunluğu tahmini ve kaydırılmış GPU çalışma blokları"
        viewBox={`0 0 ${W} ${H}`}
        className="w-full cursor-crosshair select-none overflow-visible"
        onMouseMove={(e) => {
          if (isPlaying) return;
          const idx = pickIndex(e);
          if (idx !== null) onCursorChange(idx);
        }}
        onClick={(e) => {
          const idx = pickIndex(e);
          if (idx !== null) onCursorChange(idx);
        }}
        onMouseLeave={() => {
          if (!isPlaying) onCursorChange(null);
        }}
      >
        <defs>
          <linearGradient id="p50-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--ink)" stopOpacity="0.10" />
            <stop offset="100%" stopColor="var(--ink)" stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {yTicks.map((tv) => (
          <g key={tv}>
            <line x1={pad.left} x2={W - pad.right} y1={yOf(tv)} y2={yOf(tv)} stroke="var(--border)" strokeWidth={0.9} />
            <text x={pad.left - 7} y={yOf(tv) + 3.5} textAnchor="end" fill="var(--muted)" fontSize={10} className="font-mono-num">
              {tv}
            </text>
          </g>
        ))}

        {/* Immediate baseline strip */}
        <motion.rect
          initial={false}
          animate={{ width: Math.max(stepW * durationHours, 6) }}
          transition={{ type: "spring", stiffness: 160, damping: 24 }}
          x={xOf(0)}
          y={H - pad.bottom - 5}
          height={5}
          fill="var(--baseline)"
          opacity={0.45}
          rx={2}
        />

        {/* Spring-animated Scheduled GPU Blocks */}
        {blocks.map((b, i) => {
          const bx = xOf(b.start) - stepW * 0.45;
          const bw = Math.max(b.length * stepW, stepW);
          return (
            <motion.g key={`blk-${i}`}>
              <motion.rect
                initial={{ opacity: 0 }}
                animate={{ x: bx, width: bw, opacity: 1 }}
                transition={{ type: "spring", stiffness: 150, damping: 22 }}
                y={pad.top}
                height={plotH}
                fill="var(--accent)"
                fillOpacity={0.16}
                stroke="var(--accent)"
                strokeOpacity={0.5}
                strokeWidth={1}
                rx={3}
              />
              <motion.rect
                initial={{ opacity: 0 }}
                animate={{ x: bx, width: bw, opacity: 1 }}
                transition={{ type: "spring", stiffness: 150, damping: 22 }}
                y={pad.top}
                height={3.5}
                fill="var(--accent)"
                rx={2}
              />
            </motion.g>
          );
        })}

        {/* Subtle area under P50 + P10-P90 CQR uncertainty band */}
        <path d={areaUnderP50} fill="url(#p50-area)" />
        <path d={areaBand} fill="var(--baseline)" opacity={0.14} />

        {/* Deadline cutoff */}
        {deadlineHours < n && (
          <motion.g initial={false} animate={{ x: xOf(deadlineHours - 1) }} transition={{ type: "spring", stiffness: 180, damping: 24 }}>
            <line x1={0} x2={0} y1={pad.top} y2={H - pad.bottom} stroke="var(--warn)" strokeWidth={1.3} strokeDasharray="4 3" />
            <text x={-5} y={pad.top + 11} textAnchor="end" fill="var(--warn)" fontSize={9.5} fontWeight={600} className="font-mono-num">
              DEADLINE {deadlineHours}s
            </text>
          </motion.g>
        )}

        {/* Actual CI (in replay mode) */}
        {forecast.actual && (
          <path d={linePath(forecast.actual)} fill="none" stroke="var(--warn)" strokeWidth={1.4} strokeDasharray="3 3" />
        )}

        {/* P90 line when risk mode is P90 */}
        {risk_mode === "p90" && (
          <path d={linePath(forecast.p90)} fill="none" stroke="var(--accent)" strokeWidth={1.2} strokeDasharray="2 2" />
        )}

        {/* P50 curve */}
        <path d={linePath(forecast.p50)} fill="none" stroke="var(--ink)" strokeWidth={2} />

        {/* Synced Playhead */}
        {cursorHour !== null && (
          <motion.g initial={false} animate={{ x: xOf(cursorHour) }} transition={{ type: "spring", stiffness: 260, damping: 28 }}>
            <line
              x1={0}
              x2={0}
              y1={pad.top}
              y2={H - pad.bottom}
              stroke={activeSet.has(cursorHour) ? "var(--accent)" : "var(--ink)"}
              strokeWidth={1.5}
            />
            <circle
              cx={0}
              cy={yOf(forecast.p50[cursorHour])}
              r={4.5}
              fill={activeSet.has(cursorHour) ? "var(--accent)" : "var(--ink)"}
              stroke="var(--surface)"
              strokeWidth={1.8}
            />
          </motion.g>
        )}

        {xTicks.map((idx) => (
          <text key={idx} x={xOf(idx)} y={H - 8} textAnchor="middle" fill="var(--muted)" fontSize={10} className="font-mono-num">
            +{idx}s ({formatTrHour(forecast.timestamps[idx])})
          </text>
        ))}
      </svg>

      <figcaption className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--muted)]">
        <span>
          Yeşil bloklar: kaydırılmış çalışma ({blocks.length} parça) · Gri taban: hemen başlat ({durationHours}s) · Bant: CQR P10–P90
        </span>
        <span className="font-mono-num">
          Min {Math.min(...forecast.p50).toFixed(0)} · Maks {Math.max(...forecast.p50).toFixed(0)} g/kWh
        </span>
      </figcaption>
    </figure>
  );
}
