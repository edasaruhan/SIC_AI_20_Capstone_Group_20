import { motion } from "motion/react";

interface CarbonGradeBarProps {
  immediateCi: number;
  scheduledCi: number;
}

const GRADES = [
  { grade: "A+", max: 260, label: "<260", color: "#047857" },
  { grade: "A", max: 320, label: "260–320", color: "#059669" },
  { grade: "B", max: 380, label: "320–380", color: "#10b981" },
  { grade: "C", max: 430, label: "380–430", color: "#84cc16" },
  { grade: "D", max: 480, label: "430–480", color: "#d97706" },
  { grade: "E", max: 530, label: "480–530", color: "#ea580c" },
  { grade: "F", max: 999, label: ">530", color: "#b91c1c" },
];

function gradeFor(ci: number): { grade: string; idx: number; color: string } {
  const idx = GRADES.findIndex((g) => ci <= g.max);
  const safe = idx === -1 ? GRADES.length - 1 : idx;
  return { grade: GRADES[safe].grade, idx: safe, color: GRADES[safe].color };
}

export function CarbonGradeBar({ immediateCi, scheduledCi }: CarbonGradeBarProps) {
  const imm = gradeFor(immediateCi);
  const sch = gradeFor(scheduledCi);

  return (
    <div className="rounded-[4px] border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-1.5 font-mono-num text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
            <span className="inline-block h-2 w-2 bg-[var(--accent)]" />
            ŞEBEKE KARBON SINIFI (A+ → F)
          </div>
          <p className="mt-0.5 text-xs text-[var(--muted)]">
            Hemen çalıştırma ortalaması ile kaydırılmış pencere ortalamasının kıyaslaması (gCO2eq/kWh)
          </p>
        </div>

        <div className="rounded-[3px] bg-[var(--ink)] px-2.5 py-1.5 font-mono-num text-xs text-[var(--bg)]">
          <span className="opacity-70">SINIF GEÇİŞİ: </span>
          <strong style={{ color: imm.color }}>{imm.grade}</strong>
          <span className="mx-1.5 opacity-60">→</span>
          <strong style={{ color: "#34d399" }}>{sch.grade}</strong>
        </div>
      </div>

      <div className="space-y-1.5">
        {GRADES.map((g, idx) => {
          const isImm = idx === imm.idx;
          const isSch = idx === sch.idx;
          const widthPct = 36 + idx * 9;
          return (
            <div key={g.grade} className="flex items-center gap-2.5">
              <div
                className="flex h-6 items-center justify-between rounded-[2px] px-2 font-mono-num text-[11px] font-semibold text-white transition-all"
                style={{
                  width: `${widthPct}%`,
                  backgroundColor: g.color,
                  opacity: isImm || isSch ? 1 : 0.42,
                }}
              >
                <span>{g.grade}</span>
                <span className="text-[10px] font-normal opacity-90">{g.label}</span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5 font-mono-num text-[11px]">
                {isSch && (
                  <motion.span
                    layoutId="grade-scheduled-badge"
                    className="rounded-[2px] border border-[var(--accent)] bg-[var(--accent-soft)] px-1.5 py-0.5 font-semibold text-[var(--accent)]"
                  >
                    ◀ Planlı ({scheduledCi.toFixed(0)} g/kWh)
                  </motion.span>
                )}
                {isImm && (
                  <motion.span
                    layoutId="grade-immediate-badge"
                    className="rounded-[2px] border border-[var(--border)] bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[var(--muted)]"
                  >
                    ◀ Hemen ({immediateCi.toFixed(0)} g/kWh)
                  </motion.span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <p className="mt-3 font-mono-num text-[10px] text-[var(--muted)]">
        Not: Karbon sınıfı aralığı IPCC AR5 ortalama üretim yoğunluğuna göre modellenmiştir; resmi emisyon sertifikası değildir.
      </p>
    </div>
  );
}
