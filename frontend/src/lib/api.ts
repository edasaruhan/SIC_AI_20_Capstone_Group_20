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
  min_block_hours: number;
  pause_overhead_pct: number;
  model: ForecastModel;
  mode: DataMode;
  origin_index?: number | null;
}

export interface EmissionStats {
  immediate_kgco2: number;
  scheduled_kgco2: number;
  saved_kgco2: number;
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
  grid_snapshot?: GridSnapshot;
  fallback_reason: string | null;
}

export interface ScheduleResponse {
  source: string;
  model: ForecastModel;
  origin_time: string;
  policy: SchedulingPolicy;
  risk_mode: RiskMode;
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
  forecast: ForecastPayload;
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

export async function fetchMetricsSummary(): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/metrics/summary`);
  if (!res.ok) throw new Error(`Metrikler yüklenemedi (${res.status})`);
  return res.json();
}
