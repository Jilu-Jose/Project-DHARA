import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Check, Copy, ShieldCheck, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import { EmptyState, ErrorState, PageHeader, Skeleton } from '../components/ui';
import { formatIST, truncateHash } from '../lib/format';
import { useToast } from '../components/Toast';

function CopyHash({ value }: { value: string | null }) {
  const [done, setDone] = useState(false);
  if (!value) return <span className="text-ink-mute">-</span>;
  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-xs">
      <span title={value}>{truncateHash(value, 8)}</span>
      <button type="button" aria-label={`Copy hash ${value}`} className="rounded p-1 text-ink-mute hover:bg-brand-tint hover:text-brand"
        onClick={async () => { try { await navigator.clipboard.writeText(value); setDone(true); setTimeout(() => setDone(false), 1500); } catch { /* ignore */ } }}>
        {done ? <Check className="h-3.5 w-3.5 text-brand" /> : <Copy className="h-3.5 w-3.5" />}
      </button>
    </span>
  );
}

export default function Audit() {
  const toast = useToast();
  const q = useQuery({ queryKey: ['audit'], queryFn: () => api.audit(100) });
  const verify = useMutation({ mutationFn: api.auditVerify, onError: (e) => toast.push('error', e instanceof Error ? e.message : 'Verification failed') });
  const v = verify.data;
  return (
    <>
      <PageHeader eyebrow="Accountability" title="Audit log"
        actions={<button type="button" className="btn-primary" onClick={() => verify.mutate()} disabled={verify.isPending}><ShieldCheck className="h-4 w-4" aria-hidden />{verify.isPending ? 'Verifying...' : 'Verify chain'}</button>}>
        Every action is recorded in a hash chain. Each entry includes the hash of the one before it, so any later change is detectable.
      </PageHeader>
      <div className="container-x py-8">
        {v && (
          <div role="status" className={`mb-5 flex items-center gap-3 rounded-card border px-4 py-3 text-sm ${v.valid ? 'border-brand/40 bg-brand-tint text-brand-dark' : 'border-warn/50 bg-warn-tint text-[#8E2A0B]'}`}>
            {v.valid ? <ShieldCheck className="h-5 w-5" aria-hidden /> : <ShieldAlert className="h-5 w-5" aria-hidden />}
            <span>{v.valid ? `Chain verified: ${v.checked} entries checked, no tampering found.` : `Chain broken: first bad entry is #${v.first_bad_id} (${v.checked} checked).`}</span>
          </div>)}
        {q.isLoading ? <Skeleton className="h-72" /> : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (q.data ?? []).length === 0 ? <EmptyState title="No audit entries yet">Actions will be recorded here.</EmptyState> : (
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[860px] text-left">
              <caption className="sr-only">Audit log, newest first</caption>
              <thead className="border-b border-brand-line bg-brand-soft"><tr>{['#', 'Time (IST)', 'Actor', 'Action', 'Entity', 'Hash', 'Previous hash'].map((h) => <th key={h} scope="col" className="th">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-brand-line/60">
                {q.data!.map((e) => (
                  <tr key={e.id}><td className="td tabular-nums">{e.id}</td><td className="td whitespace-nowrap">{formatIST(e.ts)}</td><td className="td">{e.actor}</td>
                    <td className="td font-mono text-xs font-semibold">{e.action}</td><td className="td">{e.entity} #{e.entity_id}</td>
                    <td className="td"><CopyHash value={e.hash} /></td><td className="td"><CopyHash value={e.prev_hash} /></td></tr>))}
              </tbody>
            </table>
          </div>)}
      </div>
    </>
  );
}
