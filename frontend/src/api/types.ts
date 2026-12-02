// Types mirroring /home/claude/dhara/docs/API_CONTRACT.md (v1)
export type LevelName = 'normal' | 'watch' | 'warning';
export type Level = 0 | 1 | 2;
export type ForecastMode = 'full' | 'rainfall_only' | 'rule';
export type Role = 'viewer' | 'official' | 'admin';
export type Horizon = 1 | 2;

export interface SystemStatus {
  version: string;
  demo_mode: boolean;
  now: string;
  basin: { name: string; area_km2: number; n_subbasins: number };
  model: { name: string; version: string; mode: ForecastMode; trained_at: string | null };
  last_run: { issued_at: string; status: string; completeness: number | null; duration_s: number | null } | null;
  counts: { normal: number; watch: number; warning: number };
  thresholds: { watch: number; warning: number };
  horizon_labels: Record<string, string>;
}

export type SourceStatus = 'ok' | 'stale' | 'error' | 'not_configured';
export interface DataSource {
  key: string;
  name: string;
  kind: string;
  latency: string | null;
  last_success: string | null;
  status: SourceStatus;
  detail: string | null;
}

export interface SubbasinProps {
  id: number;
  name: string;
  name_hi: string | null;
  tributary: string | null;
  district: string | null;
  area_km2: number | null;
  elev_min_m: number | null;
  elev_max_m: number | null;
  mean_slope_deg: number | null;
  centroid: [number, number] | null;
}
export interface SubbasinFeature {
  type: 'Feature';
  properties: SubbasinProps;
  geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon;
}
export interface SubbasinCollection {
  type: 'FeatureCollection';
  features: SubbasinFeature[];
}

export interface Drivers {
  rain_24h_mm: number | null;
  rain_72h_mm: number | null;
  forecast_rain_mm: number | null;
  soil_moisture_pct: number | null;
  api_mm: number | null;
  runoff_percentile: number | null;
}
export interface ForecastItem {
  subbasin_id: number;
  name: string;
  probability: number | null;
  ci_low: number | null;
  ci_high: number | null;
  level: Level;
  level_name: LevelName;
  mode: ForecastMode;
  completeness: number | null;
  drivers: Drivers;
}
export interface LatestForecast {
  issued_at: string;
  horizon: Horizon;
  valid_date: string;
  mode: ForecastMode;
  completeness: number | null;
  items: ForecastItem[];
}

export interface RainPoint { t: string; kind: 'observed' | 'forecast'; mm: number | null }
export interface TrendPoint { date: string; kind: 'past' | 'forecast'; p: number | null; lo: number | null; hi: number | null }
export interface Asset {
  id: number;
  name: string;
  kind: 'bridge' | 'settlement' | 'hydropower' | 'road' | 'other';
  lat: number | null;
  lon: number | null;
  note: string | null;
}
export interface SubbasinDetail {
  subbasin: SubbasinProps;
  latest: { h1: ForecastItem | null; h2: ForecastItem | null };
  rainfall_series: RainPoint[];
  trend: TrendPoint[];
  soil: { current_pct: number | null; dry_pct: number | null; trigger_pct: number | null } | null;
  runoff: { percentile: number | null; watch_pct: number | null; severe_pct: number | null } | null;
  assets: Asset[];
}
export interface HistoryPoint { issued_at: string; horizon: number; probability: number | null; level: Level }

export interface User { id: number; email: string; full_name: string; role: Role }
export interface LoginResponse { access_token: string; token_type: string; user: User }

export type AlertStatus = 'draft' | 'approved' | 'rejected' | 'dispatched';
export interface DispatchResult { channel: string; ok: boolean; detail: string | null }
export interface Alert {
  id: number;
  subbasin_id: number;
  subbasin_name: string;
  level: Level;
  level_name: LevelName;
  probability: number | null;
  ci_low: number | null;
  ci_high: number | null;
  horizon: Horizon;
  status: AlertStatus;
  valid_from: string;
  valid_to: string;
  message_en: string;
  message_hi: string;
  channels: string[];
  model_version: string | null;
  mode: ForecastMode;
  completeness: number | null;
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  reject_reason: string | null;
  dispatch_results: DispatchResult[];
}
export interface AlertSummary { pending: number; dispatched_today: number; approved_not_dispatched: number }
export interface Channel { key: string; label: string; configured: boolean }

export interface AuditEntry {
  id: number;
  ts: string;
  actor: string;
  action: string;
  entity: string;
  entity_id: string;
  detail: Record<string, unknown> | null;
  hash: string;
  prev_hash: string | null;
}
export interface AuditVerify { valid: boolean; checked: number; first_bad_id: number | null }

// --- model metrics (every numeric may be null) ---
type N = number | null;
export interface CdfPoint { x: N; y: N }
export interface MetricsModel {
  id: string; name: string; pod: N; far: N; csi: N; bss: N;
  ci?: Partial<Record<'pod' | 'far' | 'csi' | 'bss', [N, N] | null>> | null;
}
export interface ReliabilityPoint { p_mean: N; obs_freq: N; n: N }
export interface PRPoint { recall: N; precision: N }
export interface AblationRow { run: string; name: string; csi: N; bss: N; dcsi: N }
export interface SubsetRow { name: string; pod: N; far: N; csi: N }
export interface MetricsAvailable {
  available: true;
  generated_at?: string | null;
  model_version?: string | null;
  test_period?: string | null;
  stage1?: {
    median_nse: N; median_kge: N; nse_cdf?: CdfPoint[]; kge_cdf?: CdfPoint[];
    groups?: { name: string; nse: N; kge: N }[];
  } | null;
  events?: {
    models?: MetricsModel[];
    reliability?: Record<string, ReliabilityPoint[]>;
    pr?: Record<string, PRPoint[]>;
  } | null;
  ablation?: AblationRow[] | null;
  subsets?: SubsetRow[] | null;
  bias_correction?: { raw_rb: N; corrected_rb: N } | null;
  stop_rule?: { passed: boolean | null; detail: string | null } | null;
}
export type Metrics = { available: false } | MetricsAvailable;

export interface PipelineRun { status: string; issued_at: string; n_forecasts: number; n_alert_drafts: number }

export type EventSeverity = 'watch' | 'warning' | 'severe';
export interface FloodEvent {
  id: number;
  subbasin_id: number;
  event_date: string;
  severity: EventSeverity;
  source: string;
  note: string | null;
  verified: boolean;
  reported_by: number | null;
  created_at: string;
}

export interface ThresholdPair { watch: number; warning: number }
export interface ThresholdOverride extends ThresholdPair {
  subbasin_id: number | null;
  updated_by?: string | null;
  updated_at?: string | null;
}
export interface ThresholdSettings {
  default: ThresholdPair;
  overrides: ThresholdOverride[];
}

export interface AdminUser extends User {
  active: boolean;
}
