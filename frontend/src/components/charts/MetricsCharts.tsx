import type { ReactNode } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CheckCircle2, CircleSlash, XCircle } from 'lucide-react';
import type { AblationRow, CdfPoint, MetricsModel, PRPoint, ReliabilityPoint, SubsetRow } from '../../api/types';
import { EmptyState } from '../ui';
import { formatFixed } from '../../lib/format';

// Palette: greens and oranges only
export const SERIES = ['#F57C20', '#155029', '#5FA77A', '#C85F0C', '#A3C9AE', '#8F4308'];
const colorFor = (i: number) => SERIES[i % SERIES.length];
const axis = { fontSize: 11, fill: '#4A5750' };

const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const clean = <T extends Record<string, unknown>>(rows: T[] | null | undefined, keys: (keyof T)[]) => (rows ?? []).filter((r) => keys.every((k) => num(r[k])));

function Frame({ children, label, h = 'h-72' }: { children: ReactNode; label: string; h?: string }) {
  return <div className={h} role="img" aria-label={label}>{children}</div>;
}
const NoData = ({ what }: { what: string }) => <EmptyState title="Not available yet" icon={<CircleSlash className="h-5 w-5" />}>{what}</EmptyState>;

export function CdfChart({ nse, kge }: { nse?: CdfPoint[] | null; kge?: CdfPoint[] | null }) {
  const a = clean(nse as unknown as Record<string, unknown>[], ['x', 'y']) as unknown as { x: number; y: number }[];
  const b = clean(kge as unknown as Record<string, unknown>[], ['x', 'y']) as unknown as { x: number; y: number }[];
  if (!a.length && !b.length) return <NoData what="Stage-1 NSE and KGE distributions will appear once hindcast evaluation is exported." />;
  return (
    <Frame label="Cumulative distribution of NSE and KGE across basins">
      <ResponsiveContainer><LineChart margin={{ top: 8, right: 16, left: -8, bottom: 16 }}>
        <CartesianGrid stroke="#E3F1E6" />
        <XAxis type="number" dataKey="x" domain={[-0.2, 1]} tick={axis} label={{ value: 'Score', position: 'insideBottom', offset: -8, fontSize: 11, fill: '#4A5750' }} allowDuplicatedCategory={false} />
        <YAxis type="number" domain={[0, 1]} tick={axis} label={{ value: 'Cumulative fraction', angle: -90, position: 'insideLeft', fontSize: 11, fill: '#4A5750', dx: 12 }} />
        <Tooltip formatter={(v: number) => v.toFixed(2)} labelFormatter={(l) => `Score ${Number(l).toFixed(2)}`} /><Legend verticalAlign="top" height={28} />
        {a.length > 0 && <Line data={a} name="NSE" dataKey="y" stroke={SERIES[0]} strokeWidth={2.5} dot={false} isAnimationActive={false} />}
        {b.length > 0 && <Line data={b} name="KGE" dataKey="y" stroke={SERIES[1]} strokeWidth={2.5} dot={false} isAnimationActive={false} />}
      </LineChart></ResponsiveContainer>
    </Frame>
  );
}

export function GroupTable({ groups }: { groups?: { name: string; nse: number | null; kge: number | null }[] | null }) {
  if (!groups?.length) return <NoData what="Group-level NSE and KGE will be listed here." />;
  return (
    <div className="overflow-x-auto rounded-lg border border-brand-line"><table className="w-full text-left">
      <thead className="bg-brand-soft"><tr><th className="th">Group</th><th className="th">NSE</th><th className="th">KGE</th></tr></thead>
      <tbody className="divide-y divide-brand-line/60">{groups.map((g) => <tr key={g.name}><td className="td font-semibold">{g.name}</td><td className="td tabular-nums">{formatFixed(g.nse)}</td><td className="td tabular-nums">{formatFixed(g.kge)}</td></tr>)}</tbody>
    </table></div>
  );
}

const ci = (m: MetricsModel, k: 'pod' | 'far' | 'csi' | 'bss') => { const c = m.ci?.[k]; return c && num(c[0]) && num(c[1]) ? ` [${c[0].toFixed(2)}, ${c[1].toFixed(2)}]` : ''; };
export function EventTable({ models }: { models?: MetricsModel[] | null }) {
  if (!models?.length) return <NoData what="POD, FAR, CSI and Brier skill score for DHARA and baselines B0-B3 will be shown here." />;
  const best = Math.max(...models.map((m) => (num(m.csi) ? m.csi : -Infinity)));
  return (
    <div className="overflow-x-auto rounded-lg border border-brand-line"><table className="w-full min-w-[640px] text-left">
      <thead className="bg-brand-soft"><tr><th className="th">Model</th><th className="th">POD</th><th className="th">FAR</th><th className="th">CSI [95% CI]</th><th className="th">BSS</th></tr></thead>
      <tbody className="divide-y divide-brand-line/60">{models.map((m) => (
        <tr key={m.id} className={m.csi === best && num(m.csi) ? 'bg-accent-tint/40' : ''}><td className="td font-semibold">{m.name}</td>
          <td className="td tabular-nums">{formatFixed(m.pod)}{ci(m, 'pod')}</td><td className="td tabular-nums">{formatFixed(m.far)}{ci(m, 'far')}</td>
          <td className="td tabular-nums font-bold">{formatFixed(m.csi)}{ci(m, 'csi')}</td><td className="td tabular-nums">{formatFixed(m.bss)}{ci(m, 'bss')}</td></tr>))}</tbody>
    </table></div>
  );
}

function MultiLine<T extends Record<string, number | null>>({ series, xk, yk, xl, yl, diagonal, label, empty, domain }: {
  series: Record<string, T[]> | undefined | null; xk: keyof T & string; yk: keyof T & string; xl: string; yl: string; diagonal?: 'identity'; label: string; empty: string; domain?: [number, number];
}) {
  const entries = Object.entries(series ?? {}).map(([k, v]) => [k, clean(v as Record<string, unknown>[], [xk, yk]) as unknown as T[]] as const).filter(([, v]) => v.length > 0);
  if (!entries.length) return <NoData what={empty} />;
  return (
    <Frame label={label} h="h-80">
      <ResponsiveContainer><LineChart margin={{ top: 8, right: 16, left: -8, bottom: 16 }}>
        <CartesianGrid stroke="#E3F1E6" />
        <XAxis type="number" dataKey={xk} domain={domain ?? [0, 1]} tick={axis} label={{ value: xl, position: 'insideBottom', offset: -8, fontSize: 11, fill: '#4A5750' }} allowDuplicatedCategory={false} />
        <YAxis type="number" domain={domain ?? [0, 1]} tick={axis} label={{ value: yl, angle: -90, position: 'insideLeft', fontSize: 11, fill: '#4A5750', dx: 12 }} />
        <Tooltip formatter={(v: number) => v.toFixed(2)} /><Legend verticalAlign="top" height={28} />
        {diagonal && <Line data={[{ [xk]: 0, [yk]: 0 }, { [xk]: 1, [yk]: 1 }]} dataKey={yk} name="Perfect" stroke="#6B7770" strokeDasharray="5 5" dot={false} legendType="plainline" isAnimationActive={false} />}
        {entries.map(([k, v], i) => <Line key={k} data={v} dataKey={yk} name={k} stroke={colorFor(i)} strokeWidth={k === 'A0' ? 3 : 2} dot={{ r: k === 'A0' ? 3 : 2 }} isAnimationActive={false} />)}
      </LineChart></ResponsiveContainer>
    </Frame>
  );
}
export const ReliabilityChart = ({ data }: { data?: Record<string, ReliabilityPoint[]> | null }) => (
  <MultiLine series={data as unknown as Record<string, Record<string, number | null>[]>} xk="p_mean" yk="obs_freq" xl="Forecast probability" yl="Observed frequency" diagonal="identity" label="Reliability diagram with 1:1 line" empty="The reliability diagram needs binned forecast probabilities and observed frequencies." />
);
export const PRChart = ({ data }: { data?: Record<string, PRPoint[]> | null }) => (
  <MultiLine series={data as unknown as Record<string, Record<string, number | null>[]>} xk="recall" yk="precision" xl="Recall" yl="Precision" label="Precision-recall curves" empty="Precision-recall curves will appear once event-level predictions are exported." />
);

export function AblationChart({ rows }: { rows?: AblationRow[] | null }) {
  const d = (rows ?? []).filter((r) => num(r.csi));
  if (!d.length) return <NoData what="Ablation runs A0-A6 and their change in CSI will be shown here." />;
  return (
    <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
      <Frame label="CSI by ablation run" h="h-72">
        <ResponsiveContainer><BarChart data={d} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="#E3F1E6" vertical={false} /><XAxis dataKey="run" tick={axis} tickLine={false} /><YAxis domain={[0, 1]} tick={axis} tickLine={false} axisLine={false} />
          <Tooltip formatter={(v: number) => v.toFixed(2)} labelFormatter={(l) => d.find((x) => x.run === l)?.name ?? l} />
          <Bar dataKey="csi" name="CSI" radius={[4, 4, 0, 0]}>{d.map((r) => <Cell key={r.run} fill={r.run === 'A0' ? '#F57C20' : '#1E6B3A'} />)}</Bar>
        </BarChart></ResponsiveContainer>
      </Frame>
      <div className="overflow-x-auto rounded-lg border border-brand-line"><table className="w-full text-left">
        <thead className="bg-brand-soft"><tr><th className="th">Run</th><th className="th">Variant</th><th className="th">CSI</th><th className="th">&Delta;CSI</th></tr></thead>
        <tbody className="divide-y divide-brand-line/60">{d.map((r) => <tr key={r.run}><td className="td font-semibold">{r.run}</td><td className="td">{r.name}</td><td className="td tabular-nums">{formatFixed(r.csi)}</td>
          <td className={`td tabular-nums font-semibold ${num(r.dcsi) && r.dcsi < 0 ? 'text-[#8E2A0B]' : 'text-brand-dark'}`}>{num(r.dcsi) ? `${r.dcsi > 0 ? '+' : ''}${r.dcsi.toFixed(2)}` : 'n/a'}</td></tr>)}</tbody></table></div>
    </div>
  );
}

export function SubsetTable({ rows }: { rows?: SubsetRow[] | null }) {
  if (!rows?.length) return <NoData what="Skill on all years, excluding 2023, July 2023 and elevation bands will be listed here." />;
  return (
    <div className="overflow-x-auto rounded-lg border border-brand-line"><table className="w-full text-left">
      <thead className="bg-brand-soft"><tr><th className="th">Subset</th><th className="th">POD</th><th className="th">FAR</th><th className="th">CSI</th></tr></thead>
      <tbody className="divide-y divide-brand-line/60">{rows.map((r) => <tr key={r.name}><td className="td font-semibold">{r.name}</td><td className="td tabular-nums">{formatFixed(r.pod)}</td><td className="td tabular-nums">{formatFixed(r.far)}</td><td className="td tabular-nums font-bold">{formatFixed(r.csi)}</td></tr>)}</tbody></table></div>
  );
}

export function BiasCard({ data }: { data?: { raw_rb: number | null; corrected_rb: number | null } | null }) {
  if (!data || (!num(data.raw_rb) && !num(data.corrected_rb))) return <NoData what="Relative bias of rainfall before and after bias correction will be shown here." />;
  const rows = [{ k: 'Raw', v: data.raw_rb }, { k: 'Corrected', v: data.corrected_rb }].filter((r) => num(r.v)) as { k: string; v: number }[];
  return (
    <div className="grid items-center gap-4 sm:grid-cols-[1fr_1fr]">
      <Frame label="Relative bias before and after correction" h="h-52">
        <ResponsiveContainer><BarChart data={rows} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="#E3F1E6" vertical={false} /><XAxis dataKey="k" tick={axis} tickLine={false} /><YAxis tick={axis} tickLine={false} axisLine={false} /><ReferenceLine y={0} stroke="#1F2A24" />
          <Tooltip formatter={(v: number) => v.toFixed(3)} /><Bar dataKey="v" name="Relative bias" radius={[4, 4, 0, 0]}>{rows.map((r) => <Cell key={r.k} fill={r.k === 'Raw' ? '#F57C20' : '#1E6B3A'} />)}</Bar>
        </BarChart></ResponsiveContainer>
      </Frame>
      <dl className="grid grid-cols-2 gap-3">{[['Raw RB', data.raw_rb], ['Corrected RB', data.corrected_rb]].map(([k, v]) => <div key={k as string} className="rounded-lg bg-brand-soft p-4"><dt className="text-xs font-semibold uppercase tracking-wider text-ink-soft">{k as string}</dt><dd className="mt-1 text-2xl font-extrabold text-brand-dark">{formatFixed(v as number | null, 3)}</dd></div>)}</dl>
    </div>
  );
}

export function StopRuleCard({ data }: { data?: { passed: boolean | null; detail: string | null } | null }) {
  if (!data || data.passed == null) return <NoData what="The stop-rule check (does the full model beat the baselines?) has not been evaluated yet." />;
  const ok = data.passed;
  return (
    <div className={`flex items-start gap-3 rounded-card border p-5 ${ok ? 'border-brand/40 bg-brand-tint' : 'border-warn/40 bg-warn-tint'}`}>
      {ok ? <CheckCircle2 className="h-6 w-6 shrink-0 text-brand" aria-hidden /> : <XCircle className="h-6 w-6 shrink-0 text-warn" aria-hidden />}
      <div><h3 className="font-bold text-ink">{ok ? 'Stop rule passed' : 'Stop rule not passed'}</h3><p className="mt-1 text-sm text-ink-soft">{data.detail ?? 'No detail provided.'}</p></div>
    </div>
  );
}
