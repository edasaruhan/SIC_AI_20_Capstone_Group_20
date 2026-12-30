import * as React from "react";
import { AnimatePresence, motion } from "motion/react";
import NumberFlow from "@number-flow/react";
import { Toaster, toast } from "sonner";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Box,
  Copy,
  Layers,
  Moon,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  Radio,
  RefreshCw,
  Scale,
  Server,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sun,
  Terminal,
  X,
  Zap,
} from "lucide-react";
import {
  exportScheduleManifests,
  fetchAdvancedMetrics,
  fetchGreenCertificate,
  fetchHealth,
  fetchMetricsSummary,
  optimizeSchedule,
  type DataMode,
  type ExportManifestResponse,
  type ForecastModel,
  type RiskMode,
  type ScheduleResponse,
  type SchedulingPolicy,
} from "@/lib/api";
import { cn, formatTrTime } from "@/lib/utils";
import { DataCenter3DScene } from "@/components/DataCenter3DScene";
import { DataCenterArchitecturalStage } from "@/components/DataCenterArchitecturalStage";
import type { RackState, SimulatedRack } from "@/components/DataCenterFloor";
import { RackElevationInspector } from "@/components/RackElevationInspector";
import { CarbonPtfChart } from "@/components/CarbonPtfChart";
import { AdvancedEvidenceView } from "@/components/AdvancedEvidenceView";

type AppView = "studio3d" | "blueprint2d" | "evidence";
type CaseId = "winwin" | "carbon_trap" | "rebound" | "custom";
type InspectorTab = "rack" | "chart" | "export";

interface CasePreset {
  id: CaseId;
  code: string;
  shortTitle: string;
  title: string;
  summary: string;
  alpha: number;
  duration: number;
  deadline: number;
  powerKw: number;
  policy: SchedulingPolicy;
}

const CASES: CasePreset[] = [
  {
    id: "winwin",
    code: "01",
    shortTitle: "Kazan-Kazan",
    title: "Kazan-Kazan Pareto (α = 0.70)",
    summary: "Karbon + EPİAŞ PTF birlikte optimize edilir; eğitim kabinleri temiz ve ucuz saatlere kayar.",
    alpha: 0.7,
    duration: 6,
    deadline: 48,
    powerKw: 120.0,
    policy: "pause_resume",
  },
  {
    id: "carbon_trap",
    code: "02",
    shortTitle: "Karbon Tuzağı",
    title: "Sadece Karbon Tuzağı (α = 1.00)",
    summary: "Akşam 19:00 hidro saatleri temizdir ama EPİAŞ PTF pik yaptığı için elektrik faturası +%10,5 artar.",
    alpha: 1.0,
    duration: 6,
    deadline: 48,
    powerKw: 120.0,
    policy: "pause_resume",
  },
  {
    id: "rebound",
    code: "03",
    shortTitle: "Rebound",
    title: "Rebound Şoku & Kapasite Sınırı",
    summary: "24 iş aynı temiz saate yığılırsa trafo %98 pik yapar; ClusterCapacityCap yükü %67 yumuşatır.",
    alpha: 0.7,
    duration: 6,
    deadline: 48,
    powerKw: 120.0,
    policy: "flexible_start",
  },
  {
    id: "custom",
    code: "04",
    shortTitle: "Özel & Slurm",
    title: "Özel İş & Slurm / K8s Çıktısı",
    summary: "Kendi kabin gücünü, süreni ve α dengeni ayarla; tek tıkla sbatch veya CronJob YAML kopyala.",
    alpha: 0.7,
    duration: 6,
    deadline: 48,
    powerKw: 120.0,
    policy: "pause_resume",
  },
];

function computeBatchHours(p50: number[], ptf: number[], alpha: number): number[] {
  const n = Math.min(24, p50.length, ptf.length);
  if (n < 4) return [0, 1, 2, 3];
  const ciWin = p50.slice(0, n);
  const ptfWin = ptf.slice(0, n);
  const ciMin = Math.min(...ciWin);
  const ciRng = Math.max(Math.max(...ciWin) - ciMin, 1);
  const ptfMin = Math.min(...ptfWin);
  const ptfRng = Math.max(Math.max(...ptfWin) - ptfMin, 1);
  const scores = ciWin.map(
    (c, i) => alpha * ((c - ciMin) / ciRng) + (1 - alpha) * ((ptfWin[i] - ptfMin) / ptfRng)
  );
  let bestStart = 0;
  let bestSum = Infinity;
  for (let s = 0; s <= n - 4; s++) {
    const sum = scores[s] + scores[s + 1] + scores[s + 2] + scores[s + 3];
    if (sum < bestSum) {
      bestSum = sum;
      bestStart = s;
    }
  }
  return [bestStart, bestStart + 1, bestStart + 2, bestStart + 3];
}

export default function App() {
  const [view, setView] = React.useState<AppView>("studio3d");
  const [caseId, setCaseId] = React.useState<CaseId>("winwin");
  const [theme, setTheme] = React.useState<"light" | "dark">("light");

  // Precision slide-over drawer (closed by default so 3D architectural stage breathes edge-to-edge!)
  const [drawerOpen, setDrawerOpen] = React.useState<boolean>(false);
  const [inspectorTab, setInspectorTab] = React.useState<InspectorTab>("rack");

  // Simulation parameters
  const [mode, setMode] = React.useState<DataMode>("replay");
  const [model, setModel] = React.useState<ForecastModel>("cnn_lstm");
  const [riskMode, setRiskMode] = React.useState<RiskMode>("p50");
  const [alpha, setAlpha] = React.useState<number>(0.7);
  const [duration, setDuration] = React.useState<number>(6);
  const [deadline, setDeadline] = React.useState<number>(48);
  const [powerKw, setPowerKw] = React.useState<number>(120.0);
  const [policy, setPolicy] = React.useState<SchedulingPolicy>("pause_resume");
  const [originIndex, setOriginIndex] = React.useState<number>(3261);
  const [maxReplayIndex, setMaxReplayIndex] = React.useState<number>(3837);
  const [capEnabled, setCapEnabled] = React.useState<boolean>(true);

  // Interactive floor & timeline state
  const [activeHour, setActiveHour] = React.useState<number>(0);
  const [isPlaying, setIsPlaying] = React.useState<boolean>(false);
  const [selectedRackId, setSelectedRackId] = React.useState<string>("B-01");
  const [exportTab, setExportTab] = React.useState<"slurm" | "k8s" | "cert">("slurm");

  // API state
  const [data, setData] = React.useState<ScheduleResponse | null>(null);
  const [manifests, setManifests] = React.useState<ExportManifestResponse | null>(null);
  const [certificate, setCertificate] = React.useState<Record<string, any> | null>(null);
  const [metrics, setMetrics] = React.useState<Record<string, any> | null>(null);
  const [advanced, setAdvanced] = React.useState<Record<string, any> | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);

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
    fetchAdvancedMetrics().then(setAdvanced).catch(() => {});
  }, []);

  // Playback across 48h timeline
  React.useEffect(() => {
    if (!isPlaying) return;
    const id = window.setInterval(() => {
      setActiveHour((h) => (h >= 47 ? 0 : h + 1));
    }, 650);
    return () => window.clearInterval(id);
  }, [isPlaying]);

  const selectCase = (id: CaseId) => {
    const preset = CASES.find((c) => c.id === id);
    if (!preset) return;
    setCaseId(id);
    setAlpha(preset.alpha);
    setDuration(preset.duration);
    setDeadline(preset.deadline);
    setPowerKw(preset.powerKw);
    setPolicy(preset.policy);
    if (id === "rebound") {
      setCapEnabled(false);
    } else {
      setCapEnabled(true);
    }
    if (id === "custom") {
      setInspectorTab("export");
      setDrawerOpen(true);
    }
    toast.info(preset.title, { description: preset.summary });
  };

  const handleSelectRack = (id: string) => {
    setSelectedRackId(id);
    setInspectorTab("rack");
    setDrawerOpen(true);
  };

  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    const payload = {
      duration_hours: duration,
      deadline_hours: Math.max(deadline, duration),
      power_kw: powerKw,
      policy,
      risk_mode: riskMode,
      carbon_weight: alpha,
      min_block_hours: 2,
      pause_overhead_pct: 0.02,
      model,
      mode,
      origin_index: mode === "replay" ? originIndex : null,
    };

    const expPayload = {
      ...payload,
      job_name: powerKw >= 100 ? "ankara-nvl72-llm-train" : "ankara-8xgpu-finetune",
      command: "torchrun --nproc_per_node=8 train.py --bf16",
      gpus: powerKw >= 100 ? 72 : 8,
    };

    Promise.all([
      optimizeSchedule(payload, controller.signal),
      exportScheduleManifests(expPayload, controller.signal),
      fetchGreenCertificate(expPayload, controller.signal),
    ])
      .then(([optRes, expRes, certRes]) => {
        setData(optRes);
        setManifests(expRes);
        setCertificate(certRes);
        setActiveHour((prev) =>
          prev === 0 && optRes.schedule.active_hours.length > 0 ? optRes.schedule.active_hours[0] : prev
        );
        setLoading(false);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setError(err.message ?? "API bağlantı hatası");
        setLoading(false);
      });

    return () => controller.abort();
  }, [duration, deadline, powerKw, policy, riskMode, alpha, model, mode, originIndex]);

  const fc = data?.forecast;
  const p50 = fc?.p50 ?? Array(48).fill(434);
  const p10 = fc?.p10 ?? p50.map((v) => v - 22);
  const p90 = fc?.p90 ?? p50.map((v) => v + 22);
  const ptfTry = fc?.ptf_actual_try_mwh ?? fc?.ptf_forecast_try_mwh ?? Array(48).fill(2600);
  const timestamps = fc?.timestamps ?? [];

  const podBHours = data?.schedule.active_hours ?? [10, 11, 12, 13, 14, 15];
  const podCHours = React.useMemo(() => computeBatchHours(p50, ptfTry, alpha), [p50, ptfTry, alpha]);

  const curIdx = Math.min(activeHour, Math.max(0, p50.length - 1));
  const curCi = p50[curIdx] ?? 434;
  const curPtf = ptfTry[curIdx] ?? 2600;
  const snap = fc?.grid_snapshot;

  const ciDelta = (snap?.carbon_intensity ?? 434) - curCi;
  const renPct = Math.min(78, Math.max(15, (snap?.renewable_share_pct ?? 40) + ciDelta * 0.14));
  const fossilPct = Math.max(10, 100 - renPct);
  const curHourOfDay = timestamps[curIdx] ? new Date(timestamps[curIdx]).getHours() : curIdx % 24;
  const solarFactor = Math.max(0, Math.sin(((curHourOfDay - 6) / 13) * Math.PI));
  const solarPct = Math.min(renPct * 0.45, Math.max(0, solarFactor * 22));
  const windPct = Math.max(4, (renPct - solarPct) * 0.45);
  const hydroPct = Math.max(4, renPct - solarPct - windPct);

  const podBFirst = podBHours[0] ?? 0;
  const podBLast = podBHours[podBHours.length - 1] ?? 0;
  const podBSet = new Set(podBHours);
  const podCSet = new Set(podCHours);

  const isReboundSpikeNow = caseId === "rebound" && !capEnabled && podBSet.has(curIdx);

  const racks: SimulatedRack[] = React.useMemo(() => {
    const podBStateFor = (rackOffset: number): RackState => {
      if (caseId === "rebound" && !capEnabled) {
        return podBSet.has(curIdx) ? "overload" : "standby";
      }
      if (caseId === "rebound" && capEnabled) {
        const shiftedSet = new Set(podBHours.map((h) => Math.min(47, h + rackOffset * 2)));
        return shiftedSet.has(curIdx) ? "active" : "standby";
      }
      if (podBSet.has(curIdx)) return "active";
      if (curIdx > podBFirst && curIdx < podBLast) return "checkpoint";
      return "standby";
    };

    const podCState: RackState =
      caseId === "rebound" && !capEnabled && podBSet.has(curIdx)
        ? "overload"
        : podCSet.has(curIdx)
          ? "active"
          : "standby";

    const buildB = (id: string, offset: number, jobLabel: string): SimulatedRack => {
      const st = podBStateFor(offset);
      return {
        id,
        pod: "B",
        podName: "Pod B · AI Eğitim",
        model: "NVIDIA NVL72 (Liquid)",
        roleLabel: "48s Esnek Eğitim",
        maxKw: Math.round(powerKw),
        currentKw: st === "active" || st === "overload" ? Math.round(powerKw) : st === "checkpoint" ? 16 : 10,
        state: st,
        trays: 18,
        gpus: 72,
        flexibility: policy === "pause_resume" ? "48s · Pause & Resume" : "48s · Flexible Start",
        workloadName: jobLabel,
        activeHours: podBHours,
        inletTempC: 45,
        outletTempC: st === "active" || st === "overload" ? 65 : 49,
      };
    };

    return [
      {
        id: "A-01",
        pod: "A",
        podName: "Pod A · Inference",
        model: "8×H100 HGX Inference",
        roleLabel: "Anlık Servis (Sabit)",
        maxKw: 80,
        currentKw: 74,
        state: "active",
        trays: 10,
        gpus: 32,
        flexibility: "0s (Dokunulmaz · SLA)",
        workloadName: "Canlı LLM API / Chatbot",
        activeHours: Array.from({ length: 48 }, (_, i) => i),
        inletTempC: 44,
        outletTempC: 61,
      },
      {
        id: "A-02",
        pod: "A",
        podName: "Pod A · Inference",
        model: "8×H100 HGX Inference",
        roleLabel: "Anlık Servis (Sabit)",
        maxKw: 80,
        currentKw: 72,
        state: "active",
        trays: 10,
        gpus: 32,
        flexibility: "0s (Dokunulmaz · SLA)",
        workloadName: "Gerçek Zamanlı Arama & RAG",
        activeHours: Array.from({ length: 48 }, (_, i) => i),
        inletTempC: 44,
        outletTempC: 60,
      },
      {
        id: "A-03",
        pod: "A",
        podName: "Pod A · Inference",
        model: "8×H100 HGX Inference",
        roleLabel: "Anlık Servis (Sabit)",
        maxKw: 80,
        currentKw: 68,
        state: "active",
        trays: 10,
        gpus: 32,
        flexibility: "0s (Dokunulmaz · SLA)",
        workloadName: "Kurumsal Vision Inference",
        activeHours: Array.from({ length: 48 }, (_, i) => i),
        inletTempC: 44,
        outletTempC: 59,
      },
      buildB("B-01", 0, "LLM-70B Fine-Tuning"),
      buildB("B-02", 1, "Multimodal Pretrain Run"),
      buildB("B-03", 2, "RLHF & Eval Sweep"),
      {
        id: "C-01",
        pod: "C",
        podName: "Pod C · Batch & ETL",
        model: "4×A100 Batch Node",
        roleLabel: "24s Esnek Batch",
        maxKw: 60,
        currentKw: podCState === "active" || podCState === "overload" ? 58 : 8,
        state: podCState,
        trays: 12,
        gpus: 16,
        flexibility: "24s · Flexible Start",
        workloadName: "Günlük Vektör İndeksleme",
        activeHours: podCHours,
        inletTempC: 45,
        outletTempC: podCState === "active" ? 62 : 48,
      },
      {
        id: "C-02",
        pod: "C",
        podName: "Pod C · Batch & ETL",
        model: "4×A100 Batch Node",
        roleLabel: "24s Esnek Batch",
        maxKw: 60,
        currentKw: podCState === "active" || podCState === "overload" ? 56 : 8,
        state: podCState,
        trays: 12,
        gpus: 16,
        flexibility: "24s · Flexible Start",
        workloadName: "Gece Veri Ambarı ETL",
        activeHours: podCHours,
        inletTempC: 45,
        outletTempC: podCState === "active" ? 61 : 48,
      },
    ];
  }, [caseId, capEnabled, curIdx, podBHours, podCHours, powerKw, policy]);

  const selectedRack = racks.find((r) => r.id === selectedRackId) ?? racks[3];
  const totalMaxKw = racks.reduce((s, r) => s + r.maxKw, 0);
  const totalCurKw = racks.reduce((s, r) => s + r.currentKw, 0);
  const transformerLoadPct = isReboundSpikeNow
    ? 98
    : caseId === "rebound" && capEnabled
      ? Math.min(62, (totalCurKw / totalMaxKw) * 100)
      : (totalCurKw / totalMaxKw) * 100;

  const diurnalTempOffset = Math.sin(((curHourOfDay - 9) / 24) * Math.PI * 2) * 4.5;
  const effectiveAmbient = Math.round(((snap?.ankara_temp_c ?? 16) + diurnalTempOffset) * 10) / 10;
  const dynamicPue = Math.round((1.17 + Math.max(0, effectiveAmbient - 12) * 0.0042) * 100) / 100;
  const totalFacilityKw = Math.round(totalCurKw * dynamicPue);

  const co2SavedPct = data?.emissions_predicted.savings_pct ?? 0;
  const costSavedPct = data?.cost_estimated?.savings_pct ?? 0;
  const savedKg = data?.emissions_predicted.saved_kgco2 ?? 0;
  const savedTry = data?.cost_estimated?.saved_try ?? 0;

  const narrator = React.useMemo<{ text: string; tone: "clean" | "warn" | "danger" | "neutral" }>(() => {
    const timeLbl = timestamps[curIdx] ? formatTrTime(timestamps[curIdx]).slice(-5) : `T+${curIdx}s`;
    const isPodBRunning = podBSet.has(curIdx);
    const isPodBPaused = !isPodBRunning && curIdx > podBFirst && curIdx < podBLast;

    if (caseId === "rebound" && !capEnabled && isPodBRunning) {
      return {
        tone: "danger",
        text: `REBOUND ŞOKU (${timeLbl}): Kapasite sınırı kapalı, 24 esnek AI işi aynı temiz saate yığıldı — trafo %98 kırmızı pikte!`,
      };
    }
    if (caseId === "rebound" && capEnabled) {
      return {
        tone: "clean",
        text: `ŞEBEKE KORUMASI AKTİF (${timeLbl}): ClusterCapacityCap (Cap=8) kabinleri saatlere yaydı; trafo %${Math.round(transformerLoadPct)} güvenli bantta.`,
      };
    }
    if (caseId === "carbon_trap" && isPodBRunning && curPtf >= 2850) {
      return {
        tone: "warn",
        text: `FİYAT TUZAĞI (${timeLbl}): Sadece Karbon (α=1.00) bu saatte karbon düşük (${Math.round(curCi)} g) diye çalışıyor ama EPİAŞ PTF ${Math.round(curPtf).toLocaleString("tr-TR")} TL pikinde!`,
      };
    }
    if (isPodBPaused) {
      return {
        tone: "warn",
        text: `CHECKPOINT DURAKLATMA (${timeLbl}): PTF ${Math.round(curPtf).toLocaleString("tr-TR")} TL/MWh yükseldi. Pod B (NVL72) duraklatıldı; Pod A canlı servisi kesintisiz sürüyor.`,
      };
    }
    if (isPodBRunning) {
      return {
        tone: "clean",
        text: `OPTİMAL PENCERE (${timeLbl}): Karbon ${Math.round(curCi)} g · PTF ${Math.round(curPtf).toLocaleString("tr-TR")} TL · Yenilenebilir %${renPct.toFixed(0)}. Pod B (NVL72) tam kapasite devrede.`,
      };
    }
    return {
      tone: "neutral",
      text: `BEKLEME (${timeLbl}): Pod A canlı servisleri aktif; Pod B eğitim kabinleri en uygun saat (T+${data?.schedule.wait_hours ?? 0}s) için beklemede.`,
    };
  }, [caseId, capEnabled, curIdx, curCi, curPtf, renPct, podBSet, podBFirst, podBLast, timestamps, transformerLoadPct, data]);

  const copyManifest = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    toast.success(`${label} panoya kopyalandı`);
  };

  // Shared Top Floating / Sticky Navigation Header
  const topBar = (
    <header
      className={cn(
        "z-30 w-full transition-colors",
        view === "studio3d"
          ? "absolute top-3 inset-x-0 px-4 pointer-events-none"
          : "sticky top-0 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur-md px-4 sm:px-6"
      )}
    >
      <div
        className={cn(
          "mx-auto flex items-center justify-between gap-2 flex-wrap lg:flex-nowrap",
          view === "studio3d" ? "max-w-[1560px]" : "max-w-[1440px] h-14"
        )}
      >
        {/* Brand + 3-View Segmented Pill */}
        <div
          className={cn(
            "pointer-events-auto flex items-center gap-2.5",
            view === "studio3d" &&
              "rounded-xl border border-[var(--border)] bg-[var(--surface)]/88 backdrop-blur-md px-2.5 py-1.5 shadow-sm"
          )}
        >
          <div className="h-7 w-7 rounded-lg bg-[var(--ink)] text-[var(--surface)] flex items-center justify-center shrink-0">
            <Server className="h-4 w-4" />
          </div>
          <div className="hidden xl:block pr-1">
            <div className="font-display text-xs font-bold tracking-tight leading-none text-[var(--ink)]">
              ANKARA AI DC <span className="text-[var(--muted)] font-normal">// TR</span>
            </div>
            <div className="text-[10px] text-[var(--muted)] leading-tight mt-0.5">
              Karbon &amp; PTF Veri Merkezi
            </div>
          </div>

          <nav
            aria-label="Görünüm modu"
            className="flex items-center rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5"
          >
            {(
              [
                { id: "studio3d", label: "3D Stüdyo", icon: Box },
                { id: "blueprint2d", label: "2D Kesit", icon: Layers },
                { id: "evidence", label: "Kanıtlar", icon: BarChart3 },
              ] as const
            ).map((item) => {
              const Icon = item.icon;
              const active = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  aria-pressed={active}
                  className={cn(
                    "relative px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors flex items-center gap-1.5 cursor-pointer whitespace-nowrap",
                    active ? "text-[var(--ink)]" : "text-[var(--muted)] hover:text-[var(--ink)]"
                  )}
                >
                  {active && (
                    <motion.span
                      layoutId="navViewPill"
                      transition={{ type: "spring", stiffness: 450, damping: 34 }}
                      className="absolute inset-0 rounded-md bg-[var(--surface)] shadow-xs"
                    />
                  )}
                  <Icon className="relative z-10 h-3.5 w-3.5" />
                  <span className="relative z-10">{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Center Floating Case Switcher Dock (visible in 3D & 2D simulator views) */}
        {view !== "evidence" && (
          <div className="pointer-events-auto hidden lg:flex items-center rounded-xl border border-[var(--border)] bg-[var(--surface)]/88 backdrop-blur-md p-1 shadow-sm gap-0.5">
            {CASES.map((c) => {
              const active = c.id === caseId;
              const Icon =
                c.id === "winwin"
                  ? Scale
                  : c.id === "carbon_trap"
                    ? AlertTriangle
                    : c.id === "rebound"
                      ? ShieldAlert
                      : Sliders;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => selectCase(c.id)}
                  aria-pressed={active}
                  className={cn(
                    "relative px-2.5 py-1.5 rounded-lg text-[11px] font-semibold transition-colors flex items-center gap-1.5 cursor-pointer whitespace-nowrap",
                    active ? "text-[var(--surface)]" : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
                  )}
                >
                  {active && (
                    <motion.span
                      layoutId="caseActivePill"
                      transition={{ type: "spring", stiffness: 450, damping: 34 }}
                      className="absolute inset-0 rounded-lg bg-[var(--ink)]"
                    />
                  )}
                  <Icon className="relative z-10 h-3.5 w-3.5" />
                  <span className="relative z-10 font-mono-num text-[10px] opacity-75">{c.code}</span>
                  <span className="relative z-10">{c.shortTitle}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Right Telemetry + Mode/Theme Controls */}
        <div
          className={cn(
            "pointer-events-auto flex items-center gap-1.5",
            view === "studio3d" &&
              "rounded-xl border border-[var(--border)] bg-[var(--surface)]/88 backdrop-blur-md px-2.5 py-1.5 shadow-sm"
          )}
        >
          {view !== "evidence" && (
            <div className="hidden 2xl:flex items-center gap-2 pr-2 mr-1 border-r border-[var(--border)] font-mono-num text-[11px]">
              <span className="inline-flex items-center gap-1 text-[var(--ink)] font-semibold">
                <Zap className="h-3 w-3 text-[var(--accent)]" />
                {totalFacilityKw} kW
              </span>
              <span className="text-[var(--muted)]">PUE {dynamicPue.toFixed(2)}</span>
              <span className="text-[var(--accent)] font-semibold">{Math.round(curCi)} g</span>
              <span className="text-[var(--solar)] font-semibold">
                {Math.round(curPtf).toLocaleString("tr-TR")} TL
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMode((m) => (m === "replay" ? "live" : "replay"))}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-[11px] font-medium text-[var(--ink)] hover:bg-[var(--surface-subtle)] cursor-pointer"
          >
            <Radio className={cn("h-3 w-3", mode === "live" ? "text-[var(--accent)]" : "text-[var(--muted)]")} />
            <span className="hidden sm:inline">{mode === "live" ? "Canlı" : "Replay"}</span>
          </button>

          {mode === "replay" && (
            <button
              type="button"
              onClick={() => setOriginIndex(Math.floor(Math.random() * maxReplayIndex))}
              title="2025 test setinden farklı bir gün seç"
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-[11px] font-medium text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <RefreshCw className="h-3 w-3" />
            </button>
          )}

          <button
            type="button"
            onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
            aria-label="Tema değiştir"
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-subtle)] cursor-pointer"
          >
            {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
          </button>

          {view === "studio3d" && (
            <button
              type="button"
              onClick={() => setDrawerOpen((o) => !o)}
              aria-label="Detay panelini aç veya kapat"
              className={cn(
                "inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer",
                drawerOpen
                  ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]"
                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
              )}
            >
              {drawerOpen ? <PanelRightClose className="h-3.5 w-3.5" /> : <PanelRightOpen className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">42U &amp; Export</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );

  // Reusable Custom Settings + Slurm/K8s Exporter panel
  const exportPanel = (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2.5">
        <div className="col-span-2">
          <label className="text-[11px] font-medium text-[var(--muted)] flex justify-between">
            <span>Karbon / Maliyet Dengesi (α)</span>
            <strong className="font-mono-num text-[var(--ink)]">{alpha.toFixed(2)}</strong>
          </label>
          <input
            type="range"
            min={0}
            max={1}
            step={0.1}
            value={alpha}
            onChange={(e) => {
              setCaseId("custom");
              setAlpha(Number(e.target.value));
            }}
            className="w-full mt-1 accent-[var(--accent)] cursor-pointer"
          />
          <div className="flex justify-between text-[10px] font-mono-num text-[var(--muted)]">
            <span>0.0 Fatura</span>
            <span>0.7 Kazan-Kazan</span>
            <span>1.0 Karbon</span>
          </div>
        </div>

        <div>
          <span className="text-[10px] text-[var(--muted)] block mb-1">Kabin Donanımı</span>
          <div className="grid grid-cols-2 gap-1">
            <button
              type="button"
              onClick={() => setPowerKw(7.8)}
              className={cn(
                "rounded border py-1 text-[10px] font-mono-num cursor-pointer",
                powerKw < 50 ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--border)]"
              )}
            >
              8×H100
            </button>
            <button
              type="button"
              onClick={() => setPowerKw(120)}
              className={cn(
                "rounded border py-1 text-[10px] font-mono-num cursor-pointer",
                powerKw >= 50 ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--border)]"
              )}
            >
              NVL72
            </button>
          </div>
        </div>

        <div>
          <span className="text-[10px] text-[var(--muted)] block mb-1">Politika</span>
          <div className="grid grid-cols-2 gap-1">
            <button
              type="button"
              onClick={() => setPolicy("pause_resume")}
              className={cn(
                "rounded border py-1 text-[10px] cursor-pointer",
                policy === "pause_resume" ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--border)]"
              )}
            >
              Pause/Res
            </button>
            <button
              type="button"
              onClick={() => setPolicy("flexible_start")}
              className={cn(
                "rounded border py-1 text-[10px] cursor-pointer",
                policy === "flexible_start" ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--border)]"
              )}
            >
              Flexible
            </button>
          </div>
        </div>

        <div>
          <span className="text-[10px] text-[var(--muted)] block mb-1">Süre / Deadline</span>
          <div className="flex gap-1">
            <select
              aria-label="İş süresi"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="flex-1 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-1.5 py-1 text-[11px] font-mono-num"
            >
              {[2, 4, 6, 8, 12].map((d) => (
                <option key={d} value={d}>
                  {d}s
                </option>
              ))}
            </select>
            <select
              aria-label="Deadline"
              value={deadline}
              onChange={(e) => setDeadline(Number(e.target.value))}
              className="flex-1 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-1.5 py-1 text-[11px] font-mono-num"
            >
              {[12, 24, 48, 72].filter((dl) => dl >= duration).map((dl) => (
                <option key={dl} value={dl}>
                  {dl}s DL
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <span className="text-[10px] text-[var(--muted)] block mb-1">Model &amp; Risk</span>
          <div className="grid grid-cols-2 gap-1">
            <button
              type="button"
              onClick={() => setModel((m) => (m === "cnn_lstm" ? "tft" : "cnn_lstm"))}
              className="rounded border border-[var(--border)] bg-[var(--surface-subtle)] py-1 text-[10px] font-mono-num cursor-pointer"
            >
              {model === "cnn_lstm" ? "CNN-LSTM" : "TFT"}
            </button>
            <button
              type="button"
              onClick={() => setRiskMode((r) => (r === "p50" ? "p90" : "p50"))}
              className="rounded border border-[var(--border)] bg-[var(--surface-subtle)] py-1 text-[10px] font-mono-num cursor-pointer"
            >
              {riskMode.toUpperCase()}
            </button>
          </div>
        </div>
      </div>

      {/* Slurm / K8s Ready-to-Paste Manifest */}
      <div className="border-t border-[var(--border)] pt-3">
        <div className="flex items-center justify-between gap-2 mb-2">
          <div className="flex rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5 text-[10.5px]">
            <button
              type="button"
              onClick={() => setExportTab("slurm")}
              className={cn(
                "px-2 py-0.5 rounded font-mono-num cursor-pointer",
                exportTab === "slurm" ? "bg-[var(--surface)] text-[var(--ink)] font-semibold" : "text-[var(--muted)]"
              )}
            >
              Slurm sbatch
            </button>
            <button
              type="button"
              onClick={() => setExportTab("k8s")}
              className={cn(
                "px-2 py-0.5 rounded font-mono-num cursor-pointer",
                exportTab === "k8s" ? "bg-[var(--surface)] text-[var(--ink)] font-semibold" : "text-[var(--muted)]"
              )}
            >
              K8s CronJob
            </button>
            <button
              type="button"
              onClick={() => setExportTab("cert")}
              className={cn(
                "px-2 py-0.5 rounded font-mono-num cursor-pointer",
                exportTab === "cert" ? "bg-[var(--surface)] text-[var(--ink)] font-semibold" : "text-[var(--muted)]"
              )}
            >
              ISO 21031
            </button>
          </div>

          {(manifests || certificate) && (
            <button
              type="button"
              onClick={() => {
                if (exportTab === "cert" && certificate) {
                  const blob = new Blob([JSON.stringify(certificate, null, 2)], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `${certificate.certificate_id ?? "green-ai-certificate"}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                  toast.success(`ISO/IEC 21031 sertifikası indirildi (${certificate.certificate_id})`);
                } else if (manifests) {
                  copyManifest(
                    exportTab === "slurm" ? manifests.slurm.cli_command : manifests.kubernetes.yaml,
                    exportTab === "slurm" ? "Slurm komutu" : "Kubernetes YAML"
                  );
                }
              }}
              className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-[11px] font-medium hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <Copy className="h-3 w-3" /> {exportTab === "cert" ? "JSON İndir" : "Kopyala"}
            </button>
          )}
        </div>
        <pre className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 text-[10px] font-mono-num text-[var(--ink)] overflow-x-auto leading-relaxed max-h-56">
          {loading && !manifests
            ? "Plan hesaplanıyor..."
            : exportTab === "slurm"
              ? manifests?.slurm.script ?? "—"
              : exportTab === "k8s"
                ? manifests?.kubernetes.yaml ?? "—"
                : certificate
                  ? JSON.stringify(certificate, null, 2)
                  : "—"}
        </pre>
      </div>
    </div>
  );

  // ===========================================================================
  // VIEW 1: FULL-VIEWPORT CINEMATIC 3D ARCHITECTURAL STUDIO + FLOATING GLASS HUD
  // ===========================================================================
  if (view === "studio3d") {
    return (
      <div className="relative h-screen w-screen overflow-hidden bg-[var(--bg)] text-[var(--ink)]">
        <Toaster position="bottom-left" offset={148} richColors />
        {topBar}

        {error && (
          <div className="absolute top-16 left-1/2 -translate-x-1/2 z-40 rounded-lg border border-[var(--warn)] bg-[var(--surface)]/95 px-4 py-2 text-xs text-[var(--warn)] shadow-md">
            API Hatası: {error}
          </div>
        )}

        {/* EDGE-TO-EDGE FULL-SCREEN 3D ARCHITECTURAL DATA CENTER */}
        <DataCenter3DScene
          racks={racks}
          selectedRackId={selectedRack.id}
          onSelectRack={handleSelectRack}
          activeHour={curIdx}
          timestamp={timestamps[curIdx] ?? null}
          ciValue={curCi}
          ptfTry={curPtf}
          transformerLoadPct={transformerLoadPct}
          ankaraTempC={snap?.ankara_temp_c ?? 16}
          theme={theme}
          onSwitchTo2D={() => setView("blueprint2d")}
          className="h-full w-full"
        />

        {/* SLIDE-OVER RIGHT PRECISION INSPECTOR DRAWER (42U CAD · 48s Chart · Slurm/K8s) */}
        <AnimatePresence>
          {drawerOpen && (
            <motion.aside
              initial={{ x: 420, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: 420, opacity: 0 }}
              transition={{ type: "spring", stiffness: 340, damping: 32 }}
              className="absolute top-[68px] right-4 bottom-[140px] w-[390px] max-w-[calc(100vw-32px)] z-30 rounded-2xl border border-[var(--border)] bg-[var(--surface)]/94 backdrop-blur-xl shadow-xl flex flex-col overflow-hidden"
            >
              {/* Drawer Tab Header */}
              <div className="flex items-center justify-between gap-2 px-3 py-2.5 border-b border-[var(--border)] bg-[var(--surface-subtle)]/70">
                <div className="flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-0.5 text-[11px]">
                  {(
                    [
                      { id: "rack", label: `42U (${selectedRack.id})`, icon: Server },
                      { id: "chart", label: "48s Eğri", icon: Activity },
                      { id: "export", label: "Özel & Slurm", icon: Terminal },
                    ] as const
                  ).map((t) => {
                    const Icon = t.icon;
                    return (
                      <button
                        key={t.id}
                        type="button"
                        onClick={() => setInspectorTab(t.id)}
                        className={cn(
                          "px-2 py-1 rounded-md font-medium flex items-center gap-1 cursor-pointer transition-colors",
                          inspectorTab === t.id
                            ? "bg-[var(--ink)] text-[var(--surface)]"
                            : "text-[var(--muted)] hover:text-[var(--ink)]"
                        )}
                      >
                        <Icon className="h-3 w-3" />
                        {t.label}
                      </button>
                    );
                  })}
                </div>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  aria-label="Paneli kapat"
                  className="p-1 rounded-md text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface)] cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* Drawer Scrollable Body */}
              <div className="flex-1 overflow-y-auto p-3">
                {inspectorTab === "rack" && (
                  <RackElevationInspector
                    rack={selectedRack}
                    activeHour={curIdx}
                    onSelectHour={(h) => {
                      setIsPlaying(false);
                      setActiveHour(h);
                    }}
                  />
                )}
                {inspectorTab === "chart" && (
                  <CarbonPtfChart
                    timestamps={timestamps}
                    p10={p10}
                    p50={p50}
                    p90={p90}
                    ptfTry={ptfTry}
                    activeHours={podBHours}
                    batchHours={podCHours}
                    deadlineHours={deadline}
                    activeHour={curIdx}
                    onSelectHour={(h) => {
                      setIsPlaying(false);
                      setActiveHour(h);
                    }}
                  />
                )}
                {inspectorTab === "export" && exportPanel}
              </div>
            </motion.aside>
          )}
        </AnimatePresence>

        {/* BOTTOM FLOATING GLASS TIMELINE, NARRATOR & IMPACT DOCK */}
        <div className="absolute bottom-3 inset-x-4 z-30 pointer-events-none">
          <div className="pointer-events-auto mx-auto max-w-[1380px] rounded-2xl border border-[var(--border)] bg-[var(--surface)]/90 backdrop-blur-xl shadow-lg overflow-hidden">
            {/* Narrator & Contextual Case Action Strip */}
            <div
              className={cn(
                "px-4 py-2 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-xs",
                narrator.tone === "danger"
                  ? "bg-[var(--warn)]/12 text-[var(--warn)]"
                  : narrator.tone === "warn"
                    ? "bg-[var(--solar)]/12 text-[var(--ink)]"
                    : narrator.tone === "clean"
                      ? "bg-[var(--accent-soft)]/50 text-[var(--ink)]"
                      : "bg-[var(--surface-subtle)]/60 text-[var(--ink)]"
              )}
            >
              <div className="flex items-center gap-2 min-w-0 flex-1">
                <span
                  className={cn(
                    "font-mono-num text-[10px] font-bold px-1.5 py-0.5 rounded shrink-0 uppercase",
                    narrator.tone === "danger"
                      ? "bg-[var(--warn)] text-white"
                      : narrator.tone === "warn"
                        ? "bg-[var(--solar)] text-white"
                        : narrator.tone === "clean"
                          ? "bg-[var(--accent)] text-white"
                          : "bg-[var(--ink)] text-[var(--surface)]"
                  )}
                >
                  T+{curIdx}s {timestamps[curIdx] ? `· ${formatTrTime(timestamps[curIdx]).slice(-5)}` : ""}
                </span>
                <p className="truncate font-medium">{narrator.text}</p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                {caseId === "carbon_trap" && (
                  <button
                    type="button"
                    onClick={() => selectCase("winwin")}
                    className="rounded-md bg-[var(--ink)] text-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold cursor-pointer"
                  >
                    α=0.70 Kazan-Kazan'a Geç
                  </button>
                )}
                {caseId === "rebound" && (
                  <button
                    type="button"
                    onClick={() => setCapEnabled((v) => !v)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-semibold cursor-pointer transition-colors",
                      capEnabled
                        ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                        : "border-[var(--warn)] bg-[var(--warn)] text-white"
                    )}
                  >
                    {capEnabled ? (
                      <>
                        <ShieldCheck className="h-3.5 w-3.5" /> Cap=8 AÇIK (-%67 Pik)
                      </>
                    ) : (
                      <>
                        <AlertTriangle className="h-3.5 w-3.5" /> Koruma KAPALI · Cap=8 Aç
                      </>
                    )}
                  </button>
                )}
              </div>
            </div>

            {/* Playback Scrubber + Live CO2 / PTF Impact Readouts */}
            <div className="px-4 py-2.5 flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div className="flex items-center gap-3 flex-1 min-w-0">
                <button
                  type="button"
                  onClick={() => setIsPlaying((p) => !p)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[var(--ink)] text-[var(--surface)] px-3.5 py-2 text-xs font-semibold hover:opacity-90 cursor-pointer shrink-0"
                >
                  {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                  {isPlaying ? "Duraklat" : "48s Oynat"}
                </button>

                <div className="flex-1 min-w-0">
                  {/* Mini 48h Pod B Schedule Sparkbar right above slider */}
                  <div className="grid grid-cols-[repeat(48,minmax(0,1fr))] gap-[2px] mb-1.5 h-2">
                    {Array.from({ length: 48 }).map((_, h) => {
                      const active = podBSet.has(h);
                      const isCur = h === curIdx;
                      return (
                        <button
                          key={h}
                          type="button"
                          onClick={() => {
                            setIsPlaying(false);
                            setActiveHour(h);
                          }}
                          aria-label={`Saat T+${h}`}
                          className={cn(
                            "rounded-[1px] cursor-pointer transition-all",
                            active
                              ? caseId === "rebound" && !capEnabled
                                ? "bg-[var(--warn)]"
                                : "bg-[var(--accent)]"
                              : "bg-[var(--border)]",
                            isCur && "ring-1 ring-[var(--ink)] scale-y-150"
                          )}
                        />
                      );
                    })}
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={47}
                    value={curIdx}
                    aria-label="48 saatlik zaman kaydırıcısı"
                    onChange={(e) => {
                      setIsPlaying(false);
                      setActiveHour(Number(e.target.value));
                    }}
                    className="w-full h-1.5 rounded-lg accent-[var(--accent)] cursor-pointer block"
                  />
                </div>
              </div>

              {/* Impact Metrics + Inspector Shortcut */}
              <div className="flex items-center gap-2.5 shrink-0 border-t md:border-t-0 md:border-l border-[var(--border)] pt-2 md:pt-0 md:pl-3">
                <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/70 px-2.5 py-1 min-w-[118px]">
                  <div className="text-[9.5px] uppercase font-mono-num text-[var(--muted)]">CO₂ Tasarrufu</div>
                  <div className="font-mono-num text-sm font-bold text-[var(--accent)] flex items-baseline gap-1">
                    <NumberFlow value={Number(co2SavedPct.toFixed(1))} suffix="%" />
                    <span className="text-[10px] font-normal text-[var(--muted)]">({savedKg.toFixed(0)}kg)</span>
                  </div>
                </div>

                <div
                  className={cn(
                    "rounded-lg border px-2.5 py-1 min-w-[126px]",
                    costSavedPct < 0
                      ? "border-[var(--warn)] bg-[var(--warn)]/10"
                      : "border-[var(--border)] bg-[var(--surface-subtle)]/70"
                  )}
                >
                  <div className="text-[9.5px] uppercase font-mono-num text-[var(--muted)]">PTF Fatura</div>
                  <div
                    className={cn(
                      "font-mono-num text-sm font-bold flex items-baseline gap-1",
                      costSavedPct < 0 ? "text-[var(--warn)]" : "text-[var(--solar)]"
                    )}
                  >
                    <NumberFlow value={Number(costSavedPct.toFixed(1))} suffix="%" />
                    <span className="text-[10px] font-normal text-[var(--muted)]">
                      ({savedTry >= 0 ? `-${savedTry.toFixed(0)}` : `+${Math.abs(savedTry).toFixed(0)}`}₺)
                    </span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setInspectorTab("chart");
                    setDrawerOpen(true);
                  }}
                  className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-2 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-subtle)] cursor-pointer"
                >
                  <Activity className="h-3.5 w-3.5 text-[var(--accent)]" />
                  Eğri &amp; Slurm
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ===========================================================================
  // VIEW 2 & VIEW 3: 2D TECHNICAL BLUEPRINT OR SCIENTIFIC EVIDENCE (M1-M5)
  // ===========================================================================
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex flex-col">
      <Toaster position="bottom-right" richColors />
      {topBar}

      <main className="flex-1 mx-auto w-full max-w-[1440px] px-4 sm:px-6 py-5 space-y-4">
        {view === "blueprint2d" ? (
          <>
            <DataCenterArchitecturalStage
              racks={racks}
              selectedRackId={selectedRack.id}
              onSelectRack={setSelectedRackId}
              activeHour={curIdx}
              timestamp={timestamps[curIdx] ?? null}
              ciValue={curCi}
              ptfTry={curPtf}
              renewablePct={renPct}
              windPct={windPct}
              solarPct={solarPct}
              hydroPct={hydroPct}
              fossilPct={fossilPct}
              ankaraTempC={snap?.ankara_temp_c ?? 16}
              transformerLoadPct={transformerLoadPct}
              isReboundCase={caseId === "rebound"}
              capEnabled={capEnabled}
              onToggleCap={() => setCapEnabled((v) => !v)}
              reboundPeakJobs={capEnabled ? 8 : 24}
              narratorText={narrator.text}
              narratorTone={narrator.tone}
              onSwitchTo3D={() => setView("studio3d")}
            />

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
              <div className="lg:col-span-8 flex flex-col gap-4">
                <CarbonPtfChart
                  timestamps={timestamps}
                  p10={p10}
                  p50={p50}
                  p90={p90}
                  ptfTry={ptfTry}
                  activeHours={podBHours}
                  batchHours={podCHours}
                  deadlineHours={deadline}
                  activeHour={curIdx}
                  onSelectHour={(h) => {
                    setIsPlaying(false);
                    setActiveHour(h);
                  }}
                />
                <section className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
                  <h3 className="font-display text-sm font-semibold text-[var(--ink)] mb-3 flex items-center gap-2">
                    <Terminal className="h-4 w-4 text-[var(--accent)]" />
                    Özel Ayarlar &amp; Üretime Hazır Slurm / Kubernetes Çıktısı
                  </h3>
                  {exportPanel}
                </section>
              </div>
              <div className="lg:col-span-4">
                <RackElevationInspector
                  rack={selectedRack}
                  activeHour={curIdx}
                  onSelectHour={(h) => {
                    setIsPlaying(false);
                    setActiveHour(h);
                  }}
                />
              </div>
            </div>
          </>
        ) : (
          <AdvancedEvidenceView
            metrics={metrics}
            advanced={advanced}
            data={data}
            powerKw={powerKw}
          />
        )}
      </main>
    </div>
  );
}
