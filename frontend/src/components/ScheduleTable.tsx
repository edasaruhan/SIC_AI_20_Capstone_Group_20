import type { ScheduleResponse } from "@/lib/api";
import { formatTrTime } from "@/lib/utils";

interface ScheduleTableProps {
  data: ScheduleResponse;
}

export function ScheduleTable({ data }: ScheduleTableProps) {
  const { forecast, schedule } = data;
  const hasActual = forecast.actual !== null;

  return (
    <div
      tabIndex={0}
      role="region"
      aria-labelledby="schedule-table-caption"
      className="table-wrapper"
    >
      <table
        className="schedule-table"
        style={
          {
            "--label-2": '"Saat (UTC+3)"',
            "--label-3": '"Tahmin P50"',
            "--label-4": '"P10 – P90"',
            "--label-5": hasActual ? '"Gerçekleşen"' : '"Durum"',
          } as React.CSSProperties
        }
      >
        <caption id="schedule-table-caption" className="visually-hidden">
          Önerilen aktif çalışma saatleri ve saatlik karbon yoğunluğu değerleri
        </caption>
        <thead>
          <tr>
            <th scope="col">Ofset</th>
            <th scope="col">Zaman (UTC+3)</th>
            <th scope="col">Tahmin P50 (g/kWh)</th>
            <th scope="col">P10 – P90 Aralığı</th>
            <th scope="col">{hasActual ? "Gerçekleşen (g/kWh)" : "Durum"}</th>
          </tr>
        </thead>
        <tbody>
          {schedule.active_hours.map((h) => (
            <tr key={h}>
              <th scope="row" className="font-mono-num text-[var(--ink)]">
                +{h}s
              </th>
              <td className="text-[var(--ink)]">{formatTrTime(forecast.timestamps[h])}</td>
              <td className="font-mono-num font-medium text-[var(--accent)]">
                {forecast.p50[h].toFixed(1)}
              </td>
              <td className="font-mono-num text-[var(--muted)]">
                {forecast.p10[h].toFixed(0)} – {forecast.p90[h].toFixed(0)}
              </td>
              <td className="font-mono-num text-[var(--ink)]">
                {hasActual && forecast.actual ? (
                  forecast.actual[h].toFixed(1)
                ) : (
                  <span className="rounded bg-[var(--accent-soft)] px-1.5 py-0.5 text-xs font-medium text-[var(--accent)]">
                    Planlandı
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
