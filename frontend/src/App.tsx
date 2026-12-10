import * as React from "react";
import { AnimatePresence, motion } from "motion/react";
import NumberFlow from "@number-flow/react";
import { Toaster, toast } from "sonner";
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Copy,
  Download,
  FileSpreadsheet,
  Moon,
  Pause,
  Play,
  Radio,
  RefreshCw,
  Search,
  Sun,
  Zap,
} from "lucide-react";
import {
  fetchHealth,
  fetchMetricsSummary,
  optimizeSchedule,
  type DataMode,
  type ForecastModel,
  type RiskMode,
  type ScheduleResponse,
} from "@/lib/api";
import { formatTrTime } from "@/lib/utils";
import { Button } from "@/components/ui/primitives";
import { TurkiyeGridMap } from "@/components/TurkiyeGridMap";
import { JobQueueRail, type QueuedJob } from "@/components/JobQueueRail";
import { CarbonChart } from "@/components/CarbonChart";
import { CarbonGradeBar } from "@/components/CarbonGradeBar";
import { ScheduleTable } from "@/components/ScheduleTable";
import { CommandMenu } from "@/components/CommandMenu";
import { BenchmarksDrawer } from "@/components/BenchmarksDrawer";

type MainView = "scheduler" | "results";

const INITIAL_JOBS: QueuedJob[] = [
  {
    id: "job-llm",
    name: "LLM-7B Fine-Tuning",
    clusterLabel: "8×H100 · PUE 1.2",
    powerKw: 7.8,
    durationHours: 6,
    deadlineHours: 48,
    policy: "pause_resume",
  },
  {
    id: "job-vision",
    name: "Vision Batch Eval",
    clusterLabel: "4×A100",
    powerKw: 3.2,
    durationHours: 4,
    deadlineHours: 24,
    policy: "flexible_start",
  },
  {
    id: "job-etl",
    name: "Gece ETL & Embedding",
    clusterLabel: "Batch Cluster",
    powerKw: 15.0,
    durationHours: 8,
    deadlineHours: 48,
    policy: "pause_resume",
  },
];

export default function App() {
  const [view, setView] = React.useState<MainView>("scheduler");
  const [jobs, setJobs] = React.useState<QueuedJob[]>(INITIAL_JOBS);
  const [selectedJobId, setSelectedJobId] = React.useState<string>(INITIAL_JOBS[0].id);

  const [mode, setMode] = React.useState<DataMode>("replay");
  const [model, setModel] = React.useState<ForecastModel>("cnn_lstm");
  const [riskMode, setRiskMode] = React.useState<RiskMode>("p50");
  const [originIndex, setOriginIndex] = React.useState<number>(3261);
  const [maxReplayIndex, setMaxReplayIndex] = React.useState<number>(3837);

  const [data, setData] = React.useState<ScheduleResponse | null>(null);
  const [metrics, setMetrics] = React.useState<Record<string, any> | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);

  const [cursorHour, setCursorHour] = React.useState<number | null>(null);
  const [isPlaying, setIsPlaying] = React.useState<boolean>(false);
  const [cmdOpen, setCmdOpen] = React.useState<boolean>(false);
  const [drawerOpen, setDrawerOpen] = React.useState<boolean>(false);
  const [theme, setTheme] = React.useState<"dark" | "light">("dark");

  const selectedJob = jobs.find((j) => j.id === selectedJobId) ?? jobs[0];

  React.useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  React.useEffect(() => {
    fetchHealth()
      .then((h) => {
        if (h.replay_origins_available > 0) setMaxReplayIndex(h.replay_origins_available - 1);
      })
      .catch(() => {});
    fetchMetricsSummary().then(setMetrics).catch(() => {});
  }, []);

  React.useEffect(() => {
    if (!isPlaying) return;
    const timer = window.setInterval(() => {
      setCursorHour((prev) => {
        const next = prev === null ? 0 : prev + 1;
        if (next >= 72) {
          setIsPlaying(false);
          return 0;
        }
        return next;
      });
    }, 180);
    return () => window.clearInterval(timer);
  }, [isPlaying]);

  const fetchSchedule = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await optimizeSchedule(
          {
            duration_hours: selectedJob.durationHours,
            deadline_hours: Math.max(selectedJob.deadlineHours, selectedJob.durationHours),
            power_kw: selectedJob.powerKw,
            policy: selectedJob.policy,
            risk_mode: riskMode,
            min_block_hours: Math.min(2, selectedJob.durationHours),
            pause_overhead_pct: 0.02,
            model,
            mode,
            origin_index: mode === "replay" ? originIndex : null,
          },
          signal
        );
        setData(res);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "API bağlantısı kurulamadı");
      } finally {
        setLoading(false);
      }
    },
    [
      selectedJob.durationHours,
      selectedJob.deadlineHours,
      selectedJob.powerKw,
      selectedJob.policy,
      riskMode,
      model,
      mode,
      originIndex,
    ]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      fetchSchedule(controller.signal);
    }, 100);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [fetchSchedule]);

  const updateSelectedJob = (patch: Partial<QueuedJob>) => {
    setJobs((prev) => prev.map((j) => (j.id === selectedJob.id ? { ...j, ...patch } : j)));
  };

  const addJob = (job: QueuedJob) => {
    setJobs((prev) => [job, ...prev]);
    setSelectedJobId(job.id);
    toast.success(`"${job.name}" iş kuyruğuna eklendi`);
  };

  const deleteJob = (id: string) => {
    setJobs((prev) => {
      const next = prev.filter((j) => j.id !== id);
      if (id === selectedJobId && next.length > 0) setSelectedJobId(next[0].id);
      return next;
    });
    toast.info("İş kuyruktan kaldırıldı");
  };

  const handleExportCsv = () => {
    if (!data) return;
    const rows = [
      ["job_name", "hour_offset", "timestamp_utc3", "p10_gco2_kwh", "p50_gco2_kwh", "p90_gco2_kwh", "actual_gco2_kwh"],
      ...data.schedule.active_hours.map((h) => [
        selectedJob.name,
        h,
        data.forecast.timestamps[h],
        data.forecast.p10[h],
        data.forecast.p50[h],
        data.forecast.p90[h],
        data.forecast.actual ? data.forecast.actual[h] : "",
      ]),
    ];
    const blob = new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `volt_ankara_${selectedJob.id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Çalışma planı CSV indirildi");
  };

  const handleExportJson = () => {
    if (!data) return;
    const blob = new Blob(
      [
        JSON.stringify(
          {
            datacenter: "TR-ANK-01",
            job: selectedJob,
            origin_time: data.origin_time,
            source: data.source,
            model: data.model,
            risk_mode: data.risk_mode,
            schedule: data.schedule,
            emissions_predicted: data.emissions_predicted,
            emissions_actual: data.emissions_actual,
          },
          null,
          2
        ),
      ],
      { type: "application/json" }
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `volt_ankara_report_${selectedJob.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Emisyon raporu JSON indirildi");
  };

  const handleCopyCurl = () => {
    const cmd = `curl -s "http://127.0.0.1:8088/emissions/forecasts/current?location=TR&model=${model}&mode=${mode}"`;
    navigator.clipboard.writeText(cmd);
    toast.success("GSF Carbon Aware SDK uyumlu cURL kopyalandı");
  };

  const primaryStats = data?.emissions_actual ?? data?.emissions_predicted;
  const activeHours = data?.schedule.active_hours ?? [];
  const immHours = Array.from({ length: selectedJob.durationHours }, (_, i) => i);
  const refCurve = data?.forecast.actual ?? data?.forecast.p50 ?? [];
  const avgOf = (arr: number[], idxs: number[]) =>
    arr.length ? idxs.reduce((s, h) => s + (arr[h] ?? 0), 0) / Math.max(idxs.length, 1) : 434;

  const immediateCi = avgOf(refCurve, immHours);
  const scheduledCi = avgOf(refCurve, activeHours);
  const p10Kg = data
    ? (activeHours.reduce((s, h) => s + data.forecast.p10[h], 0) * selectedJob.powerKw) / 1000
    : 0;
  const p90Kg = data
    ? (activeHours.reduce((s, h) => s + data.forecast.p90[h], 0) * selectedJob.powerKw) / 1000
    : 0;

  // Live synced Ankara GPU Cluster telemetry (right-top card)
  const snap = data?.forecast.grid_snapshot;
  const curIdx = cursorHour ?? 0;
  const isGpuActive = activeHours.includes(curIdx);
  const liveCi =
    data
      ? cursorHour !== null
        ? data.forecast.p50[curIdx]
        : (snap?.carbon_intensity ?? data.forecast.p50[0])
      : 434;
  const ciColor = liveCi < 390 ? "var(--accent)" : liveCi < 450 ? "var(--solar)" : "var(--warn)";
  const ciLabel = liveCi < 390 ? "TEMİZ ŞEBEKE" : liveCi < 450 ? "DENGELİ" : "FOSİL PİK";
  const ringR = 30;
  const ringC = 2 * Math.PI * ringR;
  const ringDash = ringC * (1 - Math.max(0.08, Math.min(1, (liveCi - 180) / 420)));

  const m1 = metrics?.m1_validation?.overall;
  const hfStress = metrics?.phase4_dl_and_stress_test?.historical_forecast_stress_test;
  const shap24 = metrics?.shap_top_features?.h24_top10 ?? [];
  const shap72 = metrics?.shap_top_features?.h72_top10 ?? [];
  const simHf = metrics?.phase5_scheduler_simulation?.historical_forecast_simulation;

  const immKg = primaryStats?.immediate_kgco2 ?? 1;
  const schKg = primaryStats?.scheduled_kgco2 ?? 1;
  const barRatio = Math.max(12, Math.min(100, (schKg / Math.max(immKg, 0.01)) * 100));

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <a
        href="#main-content"
        className="visually-hidden fixed left-3 top-3 z-50 rounded-md bg-[var(--ink)] px-3 py-2 text-xs font-medium text-[var(--bg)]"
      >
        Ana içeriğe geç
      </a>

      <Toaster position="bottom-right" richColors closeButton />

      {/* Crisp Top Bar */}
      <header className="sticky top-0 z-30 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur-xs">
        <div className="mx-auto flex h-13 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[var(--accent-soft)] text-[var(--accent)]">
              <Zap className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="leading-tight">
              <h1 className="font-display text-sm font-bold tracking-tight text-[var(--ink)]">
                VOLT // ANKARA
              </h1>
              <p className="hidden text-[10.5px] text-[var(--muted)] sm:block">
                Türkiye Şebekesi Karbon Duyarlı AI Veri Merkezi
              </p>
            </div>
          </div>

          <nav
            aria-label="Ana görünümler"
            className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5"
          >
            <button
              type="button"
              aria-current={view === "scheduler" ? "page" : undefined}
              onClick={() => setView("scheduler")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                view === "scheduler"
                  ? "bg-[var(--surface)] text-[var(--ink)] shadow-xs"
                  : "text-[var(--muted)] hover:text-[var(--ink)]"
              }`}
            >
              <Activity className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />
              Kokpit &amp; Zamanlayıcı
            </button>
            <button
              type="button"
              aria-current={view === "results" ? "page" : undefined}
              onClick={() => setView("results")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                view === "results"
                  ? "bg-[var(--surface)] text-[var(--ink)] shadow-xs"
                  : "text-[var(--muted)] hover:text-[var(--ink)]"
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
              Detaylı Sonuçlar (M1–M4)
            </button>
          </nav>

          <div className="flex items-center gap-1.5">
            <div
              role="group"
              aria-label="Veri kaynağı"
              className="hidden rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5 md:inline-flex"
            >
              <button
                type="button"
                aria-pressed={mode === "live"}
                onClick={() => {
                  setIsPlaying(false);
                  setCursorHour(null);
                  setMode("live");
                  toast.info("Canlı EPİAŞ + Open-Meteo verisi çekiliyor");
                }}
                className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "live"
                    ? "bg-[var(--surface)] text-[var(--ink)] shadow-xs"
                    : "text-[var(--muted)] hover:text-[var(--ink)]"
                }`}
              >
                <Radio className="h-3 w-3 text-[var(--accent)]" aria-hidden="true" />
                Canlı
              </button>
              <button
                type="button"
                aria-pressed={mode === "replay"}
                onClick={() => {
                  setIsPlaying(false);
                  setCursorHour(null);
                  setMode("replay");
                }}
                className={`rounded px-2 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "replay"
                    ? "bg-[var(--surface)] text-[var(--ink)] shadow-xs"
                    : "text-[var(--muted)] hover:text-[var(--ink)]"
                }`}
              >
                2025 Replay
              </button>
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={() => setCmdOpen(true)}
              aria-label="Hızlı komut menüsünü aç"
              className="hidden h-8 sm:inline-flex"
            >
              <Search className="h-3.5 w-3.5 text-[var(--muted)]" aria-hidden="true" />
              <kbd className="font-mono-num text-[10px] text-[var(--muted)]">Ctrl K</kbd>
            </Button>

            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              aria-label={theme === "dark" ? "Açık temaya geç" : "Koyu temaya geç"}
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
            </Button>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="mx-auto max-w-7xl space-y-4 px-4 py-4 sm:px-6">
        {error && (
          <div role="alert" className="flex items-center justify-between rounded-lg border border-[var(--warn)] bg-[var(--surface)] p-3 text-sm">
            <span className="text-[var(--warn)]">{error}</span>
            <Button size="sm" onClick={() => fetchSchedule()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Tekrar Dene
            </Button>
          </div>
        )}

        <AnimatePresence mode="wait">
          {/* ==================== VIEW 1: UNIFIED ABOVE-THE-FOLD COCKPIT ==================== */}
          {view === "scheduler" && (
            <motion.div
              key="view-scheduler"
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
              className="space-y-4"
            >
              {/* Compact Executive Decision Strip with Visual Before/After Bar */}
              <section
                aria-label="Anlık karbon optimizasyon kararı"
                className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3.5 sm:px-5"
              >
                <div className="grid grid-cols-1 items-center gap-4 lg:grid-cols-[1.4fr_1fr]">
                  <div className="space-y-2">
                    <h2 className="font-display text-lg font-bold leading-snug tracking-tight text-[var(--ink)] sm:text-xl">
                      {data && data.schedule.wait_hours > 0 ? (
                        <>
                          <span className="text-[var(--accent)]">{selectedJob.name}</span> işini{" "}
                          <span className="underline decoration-[var(--accent)] decoration-2 underline-offset-4">
                            {data.schedule.wait_hours} saat ertele
                          </span>{" "}
                          ({formatTrTime(data.schedule.active_timestamps[0])}) →{" "}
                          <span className="text-[var(--accent)]">
                            %{(primaryStats?.savings_pct ?? 0).toFixed(1)} daha az CO2
                          </span>
                        </>
                      ) : (
                        <>
                          Şebeke şu an temiz —{" "}
                          <span className="text-[var(--accent)]">{selectedJob.name}</span> hemen başlatılabilir
                        </>
                      )}
                    </h2>

                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="accent"
                        size="sm"
                        className="h-8"
                        onClick={() => {
                          if (!isPlaying && (cursorHour === null || cursorHour >= 71)) setCursorHour(0);
                          setIsPlaying((p) => !p);
                        }}
                      >
                        {isPlaying ? (
                          <>
                            <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                            Durdur
                          </>
                        ) : (
                          <>
                            <Play className="h-3.5 w-3.5" aria-hidden="true" />
                            72 Saati Canlı İzle
                          </>
                        )}
                      </Button>

                      <Button variant="outline" size="sm" className="h-8" onClick={() => setView("results")}>
                        Detaylı Sonuçlar (M1–M4)
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>

                      <span className="inline-flex items-center gap-1 font-mono-num text-[11px] text-[var(--accent)]">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Deadline {data?.schedule.completion_hour ?? 0}s / {selectedJob.deadlineHours}s (%100)
                      </span>
                    </div>
                  </div>

                  {/* Visual Immediate vs Scheduled Emission Comparison Bar */}
                  <div className="space-y-2 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/65 px-3.5 py-2.5">
                    <div className="flex items-baseline justify-between">
                      <span className="text-[11px] font-medium text-[var(--muted)]">
                        Hemen Başlat vs VOLT Planı
                      </span>
                      <span className="font-mono-num text-sm font-bold text-[var(--accent)]">
                        <NumberFlow
                          value={primaryStats ? -primaryStats.savings_pct : 0}
                          format={{ minimumFractionDigits: 1, maximumFractionDigits: 1 }}
                          suffix="%"
                        />{" "}
                        <span className="text-[11px] font-normal text-[var(--muted)]">
                          (-<NumberFlow value={primaryStats?.saved_kgco2 ?? 0} format={{ minimumFractionDigits: 2, maximumFractionDigits: 2 }} suffix=" kg" />)
                        </span>
                      </span>
                    </div>

                    <div className="space-y-1.5 font-mono-num text-[11px]">
                      <div className="flex items-center gap-2">
                        <span className="w-12 text-[var(--muted)]">Hemen</span>
                        <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-[var(--surface)]">
                          <div className="h-full w-full rounded-full bg-[var(--baseline)]/55" />
                        </div>
                        <span className="w-14 text-right text-[var(--muted)]">
                          {(primaryStats?.immediate_kgco2 ?? 0).toFixed(1)} kg
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        <span className="w-12 font-semibold text-[var(--accent)]">Planlı</span>
                        <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-[var(--surface)]">
                          <motion.div
                            initial={false}
                            animate={{ width: `${barRatio}%` }}
                            transition={{ type: "spring", stiffness: 130, damping: 20 }}
                            className="h-full rounded-full bg-[var(--accent)]"
                          />
                        </div>
                        <span className="w-14 text-right font-semibold text-[var(--ink)]">
                          <NumberFlow
                            value={primaryStats?.scheduled_kgco2 ?? 0}
                            format={{ minimumFractionDigits: 1, maximumFractionDigits: 1 }}
                            suffix=" kg"
                          />
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              {/* Unified Above-the-Fold Cockpit Grid: Map + Waveform (Left 66%) | Live GPU Rack + Queue (Right 34%) */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.95fr)_335px]">
                {/* LEFT: Real Geographic Turkiye Map seamlessly stacked over Interactive 72h Waveform */}
                <div className="min-w-0 space-y-4">
                  {data ? (
                    <TurkiyeGridMap
                      data={data}
                      jobName={selectedJob.name}
                      powerKw={selectedJob.powerKw}
                      cursorHour={cursorHour}
                      isPlaying={isPlaying}
                    />
                  ) : (
                    <div
                      aria-busy="true"
                      className="h-[260px] animate-pulse rounded-xl border border-[var(--border)] bg-[var(--surface)]"
                    />
                  )}

                  {loading && !data ? (
                    <div
                      aria-busy="true"
                      className="h-[280px] animate-pulse rounded-xl border border-[var(--border)] bg-[var(--surface)]"
                    />
                  ) : (
                    data && (
                      <CarbonChart
                        data={data}
                        durationHours={selectedJob.durationHours}
                        deadlineHours={selectedJob.deadlineHours}
                        cursorHour={cursorHour}
                        onCursorChange={setCursorHour}
                        isPlaying={isPlaying}
                        onTogglePlay={() => {
                          if (!isPlaying && (cursorHour === null || cursorHour >= 71)) setCursorHour(0);
                          setIsPlaying((p) => !p);
                        }}
                        onResetPlay={() => {
                          setIsPlaying(false);
                          setCursorHour(null);
                        }}
                      />
                    )
                  )}

                  {data && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs">
                      <span className="font-mono-num text-[var(--muted)]">
                        P10–P90 Güven Aralığı:{" "}
                        <strong className="text-[var(--ink)]">
                          {p10Kg.toFixed(1)}–{p90Kg.toFixed(1)} kg CO2
                        </strong>{" "}
                        · {data.schedule.energy_kwh} kWh · {data.schedule.num_pauses} duraklama
                      </span>
                      <div className="flex items-center gap-1">
                        <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={handleCopyCurl}>
                          <Copy className="h-3 w-3" aria-hidden="true" />
                          GSF API
                        </Button>
                        <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={handleExportCsv}>
                          <FileSpreadsheet className="h-3 w-3" aria-hidden="true" />
                          CSV
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 px-2.5 text-xs" onClick={handleExportJson}>
                          <Download className="h-3 w-3" aria-hidden="true" />
                          JSON
                        </Button>
                      </div>
                    </div>
                  )}
                </div>

                {/* RIGHT: Live Ankara GPU Cluster Pod + Interactive Job Queue */}
                <div className="space-y-4">
                  {/* Live Ankara AI Cluster & Carbon Dial Pod */}
                  <section
                    aria-label="Ankara AI veri merkezi canlı durumu"
                    className="rounded-xl border bg-[var(--surface)] p-4 transition-colors"
                    style={{ borderColor: isGpuActive ? "var(--accent)" : "var(--border)" }}
                  >
                    <div className="flex items-center justify-between gap-3">
                      {/* Radial Carbon Ring Gauge */}
                      <div className="relative flex h-20 w-20 shrink-0 flex-col items-center justify-center">
                        <svg width="80" height="80" viewBox="0 0 80 80" className="absolute -rotate-90" aria-hidden="true">
                          <circle cx="40" cy="40" r={ringR} fill="none" stroke="var(--surface-subtle)" strokeWidth="5.5" />
                          <motion.circle
                            cx="40"
                            cy="40"
                            r={ringR}
                            fill="none"
                            stroke={ciColor}
                            strokeWidth="5.5"
                            strokeLinecap="round"
                            strokeDasharray={ringC}
                            initial={false}
                            animate={{ strokeDashoffset: ringDash }}
                            transition={{ type: "spring", stiffness: 95, damping: 18 }}
                          />
                        </svg>
                        <span className="font-mono-num text-base font-bold leading-none text-[var(--ink)]">
                          <NumberFlow value={Math.round(liveCi)} />
                        </span>
                        <span className="mt-0.5 font-mono-num text-[8.5px] text-[var(--muted)]">g/kWh</span>
                      </div>

                      <div className="min-w-0 flex-1 space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-mono-num text-[10px] font-semibold" style={{ color: ciColor }}>
                            {ciLabel}
                          </span>
                          <span
                            className="rounded px-1.5 py-0.5 font-mono-num text-[10px] font-semibold"
                            style={{
                              backgroundColor: isGpuActive ? "var(--accent-soft)" : "var(--surface-subtle)",
                              color: isGpuActive ? "var(--accent)" : "var(--muted)",
                            }}
                          >
                            {isGpuActive ? "GPU AKTİF" : "BEKLEMEDE"}
                          </span>
                        </div>
                        <div className="truncate text-xs font-semibold text-[var(--ink)]">
                          TR-ANK-01 · {selectedJob.name}
                        </div>
                        {snap && (
                          <div className="space-y-1">
                            <div className="flex justify-between font-mono-num text-[10px]">
                              <span className="text-[var(--accent)]">Yenilenebilir %{snap.renewable_share_pct}</span>
                              <span className="text-[var(--warn)]">Fosil %{snap.fossil_share_pct}</span>
                            </div>
                            <div className="flex h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                              <div className="h-full bg-[var(--accent)]" style={{ width: `${snap.renewable_share_pct}%` }} />
                              <div className="h-full bg-[var(--warn)]/75" style={{ width: `${snap.fossil_share_pct}%` }} />
                            </div>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* 8xGPU Rack Blade Bars */}
                    <div className="mt-3 grid grid-cols-8 gap-1.5" aria-hidden="true">
                      {Array.from({ length: 8 }).map((_, b) => (
                        <div
                          key={b}
                          className="flex h-8 flex-col justify-end overflow-hidden rounded border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5"
                        >
                          <motion.div
                            initial={false}
                            animate={{
                              height: isGpuActive ? `${58 + ((b * 19 + curIdx * 13) % 38)}%` : "14%",
                              opacity: isGpuActive ? 1 : 0.35,
                            }}
                            transition={{ type: "spring", stiffness: 170, damping: 18 }}
                            className="w-full rounded-[2px]"
                            style={{ backgroundColor: isGpuActive ? "var(--accent)" : "var(--muted)" }}
                          />
                        </div>
                      ))}
                    </div>
                  </section>

                  {/* Interactive GPU Job Queue */}
                  <JobQueueRail
                    jobs={jobs}
                    selectedJobId={selectedJob.id}
                    onSelectJob={(id) => {
                      setSelectedJobId(id);
                      setIsPlaying(false);
                      setCursorHour(null);
                    }}
                    onUpdateSelectedJob={updateSelectedJob}
                    onAddJob={addJob}
                    onDeleteJob={deleteJob}
                    model={model}
                    riskMode={riskMode}
                    mode={mode}
                    originIndex={originIndex}
                    maxReplayIndex={maxReplayIndex}
                    onModelChange={setModel}
                    onRiskChange={setRiskMode}
                    onOriginIndexChange={setOriginIndex}
                  />
                </div>
              </div>
            </motion.div>
          )}

          {/* ==================== VIEW 2: ALL DETAILED RESULTS (M1–M4) ==================== */}
          {view === "results" && (
            <motion.div
              key="view-results"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
              className="space-y-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
                <div>
                  <h2 className="font-display text-xl font-bold text-[var(--ink)]">
                    Detaylı Sonuçlar &amp; Doğrulama Raporu (M1 – M4)
                  </h2>
                  <p className="text-xs text-[var(--muted)]">
                    Seçili iş ({selectedJob.name}) için karbon sınıfı + saatlik plan ve 2023–2025 görülmemiş test seti bilimsel sonuçları
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => setView("scheduler")}>
                  ← Kokpite Dön
                </Button>
              </div>

              {data && (
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                  <CarbonGradeBar immediateCi={immediateCi} scheduledCi={scheduledCi} />
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between">
                      <h3 className="font-display text-sm font-semibold text-[var(--ink)]">
                        Planlanan Aktif Saatler ({activeHours.length}s)
                      </h3>
                      <div className="flex gap-1.5">
                        <Button size="sm" variant="outline" onClick={handleExportCsv}>
                          CSV
                        </Button>
                        <Button size="sm" variant="accent" onClick={handleExportJson}>
                          JSON
                        </Button>
                      </div>
                    </div>
                    <ScheduleTable data={data} />
                  </div>
                </div>
              )}

              {m1 && (
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <div className="text-xs text-[var(--muted)]">M1 · Electricity Maps Farkı</div>
                    <div className="font-mono-num mt-1 text-2xl font-bold text-[var(--accent)]">
                      +{m1.average_difference_pct}%
                    </div>
                    <div className="text-[11px] text-[var(--muted)]">26.301 saat · r = {m1.pearson_r}</div>
                  </div>
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <div className="text-xs text-[var(--muted)]">M2 · Naive&apos;e Göre RMSE</div>
                    <div className="font-mono-num mt-1 text-2xl font-bold text-[var(--accent)]">
                      -%51,5
                    </div>
                    <div className="text-[11px] text-[var(--muted)]">LightGBM &amp; XGBoost (hedef &gt;%20)</div>
                  </div>
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <div className="text-xs text-[var(--muted)]">M3 · Gerçekçi 72s MAPE</div>
                    <div className="font-mono-num mt-1 text-2xl font-bold text-[var(--ink)]">
                      %3,8–4,5
                    </div>
                    <div className="text-[11px] text-[var(--muted)]">CQR TFT PI80 kapsama %81,0</div>
                  </div>
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <div className="text-xs text-[var(--muted)]">M4 · 48s CO2 Tasarrufu</div>
                    <div className="font-mono-num mt-1 text-2xl font-bold text-[var(--accent)]">
                      -%9,9
                    </div>
                    <div className="text-[11px] text-[var(--muted)]">%85,8 Oracle · %100 Deadline</div>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                {hfStress && (
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <h3 className="font-display text-sm font-semibold text-[var(--ink)]">
                      Model Karşılaştırması — Gerçekçi Hava Tahmini (Historical Forecast)
                    </h3>
                    <p className="mt-0.5 text-xs text-[var(--muted)]">
                      Görülmemiş Temmuz–Aralık 2025 test seti (MAPE % / RMSE gCO2eq/kWh)
                    </p>
                    <div className="mt-3 overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-[var(--border)] font-mono-num text-[10.5px] text-[var(--muted)]">
                          <tr>
                            <th scope="col" className="py-2">Model</th>
                            <th scope="col" className="py-2">24 saat</th>
                            <th scope="col" className="py-2">48 saat</th>
                            <th scope="col" className="py-2">72 saat</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--border)] font-mono-num">
                          {(["lightgbm", "xgboost", "cnn_lstm", "tft"] as const).map((k) => (
                            <tr key={k}>
                              <th scope="row" className="py-2.5 font-sans font-semibold uppercase text-[var(--ink)]">
                                {k.replace("_", "-")}
                              </th>
                              {(["24h", "48h", "72h"] as const).map((h) => (
                                <td key={h} className="py-2.5">
                                  <strong>%{hfStress[k][h].mape_pct}</strong>{" "}
                                  <span className="text-[var(--muted)]">({hfStress[k][h].rmse})</span>
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {simHf && (
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <h3 className="font-display text-sm font-semibold text-[var(--ink)]">
                      Şebeke Pik Sıçraması Önleme (24 × 6s GPU İşi, 48s Deadline)
                    </h3>
                    <p className="mt-0.5 text-xs text-[var(--muted)]">
                      Saatlik kapasite sınırı ile şebeke aşırı yükünü önlerken karbon tasarrufunu koruma
                    </p>
                    <div className="mt-4 space-y-3">
                      {[
                        { key: "uncapped_24", label: "Sınırsız (Uncapped)", color: "var(--warn)" },
                        { key: "capped_8", label: "Cap = 8 iş/saat (-%67 pik)", color: "var(--accent)" },
                        { key: "capped_4", label: "Cap = 4 iş/saat (-%83 pik)", color: "var(--wind)" },
                      ].map((row) => {
                        const d = simHf.capacity_cap_demo[row.key];
                        return (
                          <div key={row.key} className="space-y-1">
                            <div className="flex justify-between font-mono-num text-xs">
                              <span className="text-[var(--ink)]">{row.label}</span>
                              <span>
                                Zirve <strong>{d.peak_hourly_jobs}</strong> ·{" "}
                                <strong className="text-[var(--accent)]">-%{d.co2_savings_pct} CO2</strong>
                              </span>
                            </div>
                            <div className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                              <div
                                className="h-full rounded-full"
                                style={{ width: `${(d.peak_hourly_jobs / 24) * 100}%`, backgroundColor: row.color }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                {[
                  { title: "24 Saat Tahmini — En Etkili 6 Öznitelik (SHAP)", items: shap24.slice(0, 6) },
                  { title: "72 Saat Tahmini — En Etkili 6 Öznitelik (SHAP)", items: shap72.slice(0, 6) },
                ].map((grp) => {
                  const maxV = Math.max(...grp.items.map((x: any) => x.mean_abs_shap), 1);
                  return (
                    <div key={grp.title} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                      <h3 className="mb-3 font-display text-sm font-semibold text-[var(--ink)]">{grp.title}</h3>
                      <div className="space-y-2.5">
                        {grp.items.map((it: any) => (
                          <div key={it.feature} className="space-y-1">
                            <div className="flex justify-between font-mono-num text-xs">
                              <span className="text-[var(--ink)]">{it.feature}</span>
                              <span className="text-[var(--muted)]">{it.mean_abs_shap.toFixed(2)} g/kWh</span>
                            </div>
                            <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                              <div
                                className="h-full rounded-full bg-[var(--accent)]"
                                style={{ width: `${(it.mean_abs_shap / maxV) * 100}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      <footer className="mt-6 border-t border-[var(--border)] py-3.5 text-center font-mono-num text-[11px] text-[var(--muted)]">
        VOLT // ANKARA · TÜRKİYE ULUSAL ŞEBEKESİ (TR) · EPİAŞ + OPEN-METEO · GSF CARBON AWARE SDK
      </footer>

      <CommandMenu
        open={cmdOpen}
        onOpenChange={setCmdOpen}
        onModeChange={setMode}
        onModelChange={setModel}
        onPolicyChange={(p) => updateSelectedJob({ policy: p })}
        onRiskChange={setRiskMode}
        onPresetSelect={(id) => {
          const map: Record<string, string> = { h100: "job-llm", a100: "job-vision", etl: "job-etl" };
          if (map[id]) setSelectedJobId(map[id]);
        }}
        onOpenBenchmarks={() => setView("results")}
        onExportCsv={handleExportCsv}
        onExportJson={handleExportJson}
      />

      <BenchmarksDrawer open={drawerOpen} onOpenChange={setDrawerOpen} />
    </div>
  );
}
