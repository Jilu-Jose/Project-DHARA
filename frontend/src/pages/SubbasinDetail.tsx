import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Area, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ChevronRight, BellPlus, Map as MapIcon, Building2, Route, Home as HomeIcon, Zap, MapPin, Info, ShieldAlert, Droplets, Sprout, Activity, TrendingUp } from 'lucide-react';
import { useLatest, useStatus, useSubbasinDetail } from '../api/hooks';
import { ApiError } from '../api/client';
import type { Asset, Horizon } from '../api/types';
import { Badge, Card, EmptyState, ErrorState, LevelBadge, Skeleton, Stat } from '../components/ui';
import { CircleGauge, SemiGauge } from '../components/Gauge';
import { useAuth } from '../auth/AuthContext';
import { LEVEL_STYLES, modeLabel } from '../lib/levels';
import { formatHourIST, formatNum, formatPct, formatPctRange, formatPlainDate, formatPlainDay, formatCompleteness, formatIST } from '../lib/format';

const ASSET_ICON: Record<Asset['kind'], typeof Route> = { bridge: Route, settlement: HomeIcon, hydropower: Zap, road: Route, other: Building2 };
const GREEN = '#1E6B3A', ORANGE = '#F57C20';

function ChartCard({ title, icon: Icon, sub, children, right, className = '' }: { title: string; icon: typeof Droplets; sub?: string; children: React.ReactNode; right?: React.ReactNode; className?: string }) {
  return (
    <Card as="section" className={`p-5 ${className}`}>
      <div className="flex items-start justify-between gap-3">
        <div><h2 className="flex items-center gap-2 text-lg font-bold text-ink"><Icon className="h-5 w-5 text-brand" aria-hidden />{title}</h2>{sub && <p className="mt-0.5 text-xs text-ink-soft">{sub}</p>}</div>
        {right}
      </div>
      <div className="mt-4">{children}</div>
    </Card>
  );
}

export default function SubbasinDetail() {
  const { id } = useParams();
  const [h, setH] = useState<Horizon>(1);
  const q = useSubbasinDetail(id);
  const { data: status } = useStatus();
  const latestAll = useLatest(h); // keeps cache warm for map; not required
  const { hasRole } = useAuth();
  const d = q.data;
  const item = d ? (h === 1 ? d.latest.h1 : d.latest.h2) : null;
  const labels = status?.horizon_labels ?? { 1: 'Tomorrow', 2: 'Day after' };
  const th = status?.thresholds ?? { watch: 0.25, warning: 0.5 };

  const rain = useMemo(() => {
    const s = d?.rainfall_series ?? [];
    const lastObs = s.map((p) => p.kind).lastIndexOf('observed');
    const win = s.slice(Math.max(0, lastObs - 11)); // last 72 h observed (12 x 6 h) + forecast
    return win.map((p) => ({ t: p.t, label: formatHourIST(p.t), mm: p.mm ?? 0, kind: p.kind }));
  }, [d]);
  const obsTotal = rain.filter((r) => r.kind === 'observed').reduce((a, r) => a + r.mm, 0);
  const fcTotal = rain.filter((r) => r.kind === 'forecast').reduce((a, r) => a + r.mm, 0);

  const trend = useMemo(() => {
    const t = d?.trend ?? [];
    const lastPast = t.map((x) => x.kind).lastIndexOf('past');
    return t.map((x, i) => ({
      date: x.date, label: formatPlainDay(x.date), band: x.lo != null && x.hi != null ? [x.lo * 100, x.hi * 100] : null,
      past: x.kind === 'past' && x.p != null ? x.p * 100 : null,
      fc: (x.kind === 'forecast' || i === lastPast) && x.p != null ? x.p * 100 : null,
    }));
  }, [d]);

  if (q.isLoading) return <div className="container-x space-y-4 py-8"><Skeleton className="h-8 w-1/2" /><Skeleton className="h-48" /><div className="grid gap-4 lg:grid-cols-2"><Skeleton className="h-72" /><Skeleton className="h-72" /></div></div>;
  if (q.isError || !d) {
    const nf = q.error instanceof ApiError && q.error.status === 404;
    return <div className="container-x py-12">{nf ? <EmptyState title="Sub-basin not found" action={<Link to="/subbasins" className="btn-primary">Back to sub-basins</Link>}>This sub-basin does not exist.</EmptyState> : <ErrorState error={q.error} onRetry={() => q.refetch()} />}</div>;
  }
  const p = d.subbasin;
  const level = item?.level_name ?? 'normal';
  const ls = LEVEL_STYLES[level];
  const mode = item?.mode ?? status?.model.mode ?? 'rule';
  const runoff = d.runoff;

  const advisory = level === 'warning'
    ? { t: 'Warning threshold met', x: 'The calibrated probability is at or above the warning threshold. An authorised official should review and, if confirmed, approve a warning for this sub-basin.' }
    : level === 'watch'
      ? { t: 'Watch threshold met', x: 'The calibrated probability is at or above the watch threshold. Officials should monitor closely and review the draft alert if one has been prepared.' }
      : { t: 'No alert threshold met', x: 'The probability is below the watch threshold. Continue routine monitoring; forecasts are refreshed with every model run.' };

  return (
    <div className="container-x py-6">
      <nav aria-label="Breadcrumb" className="mb-5 flex flex-wrap items-center gap-1 text-sm text-ink-soft">
        <Link to="/" className="hover:text-brand">Home</Link><ChevronRight className="h-4 w-4" aria-hidden />
        <Link to="/subbasins" className="hover:text-brand">Sub-basins</Link><ChevronRight className="h-4 w-4" aria-hidden />
        <span aria-current="page" className="font-semibold text-ink">{p.name}</span>
      </nav>

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <Card as="section" className="p-6">
          <div className="flex flex-wrap gap-2">
            {p.district && <Badge tone="green">{p.district} district</Badge>}
            {p.tributary && <Badge tone="neutral">{p.tributary} tributary</Badge>}
            <Badge tone="neutral">Sub-basin #{p.id}</Badge>
          </div>
          <h1 className="mt-3 text-3xl font-extrabold text-brand-dark sm:text-4xl">{p.name}</h1>
          {p.name_hi && <p lang="hi" className="font-hindi text-lg text-ink-soft">{p.name_hi}</p>}
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Catchment area" value={formatNum(p.area_km2, 0, 'km²')} />
            <Stat label="Elevation" value={`${formatNum(p.elev_min_m, 0)}-${formatNum(p.elev_max_m, 0)} m`} />
            <Stat label="Mean slope" value={p.mean_slope_deg == null ? 'n/a' : `${formatNum(p.mean_slope_deg, 1)}°`} />
            <Stat label="Centroid" value={p.centroid ? `${p.centroid[1].toFixed(2)}, ${p.centroid[0].toFixed(2)}` : 'n/a'} sub="lat, lon" />
          </div>
        </Card>

        <Card as="section" className="p-6">
          <div role="group" aria-label="Forecast horizon" className="mb-4 grid grid-cols-2 rounded-lg bg-brand-soft p-1">
            {([1, 2] as Horizon[]).map((x) => (
              <button key={x} type="button" aria-pressed={h === x} onClick={() => setH(x)} className={`rounded-md px-3 py-1.5 text-sm font-semibold ${h === x ? 'bg-brand text-white shadow' : 'text-ink-soft hover:bg-white'}`}>{labels[String(x)] ?? `Day ${x}`}</button>
            ))}
          </div>
          {item ? (
            <>
              <div className="flex items-center gap-4">
                <CircleGauge value={item.probability} color={ls.color} sub="probability" label="Flood probability" size={124} />
                <div className="min-w-0 space-y-1.5">
                  <LevelBadge level={item.level} />
                  <p className="text-sm text-ink-soft">Range {formatPctRange(item.ci_low, item.ci_high)}</p>
                  <p className="text-xs text-ink-mute">{labels[String(h)] ?? ''}{latestAll.data ? `: ${formatPlainDate(latestAll.data.valid_date)}` : ''}</p>
                </div>
              </div>
              <p className="mt-3 text-xs text-ink-mute">{modeLabel(item.mode)} &middot; data {formatCompleteness(item.completeness)} complete</p>
            </>
          ) : <EmptyState title="No forecast yet">A forecast for this horizon has not been issued.</EmptyState>}
          <div className="mt-4 grid gap-2">
            {hasRole('official', 'admin') && <Link to="/alerts" className="btn-accent"><BellPlus className="h-4 w-4" aria-hidden />Draft alert for review</Link>}
            <Link to="/map" className="btn-outline"><MapIcon className="h-4 w-4" aria-hidden />Back to live map</Link>
          </div>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <ChartCard title="72-hour rainfall" icon={Droplets} sub="6-hourly totals, IST. Past 72 hours observed, then forecast."
          right={<div className="flex gap-3 text-xs font-semibold"><span className="flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: GREEN }} />Observed</span><span className="flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: ORANGE }} />Forecast</span></div>}>
          {rain.length === 0 ? <EmptyState title="No rainfall series">Rainfall data is not available for this sub-basin.</EmptyState> : (
            <>
              <div className="h-60" role="img" aria-label={`Bar chart of 6-hourly rainfall. Observed total ${obsTotal.toFixed(0)} mm, forecast total ${fcTotal.toFixed(0)} mm.`}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rain} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#E3F1E6" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#4A5750' }} interval={Math.max(0, Math.ceil(rain.length / 7) - 1)} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: '#4A5750' }} unit=" mm" tickLine={false} axisLine={false} width={56} />
                    <Tooltip formatter={(v: number) => [`${v} mm`, 'Rain']} labelFormatter={(_l, pl) => formatIST(pl?.[0]?.payload?.t)} cursor={{ fill: '#F3F8F3' }} />
                    <Bar dataKey="mm" radius={[3, 3, 0, 0]}>{rain.map((r) => <Cell key={r.t} fill={r.kind === 'observed' ? GREEN : ORANGE} />)}</Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2"><Stat label="Observed (72 h)" value={`${obsTotal.toFixed(0)} mm`} /><Stat label="Forecast (48 h)" value={`${fcTotal.toFixed(0)} mm`} accent /></div>
            </>)}
        </ChartCard>

        <ChartCard title="Soil moisture" icon={Sprout} sub="Volumetric saturation of the root zone">
          {d.soil && d.soil.current_pct != null ? (
            <div className="flex flex-col items-center gap-4 sm:flex-row sm:justify-around">
              <SemiGauge value={d.soil.current_pct} dry={d.soil.dry_pct} trigger={d.soil.trigger_pct} color={d.soil.trigger_pct != null && d.soil.current_pct >= d.soil.trigger_pct ? '#D84315' : ORANGE} width={240} />
              <dl className="w-full max-w-[220px] space-y-2 text-sm">
                <div className="flex justify-between"><dt className="flex items-center gap-1.5"><i className="h-3 w-1 rounded bg-brand" />Dry threshold</dt><dd className="font-bold">{formatNum(d.soil.dry_pct, 0)}%</dd></div>
                <div className="flex justify-between"><dt className="flex items-center gap-1.5"><i className="h-3 w-1 rounded bg-warn" />Runoff trigger</dt><dd className="font-bold">{formatNum(d.soil.trigger_pct, 0)}%</dd></div>
                <div className="flex justify-between border-t border-brand-line pt-2"><dt>Current</dt><dd className="font-extrabold">{formatNum(d.soil.current_pct, 0)}%</dd></div>
              </dl>
            </div>
          ) : <EmptyState title="No soil moisture data">Soil moisture is not available for this sub-basin.</EmptyState>}
        </ChartCard>

        <ChartCard title="Runoff percentile" icon={Activity} sub="Modelled runoff compared with the historical distribution">
          {runoff && runoff.percentile != null ? (
            <div>
              <div className="mb-2 text-right text-2xl font-extrabold text-accent-dark">{formatNum(runoff.percentile, 0)}th percentile</div>
              <div className="relative h-8 overflow-hidden rounded-lg" role="img" aria-label={`Runoff at the ${runoff.percentile}th percentile`}>
                <div className="absolute inset-y-0 left-0" style={{ width: `${runoff.watch_pct ?? 75}%`, background: '#E3F1E6' }} />
                <div className="absolute inset-y-0" style={{ left: `${runoff.watch_pct ?? 75}%`, width: `${(runoff.severe_pct ?? 90) - (runoff.watch_pct ?? 75)}%`, background: '#FDE8D3' }} />
                <div className="absolute inset-y-0 right-0" style={{ left: `${runoff.severe_pct ?? 90}%`, background: '#FBDDD2' }} />
              </div>
              <div className="relative h-4"><div className="absolute -top-8 h-8 w-1 -translate-x-1/2 rounded bg-ink" style={{ left: `${Math.min(99, runoff.percentile)}%` }} /></div>
              <div className="mt-1 flex justify-between text-xs font-semibold text-ink-soft"><span>Normal</span><span>Watch from {runoff.watch_pct}th</span><span>Severe from {runoff.severe_pct}th</span></div>
            </div>
          ) : (
            <div className="flex gap-3 rounded-lg bg-brand-soft p-4 text-sm text-ink-soft"><Info className="mt-0.5 h-5 w-5 shrink-0 text-brand" aria-hidden />
              <p>Runoff percentile is only produced by the full model. This forecast uses the <strong>{modeLabel(mode)}</strong>, so the hydrological runoff stage is not available.</p></div>
          )}
        </ChartCard>

        <ChartCard title="7-day probability trend" icon={TrendingUp} sub="Past 3 days and forecast, with uncertainty band"
          right={<div className="flex gap-3 text-xs font-semibold"><span className="flex items-center gap-1"><i className="h-0.5 w-4" style={{ background: GREEN }} />Past</span><span className="flex items-center gap-1"><i className="h-0.5 w-4" style={{ background: ORANGE }} />Forecast</span></div>}>
          {trend.every((t) => t.past == null && t.fc == null) ? <EmptyState title="No trend data" /> : (
            <div className="h-60" role="img" aria-label="Line chart of daily flood probability with uncertainty band">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={trend} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke="#E3F1E6" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#4A5750' }} tickLine={false} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#4A5750' }} tickLine={false} axisLine={false} width={44} />
                  <Tooltip formatter={(v: unknown, n: string) => n === 'band' && Array.isArray(v) ? [`${Math.round(v[0])}% - ${Math.round(v[1])}%`, 'Range'] : [`${Math.round(Number(v))}%`, n === 'past' ? 'Past' : 'Forecast']} />
                  <ReferenceLine y={th.watch * 100} stroke={ORANGE} strokeDasharray="4 4" label={{ value: 'Watch', position: 'insideTopRight', fontSize: 10, fill: '#8F4308' }} />
                  <ReferenceLine y={th.warning * 100} stroke="#D84315" strokeDasharray="4 4" label={{ value: 'Warning', position: 'insideTopRight', fontSize: 10, fill: '#8E2A0B' }} />
                  <Area type="monotone" dataKey="band" stroke="none" fill={ORANGE} fillOpacity={0.18} isAnimationActive={false} connectNulls />
                  <Line type="monotone" dataKey="past" stroke={GREEN} strokeWidth={2.5} dot={{ r: 3 }} connectNulls isAnimationActive={false} />
                  <Line type="monotone" dataKey="fc" stroke={ORANGE} strokeWidth={2.5} strokeDasharray="6 3" dot={{ r: 3 }} connectNulls isAnimationActive={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>)}
        </ChartCard>
      </div>

      <Card as="section" className="mt-4 p-5">
        <h2 className="flex items-center gap-2 text-lg font-bold"><Building2 className="h-5 w-5 text-brand" aria-hidden />Downstream assets</h2>
        <p className="mt-0.5 text-xs text-ink-soft">Infrastructure and settlements that may be exposed downstream of this sub-basin.</p>
        <div className="mt-4">
          {d.assets.length === 0 ? <EmptyState title="No assets recorded" icon={<MapPin className="h-5 w-5" />}>No downstream assets have been registered for this sub-basin yet.</EmptyState> : (
            <div className="overflow-x-auto rounded-lg border border-brand-line">
              <table className="w-full min-w-[560px] text-left">
                <thead className="bg-brand-soft"><tr><th className="th">Asset</th><th className="th">Type</th><th className="th">Location</th><th className="th">Note</th></tr></thead>
                <tbody className="divide-y divide-brand-line/60">
                  {d.assets.map((a) => { const I = ASSET_ICON[a.kind] ?? Building2; return (
                    <tr key={a.id}><td className="td font-semibold"><span className="flex items-center gap-2"><I className="h-4 w-4 text-brand" aria-hidden />{a.name}</span></td>
                      <td className="td capitalize">{a.kind}</td><td className="td tabular-nums text-ink-soft">{a.lat != null && a.lon != null ? `${a.lat.toFixed(3)}, ${a.lon.toFixed(3)}` : 'n/a'}</td><td className="td text-ink-soft">{a.note ?? '-'}</td></tr>); })}
                </tbody>
              </table>
            </div>)}
        </div>
      </Card>

      <section aria-label="Protocol advisory" className="mt-4 flex flex-col items-start gap-4 rounded-card border p-5 sm:flex-row sm:items-center" style={{ background: ls.tint, borderColor: ls.color + '55' }}>
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white" style={{ color: ls.color }}><ShieldAlert className="h-6 w-6" aria-hidden /></span>
        <div className="flex-1"><h2 className="text-lg font-bold text-ink">{advisory.t}</h2><p className="mt-1 text-sm text-ink-soft">{advisory.x} Thresholds: watch {formatPct(th.watch)}, warning {formatPct(th.warning)}. Every alert requires approval by an official before dispatch.</p></div>
        {hasRole('official', 'admin') && level !== 'normal' && <Link to="/alerts" className="btn-accent shrink-0"><BellPlus className="h-4 w-4" aria-hidden />Draft alert notification</Link>}
      </section>
    </div>
  );
}
