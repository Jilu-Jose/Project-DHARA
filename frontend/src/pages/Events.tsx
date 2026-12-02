import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Download, PlusCircle, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import type { EventSeverity } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { useToast } from '../components/Toast';
import { Badge, EmptyState, ErrorState, PageHeader, Skeleton } from '../components/ui';
import { formatIST } from '../lib/format';

export default function Events() {
  const { hasRole } = useAuth();
  const isOfficial = hasRole('official', 'admin');
  const toast = useToast();
  const qc = useQueryClient();

  const [filter, setFilter] = useState<'all' | 'verified' | 'unverified'>('all');
  const [days, setDays] = useState(30);
  const [subbasinId, setSubbasinId] = useState('');
  const [eventDate, setEventDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [severity, setSeverity] = useState<EventSeverity>('warning');
  const [source, setSource] = useState('field_report');
  const [note, setNote] = useState('');

  const subbasins = useQuery({ queryKey: ['subbasins'], queryFn: api.subbasins });
  const events = useQuery({
    queryKey: ['events', filter],
    queryFn: () => api.events(filter === 'all' ? undefined : filter === 'verified'),
  });

  const sbMap = new Map(
    (subbasins.data?.features ?? []).map((f) => [f.properties.id, f.properties.name]),
  );

  const fail = (e: unknown) => toast.push('error', e instanceof Error ? e.message : 'Request failed');

  const submit = useMutation({
    mutationFn: () =>
      api.reportEvent({
        subbasin_id: Number(subbasinId),
        event_date: eventDate,
        severity,
        source: source.trim() || 'field_report',
        note: note.trim() || undefined,
      }),
    onSuccess: () => {
      toast.push('success', 'Observed flood event recorded');
      setNote('');
      qc.invalidateQueries({ queryKey: ['events'] });
    },
    onError: fail,
  });

  const verify = useMutation({
    mutationFn: ({ id, verified }: { id: number; verified: boolean }) => api.verifyEvent(id, verified),
    onSuccess: (ev) => {
      toast.push('success', ev.verified ? `Event #${ev.id} verified` : `Event #${ev.id} marked unverified`);
      qc.invalidateQueries({ queryKey: ['events'] });
    },
    onError: fail,
  });

  const exportCsv = async () => {
    try {
      const csv = await api.exportReportCsv(days);
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `dhara_report_${days}d.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      fail(e);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!subbasinId) return;
    submit.mutate();
  };

  return (
    <>
      <PageHeader
        eyebrow="Field observations & reporting"
        title="Observed flood events"
        actions={
          isOfficial && (
            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="report-days" className="sr-only">Report window</label>
              <select id="report-days" value={days} onChange={(e) => setDays(Number(e.target.value))} className="input w-auto py-2 text-sm">
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days</option>
                <option value={90}>Last 90 days</option>
                <option value={365}>Last 365 days</option>
              </select>
              <button type="button" onClick={exportCsv} className="btn-primary">
                <Download className="h-4 w-4" aria-hidden />Export CSV report
              </button>
            </div>
          )
        }
      >
        Log confirmed flood occurrences per sub-basin to maintain a ground-truth record for post-event calibration and verification.
      </PageHeader>

      <div className="container-x grid gap-8 py-8 lg:grid-cols-3">
        <section aria-labelledby="report-form-title" className="card p-5 lg:col-span-1">
          <h2 id="report-form-title" className="flex items-center gap-2 text-lg font-bold text-ink">
            <PlusCircle className="h-5 w-5 text-brand" aria-hidden />Report observed event
          </h2>
          <form onSubmit={onSubmit} className="mt-4 space-y-4">
            <div>
              <label htmlFor="ev-subbasin" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Sub-basin</label>
              <select id="ev-subbasin" required value={subbasinId} onChange={(e) => setSubbasinId(e.target.value)} className="input">
                <option value="">Select sub-basin...</option>
                {(subbasins.data?.features ?? []).map((f) => (
                  <option key={f.properties.id} value={f.properties.id}>
                    #{f.properties.id} — {f.properties.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
              <div>
                <label htmlFor="ev-date" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Event date</label>
                <input id="ev-date" type="date" required value={eventDate} onChange={(e) => setEventDate(e.target.value)} className="input" />
              </div>
              <div>
                <label htmlFor="ev-severity" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Severity</label>
                <select id="ev-severity" value={severity} onChange={(e) => setSeverity(e.target.value as EventSeverity)} className="input">
                  <option value="watch">Watch</option>
                  <option value="warning">Warning</option>
                  <option value="severe">Severe</option>
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="ev-source" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Source</label>
              <input id="ev-source" type="text" maxLength={100} value={source} onChange={(e) => setSource(e.target.value)} className="input" placeholder="field_report, hp_sdma, cwc" />
            </div>
            <div>
              <label htmlFor="ev-note" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Field notes</label>
              <textarea id="ev-note" rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} className="input" placeholder="Location, bridge/road impact, gauge observation..." />
            </div>
            <button type="submit" disabled={submit.isPending || !subbasinId} className="btn-primary w-full">
              {submit.isPending ? 'Submitting...' : 'Submit observation'}
            </button>
          </form>
        </section>

        <section aria-labelledby="events-list-title" className="lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 id="events-list-title" className="text-lg font-bold text-ink">Recorded events</h2>
            <div className="flex gap-1 rounded-lg bg-brand-soft p-1">
              {(['all', 'verified', 'unverified'] as const).map((k) => (
                <button key={k} type="button" onClick={() => setFilter(k)}
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold capitalize ${filter === k ? 'bg-white text-brand-dark shadow-sm' : 'text-ink-soft hover:text-ink'}`}>
                  {k}
                </button>
              ))}
            </div>
          </div>

          {events.isLoading ? <Skeleton className="h-72" /> : events.isError ? <ErrorState error={events.error} onRetry={() => events.refetch()} /> : (events.data ?? []).length === 0 ? (
            <EmptyState title="No observed events found">Submitted flood observations will appear here.</EmptyState>
          ) : (
            <div className="card overflow-x-auto">
              <table className="w-full min-w-[680px] text-left">
                <thead className="border-b border-brand-line bg-brand-soft">
                  <tr>
                    {['Date', 'Sub-basin', 'Severity', 'Source', 'Status', 'Logged'].map((h) => <th key={h} scope="col" className="th">{h}</th>)}
                    {isOfficial && <th scope="col" className="th text-right">Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-line/60">
                  {events.data!.map((ev) => (
                    <tr key={ev.id}>
                      <td className="td whitespace-nowrap font-mono text-xs">{ev.event_date}</td>
                      <td className="td">
                        <div className="font-semibold text-ink">{sbMap.get(ev.subbasin_id) ?? `Sub-basin #${ev.subbasin_id}`}</div>
                        {ev.note && <p className="mt-0.5 text-xs text-ink-soft">{ev.note}</p>}
                      </td>
                      <td className="td"><Badge tone={ev.severity === 'severe' ? 'warn' : ev.severity === 'warning' ? 'accent' : 'neutral'}>{ev.severity}</Badge></td>
                      <td className="td text-xs text-ink-soft">{ev.source}</td>
                      <td className="td">
                        {ev.verified ? (
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-dark"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden />Verified</span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink-soft"><ShieldAlert className="h-3.5 w-3.5" aria-hidden />Pending</span>
                        )}
                      </td>
                      <td className="td whitespace-nowrap text-xs text-ink-soft">{formatIST(ev.created_at)}</td>
                      {isOfficial && (
                        <td className="td text-right">
                          <button type="button" disabled={verify.isPending}
                            onClick={() => verify.mutate({ id: ev.id, verified: !ev.verified })}
                            className={ev.verified ? 'btn-ghost text-xs' : 'btn-outline text-xs'}>
                            {ev.verified ? 'Unverify' : 'Verify'}
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
