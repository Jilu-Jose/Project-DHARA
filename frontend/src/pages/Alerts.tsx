import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle, Save, Send, Download, Clock, Languages, Radio, Cpu, Database, RefreshCw, ScrollText } from 'lucide-react';
import { api } from '../api/client';
import type { Alert, AlertStatus, Channel } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { Dialog } from '../components/Dialog';
import { useToast } from '../components/Toast';
import { Badge, EmptyState, ErrorState, LevelBadge, PageHeader, Skeleton } from '../components/ui';
import { LEVEL_STYLES, modeLabel } from '../lib/levels';
import { formatCompleteness, formatIST, formatPct, formatPctRange, smsSegments } from '../lib/format';

const TABS: { key: AlertStatus; label: string }[] = [
  { key: 'draft', label: 'Pending' }, { key: 'approved', label: 'Approved' }, { key: 'dispatched', label: 'Dispatched' }, { key: 'rejected', label: 'Rejected' },
];

function Counter({ text }: { text: string }) {
  const { chars, unicode } = smsSegments(text);
  const per = unicode ? 70 : 160;
  const seg = Math.max(1, Math.ceil(chars / per));
  return <span className="text-xs text-ink-mute">{chars} characters &middot; {seg} SMS segment{seg > 1 ? 's' : ''} ({unicode ? 'Unicode' : 'GSM-7'})</span>;
}

function AlertCard({ alert, channels }: { alert: Alert; channels: Channel[] }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [en, setEn] = useState(alert.message_en);
  const [hi, setHi] = useState(alert.message_hi);
  const [sel, setSel] = useState<string[]>(alert.channels);
  const [dlg, setDlg] = useState<null | 'reject' | 'dispatch'>(null);
  const [reason, setReason] = useState('');
  useEffect(() => { setEn(alert.message_en); setHi(alert.message_hi); setSel(alert.channels); }, [alert]);

  const draft = alert.status === 'draft';
  const dirty = en !== alert.message_en || hi !== alert.message_hi || [...sel].sort().join() !== [...alert.channels].sort().join();
  const ls = LEVEL_STYLES[alert.level_name];
  const refresh = () => { qc.invalidateQueries({ queryKey: ['alerts'] }); qc.invalidateQueries({ queryKey: ['alert-summary'] }); };
  const fail = (e: unknown) => toast.push('error', e instanceof Error ? e.message : 'Action failed');
  const save = useMutation({ mutationFn: () => api.patchAlert(alert.id, { message_en: en, message_hi: hi, channels: sel }), onSuccess: () => { toast.push('success', 'Draft saved'); refresh(); }, onError: fail });
  const approve = useMutation({ mutationFn: async () => { if (dirty) await api.patchAlert(alert.id, { message_en: en, message_hi: hi, channels: sel }); return api.approve(alert.id); }, onSuccess: () => { toast.push('success', `Alert for ${alert.subbasin_name} approved`); refresh(); }, onError: fail });
  const reject = useMutation({ mutationFn: () => api.reject(alert.id, reason.trim()), onSuccess: () => { toast.push('success', 'Alert rejected'); setDlg(null); setReason(''); refresh(); }, onError: fail });
  const dispatch = useMutation({ mutationFn: () => api.dispatch(alert.id, sel), onSuccess: () => { toast.push('success', 'Alert dispatched'); setDlg(null); refresh(); }, onError: (e) => { setDlg(null); fail(e); } });
  const busy = save.isPending || approve.isPending || reject.isPending || dispatch.isPending;

  const downloadCap = async () => {
    try {
      const xml = await api.capXml(alert.id);
      const url = URL.createObjectURL(new Blob([xml], { type: 'application/xml' }));
      const a = document.createElement('a'); a.href = url; a.download = `dhara-alert-${alert.id}-cap.xml`; a.click(); URL.revokeObjectURL(url);
    } catch (e) { fail(e); }
  };
  const toggle = (k: string) => setSel((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k]));
  const canChannels = alert.status === 'draft' || alert.status === 'approved';

  return (
    <article className="card overflow-hidden" aria-labelledby={`alert-${alert.id}`}>
      <div className="h-1.5" style={{ background: ls.color }} aria-hidden />
      <div className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2"><LevelBadge level={alert.level} /><Badge tone="neutral">Alert #{alert.id}</Badge><Badge tone="neutral">{alert.horizon === 1 ? 'Tomorrow' : 'Day after'}</Badge></div>
            <h2 id={`alert-${alert.id}`} className="mt-2 text-2xl font-extrabold text-ink"><Link to={`/subbasins/${alert.subbasin_id}`} className="hover:text-brand">{alert.subbasin_name}</Link></h2>
            <p className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-ink-soft"><Clock className="h-4 w-4" aria-hidden />Valid {formatIST(alert.valid_from)} to {formatIST(alert.valid_to)}</p>
          </div>
          <div className="rounded-lg px-4 py-2 text-right" style={{ background: ls.tint }}>
            <div className="text-3xl font-extrabold" style={{ color: ls.text }}>{formatPct(alert.probability)}</div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-soft">Probability &middot; {formatPctRange(alert.ci_low, alert.ci_high)}</div>
          </div>
        </div>

        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          {([['en', 'English message', en, setEn], ['hi', 'Hindi message', hi, setHi]] as const).map(([k, label, val, set]) => (
            <div key={k} className="rounded-lg border border-brand-line bg-brand-soft p-4">
              <label htmlFor={`msg-${k}-${alert.id}`} className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-ink-soft"><Languages className="h-4 w-4 text-brand" aria-hidden />{label}</label>
              {draft ? (
                <textarea id={`msg-${k}-${alert.id}`} rows={5} lang={k} value={val} onChange={(e) => set(e.target.value)} className={`input resize-y leading-relaxed ${k === 'hi' ? 'font-hindi' : ''}`} />
              ) : <p id={`msg-${k}-${alert.id}`} lang={k} className={`rounded-lg bg-white p-3 text-sm leading-relaxed ${k === 'hi' ? 'font-hindi' : ''}`}>{val}</p>}
              <div className="mt-1.5"><Counter text={val} /></div>
            </div>
          ))}
        </div>

        <fieldset className="mt-5 rounded-lg border border-brand-line p-4" disabled={!canChannels || busy}>
          <legend className="flex items-center gap-2 px-2 text-xs font-bold uppercase tracking-wider text-ink-soft"><Radio className="h-4 w-4 text-brand" aria-hidden />Dispatch channels</legend>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            {channels.map((c) => (
              <label key={c.key} className={`flex items-center gap-2 text-sm ${c.configured ? '' : 'opacity-60'}`}>
                <input type="checkbox" className="h-4 w-4 accent-[#1E6B3A]" checked={sel.includes(c.key)} disabled={!c.configured} onChange={() => toggle(c.key)} />
                {c.label}{!c.configured && <span className="text-xs text-ink-mute">(not configured)</span>}
              </label>))}
            {channels.length === 0 && <span className="text-sm text-ink-mute">No channels reported by the server.</span>}
          </div>
        </fieldset>

        <dl className="mt-4 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-soft">
          <div className="flex items-center gap-1.5"><Cpu className="h-3.5 w-3.5" aria-hidden /><dt className="sr-only">Model</dt><dd>{modeLabel(alert.mode)}{alert.model_version ? ` (${alert.model_version})` : ''}</dd></div>
          <div className="flex items-center gap-1.5"><Database className="h-3.5 w-3.5" aria-hidden /><dt className="sr-only">Completeness</dt><dd>Data {formatCompleteness(alert.completeness)} complete</dd></div>
          <div><dt className="inline">Created </dt><dd className="inline">{formatIST(alert.created_at)}</dd></div>
          {alert.decided_by && <div><dt className="inline">Decided by </dt><dd className="inline">{alert.decided_by}, {formatIST(alert.decided_at)}</dd></div>}
        </dl>

        {alert.reject_reason && <p className="mt-3 rounded-lg bg-warn-tint px-3 py-2 text-sm text-[#8E2A0B]"><strong>Rejection reason:</strong> {alert.reject_reason}</p>}
        {alert.dispatch_results.length > 0 && (
          <ul className="mt-3 space-y-1 text-sm">{alert.dispatch_results.map((r) => (
            <li key={r.channel} className="flex items-center gap-2">{r.ok ? <CheckCircle2 className="h-4 w-4 text-brand" aria-hidden /> : <XCircle className="h-4 w-4 text-warn" aria-hidden />}<span className="font-semibold capitalize">{r.channel}</span><span className="text-ink-soft">{r.detail}</span></li>))}</ul>)}

        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-brand-line/60 pt-4">
          <button type="button" onClick={downloadCap} className="btn-ghost"><Download className="h-4 w-4" aria-hidden />CAP XML</button>
          <div className="ml-auto flex flex-wrap gap-2">
            {draft && <>
              <button type="button" className="btn-outline" disabled={busy} onClick={() => setDlg('reject')}><XCircle className="h-4 w-4" aria-hidden />Reject</button>
              <button type="button" className="btn-outline" disabled={busy || !dirty} onClick={() => save.mutate()}><Save className="h-4 w-4" aria-hidden />Save edits</button>
              <button type="button" className="btn-primary" disabled={busy || sel.length === 0} onClick={() => approve.mutate()}><CheckCircle2 className="h-4 w-4" aria-hidden />Approve</button>
            </>}
            {alert.status === 'approved' && <button type="button" className="btn-accent" disabled={busy || sel.length === 0} onClick={() => setDlg('dispatch')}><Send className="h-4 w-4" aria-hidden />Dispatch</button>}
          </div>
        </div>
        {draft && sel.length === 0 && <p className="mt-2 text-right text-xs text-ink-mute">Select at least one channel to approve.</p>}
      </div>

      <Dialog open={dlg === 'reject'} onClose={() => setDlg(null)} title="Reject this alert"
        footer={<><button type="button" className="btn-ghost" onClick={() => setDlg(null)}>Cancel</button><button type="button" className="btn-warn" disabled={!reason.trim() || reject.isPending} onClick={() => reject.mutate()}>Reject alert</button></>}>
        <label htmlFor={`reason-${alert.id}`} className="mb-1 block font-semibold text-ink">Reason (recorded in the audit log)</label>
        <textarea id={`reason-${alert.id}`} data-autofocus rows={4} className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="For example: probability driven by a data gap" />
      </Dialog>
      <Dialog open={dlg === 'dispatch'} onClose={() => setDlg(null)} title="Dispatch this alert?"
        footer={<><button type="button" className="btn-ghost" onClick={() => setDlg(null)}>Cancel</button><button type="button" className="btn-accent" disabled={dispatch.isPending} onClick={() => dispatch.mutate()}><Send className="h-4 w-4" aria-hidden />Dispatch now</button></>}>
        <p>This sends the approved {alert.level_name} message for <strong>{alert.subbasin_name}</strong> through: <strong>{sel.join(', ') || 'no channels'}</strong>. This cannot be undone.</p>
      </Dialog>
    </article>
  );
}

export default function Alerts() {
  const [tab, setTab] = useState<AlertStatus>('draft');
  const { user } = useAuth();
  const summary = useQuery({ queryKey: ['alert-summary'], queryFn: api.alertSummary, refetchInterval: 60_000 });
  const channels = useQuery({ queryKey: ['channels'], queryFn: api.channels });
  const list = useQuery({ queryKey: ['alerts', tab], queryFn: () => api.alerts(tab) });
  const tiles = useMemo(() => [
    ['Pending verification', summary.data?.pending, 'text-accent-dark'], ['Approved, not dispatched', summary.data?.approved_not_dispatched, 'text-brand-dark'], ['Dispatched today', summary.data?.dispatched_today, 'text-brand-dark'],
  ] as const, [summary.data]);

  return (
    <>
      <PageHeader eyebrow="Alert review and dispatch" title="Review draft alerts"
        actions={<div className="flex flex-wrap gap-2"><Link to="/events" className="btn-outline">Observed events</Link><Link to="/audit" className="btn-outline"><ScrollText className="h-4 w-4" aria-hidden />Audit log</Link><button type="button" className="btn-ghost" onClick={() => { summary.refetch(); list.refetch(); }}><RefreshCw className="h-4 w-4" aria-hidden />Refresh</button></div>}>
        Signed in as {user?.full_name} ({user?.role}). Nothing is sent until an official approves and dispatches it.
      </PageHeader>
      <div className="container-x py-8">
        <div className="grid gap-3 sm:grid-cols-3">
          {tiles.map(([l, v, c]) => (
            <div key={l} className="card flex items-center justify-between px-5 py-4"><span className="text-sm font-semibold text-ink-soft">{l}</span>
              {summary.isLoading ? <Skeleton className="h-8 w-8" /> : <span className={`text-3xl font-extrabold ${c}`}>{v ?? 'n/a'}</span>}</div>))}
        </div>

        <div role="tablist" aria-label="Alert status" className="mt-8 flex gap-1 overflow-x-auto border-b border-brand-line">
          {TABS.map((t) => (
            <button key={t.key} role="tab" type="button" id={`tab-${t.key}`} aria-selected={tab === t.key} aria-controls="alert-panel" onClick={() => setTab(t.key)}
              className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-semibold ${tab === t.key ? 'border-accent text-brand-dark' : 'border-transparent text-ink-soft hover:text-ink'}`}>{t.label}</button>))}
        </div>
        <div id="alert-panel" role="tabpanel" aria-labelledby={`tab-${tab}`} className="mt-6 space-y-5">
          {list.isLoading ? <><Skeleton className="h-72" /><Skeleton className="h-72" /></> : list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> :
            (list.data ?? []).length === 0 ? <EmptyState title={`No ${TABS.find((t) => t.key === tab)?.label.toLowerCase()} alerts`}>Alerts will appear here after the next model run creates them.</EmptyState> :
              (list.data ?? []).map((a) => <AlertCard key={a.id} alert={a} channels={channels.data ?? []} />)}
        </div>
      </div>
    </>
  );
}
