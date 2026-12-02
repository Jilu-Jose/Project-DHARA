import { useDataSources, useStatus } from '../api/hooks';
import type { SourceStatus } from '../api/types';
import { Badge, EmptyState, ErrorState, PageHeader, SkeletonCards } from '../components/ui';
import { formatIST, relativeTo } from '../lib/format';
import { CheckCircle2, AlertTriangle, XCircle, PlugZap, Clock } from 'lucide-react';

const ST: Record<SourceStatus, { label: string; tone: 'green' | 'orange' | 'warn' | 'neutral'; icon: typeof Clock }> = {
  ok: { label: 'OK', tone: 'green', icon: CheckCircle2 }, stale: { label: 'Stale', tone: 'orange', icon: AlertTriangle },
  error: { label: 'Error', tone: 'warn', icon: XCircle }, not_configured: { label: 'Not configured', tone: 'neutral', icon: PlugZap },
};

export default function DataSources() {
  const q = useDataSources();
  const { data: status } = useStatus();
  return (
    <>
      <PageHeader eyebrow="Transparency" title="Data sources">Every input DHARA depends on, with its current status. Times are shown in IST.</PageHeader>
      <div className="container-x py-8">
        {q.isLoading ? <SkeletonCards n={6} /> : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (q.data ?? []).length === 0 ? <EmptyState title="No data sources reported" /> : (
          <>
            <ul className="grid gap-4 sm:grid-cols-2 lg:hidden">
              {q.data!.map((s) => { const m = ST[s.status] ?? ST.error; const I = m.icon; return (
                <li key={s.key} className="card p-5"><div className="flex items-start justify-between gap-2"><h2 className="font-bold">{s.name}</h2><Badge tone={m.tone}><I className="h-3.5 w-3.5" aria-hidden />{m.label}</Badge></div>
                  <p className="mt-1 text-xs capitalize text-ink-mute">{s.kind.replace(/_/g, ' ')}</p>
                  <dl className="mt-3 space-y-1 text-sm"><div className="flex justify-between"><dt className="text-ink-soft">Latency</dt><dd>{s.latency ?? 'n/a'}</dd></div><div className="flex justify-between"><dt className="text-ink-soft">Last success</dt><dd>{formatIST(s.last_success)}</dd></div></dl>
                  {s.detail && <p className="mt-2 text-xs text-ink-soft">{s.detail}</p>}</li>); })}
            </ul>
            <div className="card hidden overflow-x-auto lg:block">
              <table className="w-full text-left"><caption className="sr-only">Data sources</caption>
                <thead className="border-b border-brand-line bg-brand-soft"><tr>{['Source', 'Kind', 'Status', 'Latency', 'Last success (IST)', 'Detail'].map((h) => <th key={h} scope="col" className="th">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-brand-line/60">
                  {q.data!.map((s) => { const m = ST[s.status] ?? ST.error; const I = m.icon; return (
                    <tr key={s.key}><td className="td font-semibold">{s.name}<div className="font-mono text-[11px] font-normal text-ink-mute">{s.key}</div></td><td className="td capitalize">{s.kind.replace(/_/g, ' ')}</td>
                      <td className="td"><Badge tone={m.tone}><I className="h-3.5 w-3.5" aria-hidden />{m.label}</Badge></td><td className="td">{s.latency ?? 'n/a'}</td>
                      <td className="td whitespace-nowrap">{formatIST(s.last_success)}<div className="text-xs text-ink-mute">{s.last_success ? relativeTo(s.last_success, status?.now) : ''}</div></td><td className="td text-ink-soft">{s.detail ?? '-'}</td></tr>); })}
                </tbody>
              </table>
            </div>
          </>)}
      </div>
    </>
  );
}
