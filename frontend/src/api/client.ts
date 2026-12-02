import type {
  AdminUser, Alert, AlertSummary, AuditEntry, AuditVerify, Channel, DataSource, EventSeverity, FloodEvent,
  HistoryPoint, Horizon, LatestForecast, LoginResponse, Metrics, PipelineRun, Role, SubbasinCollection,
  SubbasinDetail, SystemStatus, ThresholdSettings, User,
} from './types';

export const API_BASE: string = ((import.meta.env?.VITE_API_BASE as string | undefined) ?? '/api').replace(/\/$/, '');
const TOKEN_KEY = 'dhara.token';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

export const tokenStore = {
  get(): string | null {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set(t: string) {
    try { localStorage.setItem(TOKEN_KEY, t); } catch { /* ignore */ }
  },
  clear() {
    try { localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
  },
};

type UnauthorizedHandler = () => void;
let onUnauthorized: UnauthorizedHandler = () => {
  tokenStore.clear();
  if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
    window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
  }
};
export function setUnauthorizedHandler(h: UnauthorizedHandler) { onUnauthorized = h; }

interface ReqOpts {
  method?: string;
  body?: unknown;
  form?: Record<string, string>;
  query?: Record<string, string | number | undefined | null>;
  /** if true a 401 is returned as an ApiError without triggering the redirect (used by login) */
  noRedirect?: boolean;
  raw?: boolean;
}

export function buildUrl(path: string, query?: ReqOpts['query']): string {
  const qs = query
    ? Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join('&')
    : '';
  return `${API_BASE}${path}${qs ? `?${qs}` : ''}`;
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const j = await res.clone().json();
    if (typeof j?.detail === 'string') return j.detail;
    if (Array.isArray(j?.detail)) return j.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join('; ');
    if (typeof j?.message === 'string') return j.message;
  } catch { /* not json */ }
  return `${res.status} ${res.statusText || 'Request failed'}`;
}

export async function request<T>(path: string, opts: ReqOpts = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (opts.form) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded';
    body = new URLSearchParams(opts.form).toString();
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }
  let res: Response;
  try {
    res = await fetch(buildUrl(path, opts.query), { method: opts.method ?? 'GET', headers, body });
  } catch {
    throw new ApiError(0, 'Cannot reach the DHARA server. Check your connection and try again.');
  }
  if (res.status === 401 && !opts.noRedirect) {
    onUnauthorized();
    throw new ApiError(401, 'Your session has expired. Please sign in again.');
  }
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res));
  if (opts.raw) return (await res.text()) as unknown as T;
  if (res.status === 204) return undefined as unknown as T;
  return (await res.json()) as T;
}

export const api = {
  status: () => request<SystemStatus>('/system/status'),
  dataSources: () => request<DataSource[]>('/system/data-sources'),
  subbasins: () => request<SubbasinCollection>('/subbasins'),
  latest: (horizon: Horizon = 1) => request<LatestForecast>('/forecasts/latest', { query: { horizon } }),
  subbasin: (id: number | string) => request<SubbasinDetail>(`/forecasts/subbasin/${id}`),
  history: (subbasin_id: number, days = 30) => request<HistoryPoint[]>('/forecasts/history', { query: { subbasin_id, days } }),
  metrics: () => request<Metrics>('/model/metrics'),
  login: (username: string, password: string) =>
    request<LoginResponse>('/auth/login', { method: 'POST', form: { username, password }, noRedirect: true }),
  me: () => request<User>('/auth/me'),
  alerts: (status?: string) => request<Alert[]>('/alerts', { query: { status } }),
  alertSummary: () => request<AlertSummary>('/alerts/summary'),
  channels: () => request<Channel[]>('/alerts/channels'),
  patchAlert: (id: number, body: { message_en?: string; message_hi?: string; channels?: string[] }) =>
    request<Alert>(`/alerts/${id}`, { method: 'PATCH', body }),
  approve: (id: number) => request<Alert>(`/alerts/${id}/approve`, { method: 'POST' }),
  reject: (id: number, reason: string) => request<Alert>(`/alerts/${id}/reject`, { method: 'POST', body: { reason } }),
  dispatch: (id: number, channels: string[]) => request<Alert>(`/alerts/${id}/dispatch`, { method: 'POST', body: { channels } }),
  /** CAP needs the Bearer header, so fetch as text and hand to a Blob download. */
  capXml: (id: number) => request<string>(`/alerts/${id}/cap`, { raw: true }),
  audit: (limit = 100) => request<AuditEntry[]>('/audit', { query: { limit } }),
  auditVerify: () => request<AuditVerify>('/audit/verify'),
  runPipeline: () => request<PipelineRun>('/pipeline/run', { method: 'POST' }),
  events: (verified?: boolean) => request<FloodEvent[]>('/events', { query: verified === undefined ? undefined : { verified: String(verified) } }),
  reportEvent: (body: { subbasin_id: number; event_date: string; severity: EventSeverity; source?: string; note?: string }) =>
    request<FloodEvent>('/events', { method: 'POST', body }),
  verifyEvent: (id: number, verified: boolean) => request<FloodEvent>(`/events/${id}/verify`, { method: 'PATCH', body: { verified } }),
  exportReportCsv: (days = 7) => request<string>('/reports/export', { query: { days }, raw: true }),
  thresholds: () => request<ThresholdSettings>('/admin/thresholds'),
  setThreshold: (body: { subbasin_id: number | null; watch: number; warning: number }) =>
    request<{ subbasin_id: number | null; watch: number; warning: number }>('/admin/thresholds', { method: 'PUT', body }),
  users: () => request<AdminUser[]>('/admin/users'),
  createUser: (body: { email: string; full_name: string; role: Role; password: string }) =>
    request<AdminUser>('/admin/users', { method: 'POST', body }),
  patchUser: (id: number, body: { role?: Role; active?: boolean }) =>
    request<AdminUser>(`/admin/users/${id}`, { method: 'PATCH', body }),
};
