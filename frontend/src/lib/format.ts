const TZ = 'Asia/Kolkata';

function parse(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

const fDateTime = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const fDate = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' });
const fDateShort = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, day: '2-digit', month: 'short' });
const fTime = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hour12: false });
const fDay = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, weekday: 'short', day: 'numeric' });
const fHourDay = new Intl.DateTimeFormat('en-IN', { timeZone: TZ, weekday: 'short', hour: '2-digit', hour12: false });

export const NA = 'n/a';

/** "14 Jul 2026, 14:00 IST" */
export function formatIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? `${fDateTime.format(d).replace(',', ',')} IST` : NA;
}
/** "Tue, 14 Jul 2026" */
export function formatDateIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? fDate.format(d) : NA;
}
export function formatShortDateIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? fDateShort.format(d) : NA;
}
export function formatTimeIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? `${fTime.format(d)} IST` : NA;
}
export function formatDayIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? fDay.format(d) : NA;
}
export function formatHourIST(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? fHourDay.format(d) : NA;
}
/** For plain YYYY-MM-DD strings (valid_date, trend dates): no timezone shifting. */
export function formatPlainDate(ymd: string | null | undefined): string {
  if (!ymd) return NA;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(ymd);
  if (!m) return NA;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return new Intl.DateTimeFormat('en-IN', { timeZone: 'UTC', weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }).format(d);
}
export function formatPlainDay(ymd: string | null | undefined): string {
  if (!ymd) return NA;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(ymd);
  if (!m) return NA;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return new Intl.DateTimeFormat('en-IN', { timeZone: 'UTC', weekday: 'short', day: 'numeric' }).format(d);
}

export function formatPct(p: number | null | undefined, digits = 0): string {
  if (p == null || Number.isNaN(p)) return NA;
  return `${(p * 100).toFixed(digits)}%`;
}
export function formatPctRange(lo: number | null | undefined, hi: number | null | undefined): string {
  if (lo == null || hi == null) return NA;
  return `${(lo * 100).toFixed(0)}% - ${(hi * 100).toFixed(0)}%`;
}
export function formatNum(n: number | null | undefined, digits = 1, unit = ''): string {
  if (n == null || Number.isNaN(n)) return NA;
  return `${n.toLocaleString('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: digits })}${unit ? ` ${unit}` : ''}`;
}
export function formatFixed(n: number | null | undefined, digits = 2): string {
  if (n == null || Number.isNaN(n)) return NA;
  return n.toFixed(digits);
}
export function formatCompleteness(c: number | null | undefined): string {
  if (c == null) return NA;
  return `${(c * 100).toFixed(c >= 0.995 ? 0 : 1)}%`;
}
export function truncateHash(h: string | null | undefined, n = 10): string {
  if (!h) return '-';
  return h.length <= n * 2 + 1 ? h : `${h.slice(0, n)}...${h.slice(-6)}`;
}
export function relativeTo(iso: string | null | undefined, nowIso: string | null | undefined): string {
  const a = parse(iso), b = parse(nowIso);
  if (!a || !b) return NA;
  const mins = Math.round((b.getTime() - a.getTime()) / 60000);
  const abs = Math.abs(mins);
  const s = abs < 60 ? `${abs} min` : abs < 1440 ? `${Math.round(abs / 60)} h` : `${Math.round(abs / 1440)} d`;
  return mins >= 0 ? `${s} ago` : `in ${s}`;
}
export function clamp(n: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, n));
}
export function smsSegments(text: string): { chars: number; unicode: boolean } {
  // eslint-disable-next-line no-control-regex
  const unicode = /[^\x00-\x7F]/.test(text);
  return { chars: [...text].length, unicode };
}
