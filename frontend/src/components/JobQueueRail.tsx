import * as React from "react";
import { motion } from "motion/react";
import { Cpu, Plus, Server, Trash2 } from "lucide-react";
import type { DataMode, ForecastModel, RiskMode, SchedulingPolicy } from "@/lib/api";
import {
  Button,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Slider,
} from "@/components/ui/primitives";

export interface QueuedJob {
  id: string;
  name: string;
  clusterLabel: string;
  powerKw: number;
  durationHours: number;
  deadlineHours: number;
  policy: SchedulingPolicy;
}

interface JobQueueRailProps {
  jobs: QueuedJob[];
  selectedJobId: string;
  onSelectJob: (id: string) => void;
  onUpdateSelectedJob: (patch: Partial<QueuedJob>) => void;
  onAddJob: (job: QueuedJob) => void;
  onDeleteJob: (id: string) => void;
  model: ForecastModel;
  riskMode: RiskMode;
  mode: DataMode;
  originIndex: number;
  maxReplayIndex: number;
  onModelChange: (m: ForecastModel) => void;
  onRiskChange: (r: RiskMode) => void;
  onOriginIndexChange: (i: number) => void;
}

export function JobQueueRail({
  jobs,
  selectedJobId,
  onSelectJob,
  onUpdateSelectedJob,
  onAddJob,
  onDeleteJob,
  model,
  riskMode,
  mode,
  originIndex,
  maxReplayIndex,
  onModelChange,
  onRiskChange,
  onOriginIndexChange,
}: JobQueueRailProps) {
  const [adding, setAdding] = React.useState(false);
  const [newName, setNewName] = React.useState("Llama-8B LoRA");
  const [newPower, setNewPower] = React.useState(12.0);
  const [newDur, setNewDur] = React.useState(6);
  const [newDl, setNewDl] = React.useState(48);

  const selected = jobs.find((j) => j.id === selectedJobId) ?? jobs[0];

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    const id = `job-${Date.now()}`;
    onAddJob({
      id,
      name: newName.trim() || "Özel GPU İşi",
      clusterLabel: `${newPower.toFixed(1)} kW`,
      powerKw: Math.max(0.5, newPower),
      durationHours: newDur,
      deadlineHours: Math.max(newDl, newDur),
      policy: "pause_resume",
    });
    setAdding(false);
  };

  return (
    <aside
      aria-label="Veri merkezi GPU iş kuyruğu ve kontrol paneli"
      className="h-fit space-y-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4"
    >
      {/* Queue Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Server className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
          <h2 className="font-display text-sm font-semibold text-[var(--ink)]">
            GPU İş Kuyruğu ({jobs.length})
          </h2>
        </div>
        <Button
          size="sm"
          variant={adding ? "default" : "outline"}
          onClick={() => setAdding((v) => !v)}
          className="h-7 px-2 text-xs"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          Yeni İş
        </Button>
      </div>

      {/* Inline New Job Composer */}
      {adding && (
        <form
          onSubmit={handleCreate}
          className="space-y-2.5 rounded-lg border border-[var(--accent)] bg-[var(--surface-subtle)] p-3"
        >
          <div>
            <label htmlFor="new-job-name" className="block text-[11px] font-medium text-[var(--muted)]">
              İş Adı
            </label>
            <input
              id="new-job-name"
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="mt-1 h-8 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 text-xs text-[var(--ink)]"
            />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label htmlFor="new-job-kw" className="block text-[10px] text-[var(--muted)]">
                Güç (kW)
              </label>
              <input
                id="new-job-kw"
                type="number"
                min={0.5}
                step={0.5}
                value={newPower}
                onChange={(e) => setNewPower(Number(e.target.value) || 1)}
                className="mt-0.5 h-8 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 font-mono-num text-xs"
              />
            </div>
            <div>
              <label htmlFor="new-job-dur" className="block text-[10px] text-[var(--muted)]">
                Süre (s)
              </label>
              <input
                id="new-job-dur"
                type="number"
                min={1}
                max={24}
                value={newDur}
                onChange={(e) => setNewDur(Math.min(24, Math.max(1, Number(e.target.value) || 1)))}
                className="mt-0.5 h-8 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 font-mono-num text-xs"
              />
            </div>
            <div>
              <label htmlFor="new-job-dl" className="block text-[10px] text-[var(--muted)]">
                Deadline (s)
              </label>
              <input
                id="new-job-dl"
                type="number"
                min={6}
                max={72}
                value={newDl}
                onChange={(e) => setNewDl(Math.min(72, Math.max(newDur, Number(e.target.value) || 24)))}
                className="mt-0.5 h-8 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 font-mono-num text-xs"
              />
            </div>
          </div>
          <div className="flex justify-end gap-1.5 pt-1">
            <Button size="sm" variant="ghost" onClick={() => setAdding(false)} className="h-7 text-xs">
              İptal
            </Button>
            <Button type="submit" size="sm" variant="accent" className="h-7 text-xs">
              Kuyruğa Ekle
            </Button>
          </div>
        </form>
      )}

      {/* Selectable Queue List */}
      <ul className="space-y-2" aria-label="Planlanacak iş yükleri">
        {jobs.map((job) => {
          const isSel = job.id === selected.id;
          return (
            <li key={job.id}>
              <motion.div
                layout
                className={`group flex items-center justify-between gap-2 rounded-lg border px-3 py-2.5 transition-colors ${
                  isSel
                    ? "border-[var(--accent)] bg-[var(--accent-soft)]/45"
                    : "border-[var(--border)] bg-[var(--surface-subtle)]/40 hover:bg-[var(--surface-subtle)]"
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelectJob(job.id)}
                  className="flex flex-1 items-start gap-2.5 text-left cursor-pointer"
                >
                  <Cpu
                    className={`mt-0.5 h-4 w-4 shrink-0 ${
                      isSel ? "text-[var(--accent)]" : "text-[var(--muted)]"
                    }`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-[var(--ink)]">{job.name}</div>
                    <div className="mt-0.5 font-mono-num text-[10.5px] text-[var(--muted)]">
                      {job.powerKw.toFixed(1)} kW · {job.durationHours}s / {job.deadlineHours}s DL
                    </div>
                  </div>
                </button>

                {jobs.length > 1 && (
                  <button
                    type="button"
                    aria-label={`${job.name} işini kaldır`}
                    onClick={() => onDeleteJob(job.id)}
                    className="rounded p-1 text-[var(--muted)] opacity-60 transition-opacity hover:text-[var(--warn)] hover:opacity-100 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                )}
              </motion.div>
            </li>
          );
        })}
      </ul>

      <hr className="border-[var(--border)]" />

      {/* Selected Job Live Tuning Controls */}
      <div className="space-y-3">
        <div className="font-mono-num text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
          SEÇİLİ İŞ AYARLARI
        </div>

        <div className="space-y-0.5">
          <div className="flex justify-between text-xs">
            <span id="q-dur-lbl" className="text-[var(--muted)]">Çalışma Süresi</span>
            <span className="font-mono-num font-semibold text-[var(--ink)]">{selected.durationHours} saat</span>
          </div>
          <Slider
            aria-labelledby="q-dur-lbl"
            min={1}
            max={24}
            value={[selected.durationHours]}
            onValueChange={([v]) =>
              onUpdateSelectedJob({
                durationHours: v,
                deadlineHours: Math.max(selected.deadlineHours, v),
              })
            }
          />
        </div>

        <div className="space-y-0.5">
          <div className="flex justify-between text-xs">
            <span id="q-dl-lbl" className="text-[var(--muted)]">Son Teslim (Deadline)</span>
            <span className="font-mono-num font-semibold text-[var(--ink)]">{selected.deadlineHours} saat</span>
          </div>
          <Slider
            aria-labelledby="q-dl-lbl"
            min={Math.max(selected.durationHours, 6)}
            max={72}
            value={[selected.deadlineHours]}
            onValueChange={([v]) => onUpdateSelectedJob({ deadlineHours: v })}
          />
        </div>

        <div className="grid grid-cols-2 gap-1.5">
          {[
            { id: "pause_resume" as const, label: "Pause / Resume" },
            { id: "flexible_start" as const, label: "Flexible Start" },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              aria-pressed={selected.policy === opt.id}
              onClick={() => onUpdateSelectedJob({ policy: opt.id })}
              className={`rounded-md border px-2 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                selected.policy === opt.id
                  ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                  : "border-[var(--border)] bg-[var(--surface-subtle)]/50 text-[var(--muted)] hover:text-[var(--ink)]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-2 pt-1">
          <div className="space-y-1">
            <label htmlFor="q-model" className="block text-[10.5px] text-[var(--muted)]">
              Tahmin Modeli
            </label>
            <Select value={model} onValueChange={(v) => onModelChange(v as ForecastModel)}>
              <SelectTrigger id="q-model" className="h-8 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="cnn_lstm">CNN-LSTM</SelectItem>
                <SelectItem value="tft">TFT</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <label htmlFor="q-risk" className="block text-[10.5px] text-[var(--muted)]">
              Risk Sinyali
            </label>
            <Select value={riskMode} onValueChange={(v) => onRiskChange(v as RiskMode)}>
              <SelectTrigger id="q-risk" className="h-8 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="p50">P50 Medyan</SelectItem>
                <SelectItem value="p90">P90 Güvenli</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {mode === "replay" && (
          <div className="space-y-0.5 border-t border-[var(--border)] pt-2.5">
            <div className="flex justify-between text-xs">
              <span id="q-replay-lbl" className="text-[var(--muted)]">Test Günü (Tem–Ara 2025)</span>
              <span className="font-mono-num text-[var(--muted)]">#{originIndex}</span>
            </div>
            <Slider
              aria-labelledby="q-replay-lbl"
              min={0}
              max={maxReplayIndex}
              step={6}
              value={[originIndex]}
              onValueChange={([v]) => onOriginIndexChange(v)}
            />
          </div>
        )}
      </div>
    </aside>
  );
}
