export type ForecastModel = "cnn_lstm" | "tft";
export type DataMode = "live" | "replay";
export type SchedulingPolicy = "pause_resume" | "flexible_start";
export type RiskMode = "p50" | "p90";

export interface ScheduleRequest {
  duration_hours: number;
  deadline_hours: number;
  power_kw: number;
  policy: SchedulingPolicy;
  risk_mode: RiskMode;
  carbon_weight: number;
  min_block_hours: number;
  pause_overhead_pct: number;
  model: ForecastModel;
  mode: DataMode;
  origin_index?: number | null;
}

export interface ScheduleExportRequest extends ScheduleRequest {
  job_name: string;
  command: string;
  gpus: number;
  image?: string;
}

export interface EmissionStats {
  immediate_kgco2: number;
  scheduled_kgco2: number;
  saved_kgco2: number;
  savings_pct: number;
}

export interface CostStats {
  carbon_weight_alpha: number;
  immediate_try: number;
  scheduled_try: number;
  saved_try: number;
  savings_pct: number;
}

export interface GridSnapshot {
  carbon_intensity: number;
  renewable_share_pct: number;
  fossil_share_pct: number;
  wind_share_pct: number;
  solar_share_pct: number;
  hydro_share_pct: number;
  wind_100m_kmh: number;
  konya_solar_wm2: number;
  ankara_temp_c: number;
  ptf_try_mwh?: number;
  ptf_usd_mwh?: number;
}

export interface ForecastPayload {
  source: string;
  model: ForecastModel;
  location: string;
  generated_at: string;
  origin_time: string;
  origin_index?: number;
  timestamps: string[];
  p10: number[];
  p50: number[];
  p90: number[];
  actual: number[] | null;
  ptf_forecast_try_mwh?: number[];
  ptf_actual_try_mwh?: number[] | null;
  ptf_actual_usd_mwh?: number[] | null;
  grid_snapshot?: GridSnapshot;
  fallback_reason: string | null;
}

export interface ScheduleResponse {
  source: string;
  model: ForecastModel;
  origin_time: string;
  policy: SchedulingPolicy;
  risk_mode: RiskMode;
  carbon_weight: number;
  fallback_reason: string | null;
  schedule: {
    active_hours: number[];
    active_timestamps: string[];
    wait_hours: number;
    completion_hour: number;
    num_pauses: number;
    deadline_met: boolean;
    energy_kwh: number;
  };
  emissions_predicted: EmissionStats;
  emissions_actual: EmissionStats | null;
  cost_estimated: CostStats;
  forecast: ForecastPayload;
}

export interface ExportManifestResponse {
  job_name: string;
  planned_start_tr: string;
  emissions_predicted: EmissionStats;
  cost_estimated: CostStats;
  slurm: {
    format: string;
    begin_time: string;
    cli_command: string;
    script: string;
  };
  kubernetes: {
    format: string;
    schedule_cron: string;
    timezone: string;
    yaml: string;
  };
}

export interface HealthResponse {
  status: string;
  location: string;
  models_loaded: string[];
  epias_live_credentials_configured: boolean;
  replay_origins_available: number;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`API health hatası (${res.status})`);
  return res.json();
}

export async function optimizeSchedule(
  req: ScheduleRequest,
  signal?: AbortSignal
): Promise<ScheduleResponse> {
  const res = await fetch(`${API_BASE}/schedule/optimize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail ?? "Zamanlama hesaplanamadı");
  }
  return res.json();
}

export async function exportScheduleManifests(
  req: ScheduleExportRequest,
  signal?: AbortSignal
): Promise<ExportManifestResponse> {
  const res = await fetch(`${API_BASE}/schedule/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail ?? "Üretim manifesti oluşturulamadı");
  }
  return res.json();
}

export async function fetchGreenCertificate(
  req: ScheduleExportRequest,
  signal?: AbortSignal
): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/schedule/certificate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail ?? "Yeşil AI sertifikası oluşturulamadı");
  }
  return res.json();
}

export async function fetchMetricsSummary(): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/metrics/summary`);
  if (!res.ok) throw new Error(`Metrikler yüklenemedi (${res.status})`);
  return res.json();
}

export async function fetchAdvancedMetrics(): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/metrics/advanced`);
  if (!res.ok) throw new Error(`Gelişmiş analizler yüklenemedi (${res.status})`);
  return res.json();
}
