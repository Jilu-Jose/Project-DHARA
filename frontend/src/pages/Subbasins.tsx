import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Mountain, ArrowRight } from 'lucide-react';
import { useLatest, useSubbasins } from '../api/hooks';
import { EmptyState, ErrorState, LevelBadge, PageHeader, SkeletonCards } from '../components/ui';
import { formatNum, formatPct } from '../lib/format';
import { LEVEL_STYLES } from '../lib/levels';

type Sort = 'risk' | 'name' | 'area';

export default function Subbasins() {
  const subs = useSubbasins();
  const fc = useLatest(1);
  const [q, setQ] = useState('');
  const [sort, setSort] = useState<Sort>('risk');
  const byId = useMemo(() => new Map((fc.data?.items ?? []).map((i) => [i.subbasin_id, i])), [fc.data]);

  const list = useMemo(() => {
    const term = q.trim().toLowerCase();
    const all = (subs.data?.features ?? []).map((f) => f.properties).filter((p) =>
      !term || [p.name, p.name_hi, p.tributary, p.district].some((s) => s?.toLowerCase().includes(term)));
    return all.sort((a, b) => sort === 'name' ? a.name.localeCompare(b.name) : sort === 'area' ? (b.area_km2 ?? 0) - (a.area_km2 ?? 0) : (byId.get(b.id)?.probability ?? -1) - (byId.get(a.id)?.probability ?? -1));
  }, [subs.data, q, sort, byId]);

  return (
    <>
      <PageHeader eyebrow="Beas basin" title="Sub-basins">Tomorrow&apos;s flood risk for every monitored sub-basin. Select one for its full forecast.</PageHeader>
      <div className="container-x py-8">
        <div className="mb-6 flex flex-wrap items-end gap-3">
          <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
            <label htmlFor="sb-search" className="mb-1 block text-xs font-semibold text-ink-soft">Search</label>
            <Search className="absolute bottom-2.5 left-3 h-4 w-4 text-ink-mute" aria-hidden />
            <input id="sb-search" type="search" className="input pl-9" placeholder="Name, tributary or district" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div>
            <label htmlFor="sb-sort" className="mb-1 block text-xs font-semibold text-ink-soft">Sort by</label>
            <select id="sb-sort" className="input" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
              <option value="risk">Highest risk</option><option value="name">Name (A-Z)</option><option value="area">Largest area</option>
            </select>
          </div>
          <p className="ml-auto text-sm text-ink-soft" aria-live="polite">{subs.data ? `${list.length} of ${subs.data.features.length} shown` : ''}</p>
        </div>
        {subs.isLoading ? <SkeletonCards n={9} h="h-44" /> : subs.isError ? <ErrorState error={subs.error} onRetry={() => subs.refetch()} /> :
          list.length === 0 ? <EmptyState title="No sub-basins found" icon={<Search className="h-5 w-5" />}>Try a different search term.</EmptyState> : (
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((p) => {
                const it = byId.get(p.id);
                const s = LEVEL_STYLES[it?.level_name ?? 'normal'];
                return (
                  <li key={p.id}>
                    <Link to={`/subbasins/${p.id}`} className="card group block h-full overflow-hidden transition-shadow hover:shadow-pop">
                      <div className="h-1.5" style={{ background: s.color }} aria-hidden />
                      <div className="p-5">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0"><h2 className="truncate text-lg font-bold text-ink">{p.name}</h2>
                            {p.name_hi && <p lang="hi" className="font-hindi text-sm text-ink-soft">{p.name_hi}</p>}</div>
                          {it ? <LevelBadge level={it.level} size="sm" /> : <span className="text-xs text-ink-mute">No forecast</span>}
                        </div>
                        <div className="mt-4 flex items-end justify-between">
                          <div><div className="text-[11px] font-semibold uppercase tracking-wider text-ink-mute">Tomorrow</div>
                            <div className="text-3xl font-extrabold" style={{ color: s.text }}>{formatPct(it?.probability)}</div></div>
                          <div className="text-right text-xs text-ink-soft"><Mountain className="mr-1 inline h-3.5 w-3.5" aria-hidden />{formatNum(p.elev_min_m, 0)}-{formatNum(p.elev_max_m, 0)} m<br />{formatNum(p.area_km2, 0, 'km²')}</div>
                        </div>
                        <div className="mt-3 flex items-center justify-between border-t border-brand-line/60 pt-3 text-xs text-ink-soft">
                          <span>{[p.district, p.tributary].filter(Boolean).join(' / ') || 'n/a'}</span>
                          <ArrowRight className="h-4 w-4 text-brand transition-transform group-hover:translate-x-1" aria-hidden />
                        </div>
                      </div>
                    </Link>
                  </li>);
              })}
            </ul>)}
      </div>
    </>
  );
}
