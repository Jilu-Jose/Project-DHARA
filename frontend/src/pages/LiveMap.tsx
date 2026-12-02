import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowUp, ArrowUpDown, Map as MapIcon, Table2, X, SlidersHorizontal, TrendingUp, BellPlus, Cpu, Database } from 'lucide-react';
import { useLatest, useStatus, useSubbasins } from '../api/hooks';
import type { ForecastItem, Horizon, LevelName } from '../api/types';
import { SubbasinMap } from '../components/SubbasinMap';
import { RiskLegend } from '../components/RiskLegend';
import { DriverGrid } from '../components/Drivers';
import { Badge, ErrorState, LevelBadge, Skeleton, EmptyState } from '../components/ui';
import { useAuth } from '../auth/AuthContext';
import { LEVEL_STYLES, modeLabel } from '../lib/levels';
import { formatCompleteness, formatPct, formatPctRange, formatNum, formatPlainDate, formatTimeIST } from '../lib/format';

type SortKey = 'name' | 'probability' | 'rain_24h_mm' | 'soil_moisture_pct';

export default function LiveMap() {
  const [horizon, setHorizon] = useState<Horizon>(1);
  const [filter, setFilter] = useState<LevelName | 'all'>('all');
  const [view, setView] = useState<'map' | 'table'>('map');
  const [selected, setSelected] = useState<number | null>(null);
  const [ctrlOpen, setCtrlOpen] = useState(false);
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: 'probability', dir: -1 });
  const { data: status } = useStatus();
  const subs = useSubbasins();
  const fc = useLatest(horizon);
  const { hasRole } = useAuth();

  const items = fc.data?.items ?? [];
  const counts = useMemo(() => {
    const c = { normal: 0, watch: 0, warning: 0 };
    items.forEach((i) => { c[i.level_name]++; });
    return c;
  }, [items]);
  const dim = useMemo(() => (filter === 'all' ? undefined : new Set(items.filter((i) => i.level_name !== filter).map((i) => i.subbasin_id))), [items, filter]);
  const sel = items.find((i) => i.subbasin_id === selected) ?? null;
  const selProps = subs.data?.features.find((f) => f.properties.id === selected)?.properties;
  const t = status?.thresholds;
  const labels = status?.horizon_labels ?? { 1: 'Tomorrow', 2: 'Day after' };

  const rows = useMemo(() => {
    const val = (i: ForecastItem): number | string => sort.key === 'name' ? i.name : sort.key === 'probability' ? i.probability ?? -1 : (i.drivers[sort.key] ?? -1);
    return [...items].filter((i) => filter === 'all' || i.level_name === filter).sort((a, b) => {
      const x = val(a), y = val(b);
      return (typeof x === 'string' ? x.localeCompare(y as string) : (x as number) - (y as number)) * sort.dir;
    });
  }, [items, sort, filter]);
  const toggleSort = (key: SortKey) => setSort((s) => (s.key === key ? { key, dir: (-s.dir) as 1 | -1 } : { key, dir: key === 'name' ? 1 : -1 }));

  const controls = (
    <div className="space-y-4">
      <div>
        <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Forecast horizon</div>
        <div role="group" aria-label="Forecast horizon" className="grid grid-cols-2 rounded-lg bg-brand-soft p-1">
          {([1, 2] as Horizon[]).map((h) => (
            <button key={h} type="button" aria-pressed={horizon === h} onClick={() => setHorizon(h)}
              className={`rounded-md px-3 py-2 text-sm font-semibold ${horizon === h ? 'bg-brand text-white shadow' : 'text-ink-soft hover:bg-white'}`}>{labels[String(h)] ?? `Day ${h}`}</button>
          ))}
        </div>
        {fc.data && <p className="mt-1.5 text-xs text-ink-mute">Valid {formatPlainDate(fc.data.valid_date)}</p>}
      </div>
      <div>
        <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Show alert level</div>
        <div role="group" aria-label="Alert level filter" className="flex flex-wrap gap-1.5">
          {(['all', 'normal', 'watch', 'warning'] as const).map((l) => (
            <button key={l} type="button" aria-pressed={filter === l} onClick={() => setFilter(l)}
              className={`rounded-full border px-3 py-1 text-xs font-semibold capitalize ${filter === l ? 'border-brand bg-brand text-white' : 'border-brand-line bg-white text-ink-soft hover:bg-brand-soft'}`}>{l}</button>
          ))}
        </div>
      </div>
      <div className="rounded-lg bg-brand-soft px-3 py-2.5 text-xs text-ink-soft">
        <div className="mb-1 font-bold uppercase tracking-wider text-ink-soft">Alert thresholds</div>
        {t ? <>Watch at {Math.round(t.watch * 100)}% &middot; Warning at {Math.round(t.warning * 100)}% probability</> : 'n/a'}
      </div>
      <div className="md:hidden"><RiskLegend thresholds={t} compact /></div>
    </div>
  );

  return (
    <div className="flex flex-col">
      {/* status strip */}
      <div className="border-b border-brand-line/70 bg-white">
        <div className="container-x flex flex-wrap items-center gap-2 py-2.5">
          <span className="mr-1 text-sm font-bold text-ink">{status ? status.basin.n_subbasins : '-'} <span className="font-semibold text-ink-soft">sub-basins</span></span>
          {(['normal', 'watch', 'warning'] as const).map((n) => (
            <span key={n} className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide" style={{ background: LEVEL_STYLES[n].tint, color: LEVEL_STYLES[n].text }}>
              <span className="h-2 w-2 rounded-full" style={{ background: LEVEL_STYLES[n].color }} aria-hidden />{fc.data ? counts[n] : '-'} {n}
            </span>
          ))}
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {fc.data && <>
              <Badge tone="green" title="Model mode"><Cpu className="h-3.5 w-3.5" aria-hidden />{modeLabel(fc.data.mode)}</Badge>
              <Badge tone={fc.data.completeness != null && fc.data.completeness < 0.9 ? 'orange' : 'green'} title="Share of expected input data that was available"><Database className="h-3.5 w-3.5" aria-hidden />Data {formatCompleteness(fc.data.completeness)} complete</Badge>
              <span className="hidden text-xs text-ink-soft lg:inline">Issued {formatTimeIST(fc.data.issued_at)}</span>
            </>}
            <div role="group" aria-label="View" className="inline-flex rounded-lg bg-brand-soft p-0.5">
              {([['map', MapIcon, 'Map'], ['table', Table2, 'Table']] as const).map(([v, I, l]) => (
                <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${view === v ? 'bg-brand text-white' : 'text-ink-soft hover:bg-white'}`}><I className="h-4 w-4" aria-hidden />{l}</button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {(subs.isError || fc.isError) && <div className="container-x py-10"><ErrorState error={subs.error ?? fc.error} onRetry={() => { subs.refetch(); fc.refetch(); }} /></div>}

      {view === 'map' && !subs.isError && !fc.isError && (
        <div className="relative h-[calc(100vh-170px)] min-h-[560px] w-full">
          {subs.data ? (
            <SubbasinMap collection={subs.data} items={items} selectedId={selected} onSelect={setSelected} dimIds={dim} className="absolute inset-0" />
          ) : <Skeleton className="absolute inset-0 rounded-none" />}

          {/* floating control card */}
          <div className="absolute left-3 top-3 z-[1000] w-[min(300px,calc(100%-24px))] rounded-card border border-brand-line bg-white/95 p-4 shadow-pop backdrop-blur">
            <button type="button" className="flex w-full items-center justify-between text-left md:cursor-default" aria-expanded={ctrlOpen} onClick={() => setCtrlOpen((v) => !v)}>
              <span className="flex items-center gap-2 text-sm font-bold text-ink"><SlidersHorizontal className="h-4 w-4 text-brand" aria-hidden />Forecast controls</span>
              <span className="text-xs font-semibold text-brand md:hidden">{ctrlOpen ? 'Hide' : 'Show'}</span>
            </button>
            <div className={`mt-4 ${ctrlOpen ? 'block' : 'hidden'} md:block`}>{controls}</div>
          </div>

          {/* legend, desktop */}
          <div className="absolute right-3 top-3 z-[1000] hidden w-52 rounded-card border border-brand-line bg-white/95 p-4 shadow-pop backdrop-blur md:block">
            <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Alert level</div>
            <RiskLegend thresholds={t} />
          </div>

          {!sel && fc.data && <div className="pointer-events-none absolute bottom-4 left-1/2 z-[1000] -translate-x-1/2 rounded-full bg-ink/80 px-4 py-1.5 text-xs font-medium text-white">Select a sub-basin on the map for details</div>}

          {/* bottom sheet */}
          {sel && (
            <section aria-label={`Details for ${sel.name}`} className="sheet-in absolute inset-x-0 bottom-0 z-[1100] max-h-[70%] overflow-y-auto rounded-t-2xl border-t border-brand-line bg-white shadow-pop">
              <div className="container-x py-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-xl font-extrabold text-ink">{sel.name}</h2>
                      <LevelBadge level={sel.level} />
                      {selProps?.district && <span className="text-sm text-ink-soft">{selProps.district}{selProps.tributary ? ` · ${selProps.tributary}` : ''}</span>}
                    </div>
                  </div>
                  <button type="button" onClick={() => setSelected(null)} aria-label="Close details" className="rounded-md p-1.5 text-ink-mute hover:bg-brand-soft"><X className="h-5 w-5" /></button>
                </div>
                <div className="mt-3 grid gap-3 sm:grid-cols-[auto_1fr] sm:items-center sm:gap-6">
                  <div className="flex items-end gap-4">
                    <div><div className="text-[11px] font-bold uppercase tracking-wider text-ink-soft">Probability</div>
                      <div className="text-4xl font-extrabold leading-none" style={{ color: LEVEL_STYLES[sel.level_name].text }}>{formatPct(sel.probability)}</div></div>
                    <div><div className="text-[11px] font-bold uppercase tracking-wider text-ink-soft">Range (CI)</div>
                      <div className="text-lg font-bold text-ink">{formatPctRange(sel.ci_low, sel.ci_high)}</div></div>
                  </div>
                  <DriverGrid drivers={sel.drivers} mode={sel.mode} />
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Link to={`/subbasins/${sel.subbasin_id}`} className="btn-primary"><TrendingUp className="h-4 w-4" aria-hidden />View sub-basin forecast detail</Link>
                  {hasRole('official', 'admin') && <Link to="/alerts" className="btn-accent"><BellPlus className="h-4 w-4" aria-hidden />Draft emergency alert</Link>}
                </div>
              </div>
            </section>
          )}
        </div>
      )}

      {view === 'table' && !subs.isError && !fc.isError && (
        <div className="container-x py-6">
          <div className="mb-4 flex flex-wrap items-center gap-3">{controls}</div>
          {!fc.data ? <Skeleton className="h-64" /> : rows.length === 0 ? <EmptyState title="No sub-basins match this filter">Choose another alert level.</EmptyState> : (
            <div className="card overflow-x-auto">
              <table className="w-full min-w-[720px] text-left">
                <caption className="sr-only">Sub-basin forecasts</caption>
                <thead className="border-b border-brand-line bg-brand-soft"><tr>
                  {([['name', 'Sub-basin'], ['probability', 'Probability'], ['', 'Range (CI)'], ['', 'Level'], ['rain_24h_mm', 'Rain 24 h'], ['soil_moisture_pct', 'Soil moisture']] as [SortKey | '', string][]).map(([k, l]) => (
                    <th key={l} scope="col" className="th" aria-sort={k && sort.key === k ? (sort.dir === 1 ? 'ascending' : 'descending') : undefined}>
                      {k ? <button type="button" onClick={() => toggleSort(k)} className="inline-flex items-center gap-1 uppercase hover:text-brand">{l}{sort.key === k ? (sort.dir === 1 ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />) : <ArrowUpDown className="h-3.5 w-3.5 opacity-40" />}</button> : l}
                    </th>))}
                </tr></thead>
                <tbody className="divide-y divide-brand-line/60">
                  {rows.map((i) => (
                    <tr key={i.subbasin_id} className="hover:bg-brand-soft/60">
                      <td className="td font-semibold"><Link className="text-brand hover:underline" to={`/subbasins/${i.subbasin_id}`}>{i.name}</Link></td>
                      <td className="td font-bold tabular-nums">{formatPct(i.probability)}</td>
                      <td className="td tabular-nums text-ink-soft">{formatPctRange(i.ci_low, i.ci_high)}</td>
                      <td className="td"><LevelBadge level={i.level} size="sm" /></td>
                      <td className="td tabular-nums">{formatNum(i.drivers.rain_24h_mm, 1, 'mm')}</td>
                      <td className="td tabular-nums">{i.drivers.soil_moisture_pct == null ? 'n/a' : `${formatNum(i.drivers.soil_moisture_pct, 0)}%`}</td>
                    </tr>))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
