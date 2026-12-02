import { useEffect, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, SlidersHorizontal, UserPlus, Users } from 'lucide-react';
import { api } from '../api/client';
import type { Role } from '../api/types';
import { useToast } from '../components/Toast';
import { Badge, ErrorState, PageHeader, Skeleton } from '../components/ui';

export default function Admin() {
  const toast = useToast();
  const qc = useQueryClient();
  const fail = (e: unknown) => toast.push('error', e instanceof Error ? e.message : 'Request failed');

  const subbasins = useQuery({ queryKey: ['subbasins'], queryFn: api.subbasins });
  const thresholds = useQuery({ queryKey: ['thresholds'], queryFn: api.thresholds });
  const users = useQuery({ queryKey: ['admin-users'], queryFn: api.users });

  const [scope, setScope] = useState<string>('');
  const [watch, setWatch] = useState('0.25');
  const [warning, setWarning] = useState('0.50');

  useEffect(() => {
    if (!thresholds.data) return;
    if (!scope) {
      setWatch(String(thresholds.data.default.watch));
      setWarning(String(thresholds.data.default.warning));
    } else {
      const ov = thresholds.data.overrides.find((o) => String(o.subbasin_id ?? '') === scope);
      if (ov) {
        setWatch(String(ov.watch));
        setWarning(String(ov.warning));
      }
    }
  }, [thresholds.data, scope]);

  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState<Role>('official');
  const [password, setPassword] = useState('');

  const saveThreshold = useMutation({
    mutationFn: () => api.setThreshold({ subbasin_id: scope ? Number(scope) : null, watch: Number(watch), warning: Number(warning) }),
    onSuccess: () => {
      toast.push('success', 'Alert thresholds updated');
      qc.invalidateQueries({ queryKey: ['thresholds'] });
      qc.invalidateQueries({ queryKey: ['status'] });
    },
    onError: fail,
  });

  const createUser = useMutation({
    mutationFn: () => api.createUser({ email: email.trim(), full_name: fullName.trim(), role, password }),
    onSuccess: (u) => {
      toast.push('success', `Created user ${u.email}`);
      setEmail(''); setFullName(''); setPassword('');
      qc.invalidateQueries({ queryKey: ['admin-users'] });
    },
    onError: fail,
  });

  const patchUser = useMutation({
    mutationFn: ({ id, body }: { id: number; body: { role?: Role; active?: boolean } }) => api.patchUser(id, body),
    onSuccess: () => {
      toast.push('success', 'User updated');
      qc.invalidateQueries({ queryKey: ['admin-users'] });
    },
    onError: fail,
  });

  const runNow = useMutation({
    mutationFn: api.runPipeline,
    onSuccess: (r) => toast.push('success', `Pipeline ${r.status}: ${r.n_forecasts} forecasts, ${r.n_alert_drafts} drafts`),
    onError: fail,
  });

  const onSaveThreshold = (e: FormEvent) => {
    e.preventDefault();
    saveThreshold.mutate();
  };

  const onCreateUser = (e: FormEvent) => {
    e.preventDefault();
    createUser.mutate();
  };

  return (
    <>
      <PageHeader
        eyebrow="System configuration"
        title="Admin console"
        actions={
          <button type="button" onClick={() => runNow.mutate()} disabled={runNow.isPending} className="btn-accent">
            <Play className="h-4 w-4" aria-hidden />{runNow.isPending ? 'Running pipeline...' : 'Run pipeline now'}
          </button>
        }
      >
        Configure Watch and Warning probability thresholds, manage operational user accounts, and trigger on-demand forecast cycles.
      </PageHeader>

      <div className="container-x grid gap-8 py-8 lg:grid-cols-2">
        <section aria-labelledby="thr-title" className="card p-6">
          <h2 id="thr-title" className="flex items-center gap-2 text-lg font-bold text-ink">
            <SlidersHorizontal className="h-5 w-5 text-brand" aria-hidden />Alert probability thresholds
          </h2>
          {thresholds.isLoading ? <Skeleton className="mt-4 h-48" /> : thresholds.isError ? <ErrorState error={thresholds.error} onRetry={() => thresholds.refetch()} /> : (
            <>
              <form onSubmit={onSaveThreshold} className="mt-4 space-y-4">
                <div>
                  <label htmlFor="thr-scope" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Target scope</label>
                  <select id="thr-scope" value={scope} onChange={(e) => setScope(e.target.value)} className="input">
                    <option value="">Global default (all sub-basins)</option>
                    {(subbasins.data?.features ?? []).map((f) => (
                      <option key={f.properties.id} value={String(f.properties.id)}>#{f.properties.id} — {f.properties.name}</option>
                    ))}
                  </select>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="thr-watch" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Watch threshold (0–1)</label>
                    <input id="thr-watch" type="number" step="0.0001" min="0.0001" max="0.9999" required value={watch} onChange={(e) => setWatch(e.target.value)} className="input" />
                  </div>
                  <div>
                    <label htmlFor="thr-warn" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Warning threshold (0–1)</label>
                    <input id="thr-warn" type="number" step="0.0001" min="0.0001" max="1" required value={warning} onChange={(e) => setWarning(e.target.value)} className="input" />
                  </div>
                </div>
                <button type="submit" disabled={saveThreshold.isPending} className="btn-primary">
                  {saveThreshold.isPending ? 'Saving...' : 'Save threshold'}
                </button>
              </form>

              {thresholds.data && thresholds.data.overrides.length > 0 && (
                <div className="mt-6 border-t border-brand-line/60 pt-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-ink-soft">Active database overrides</h3>
                  <ul className="mt-2 space-y-1.5 text-sm">
                    {thresholds.data.overrides.map((o, i) => (
                      <li key={i} className="flex items-center justify-between rounded-lg bg-brand-soft px-3 py-2">
                        <span className="font-medium text-ink">{o.subbasin_id === null ? 'Global override' : `Sub-basin #${o.subbasin_id}`}</span>
                        <span className="font-mono text-xs text-ink-soft">watch={o.watch} &middot; warn={o.warning}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </section>

        <section aria-labelledby="new-user-title" className="card p-6">
          <h2 id="new-user-title" className="flex items-center gap-2 text-lg font-bold text-ink">
            <UserPlus className="h-5 w-5 text-brand" aria-hidden />Create operational user
          </h2>
          <form onSubmit={onCreateUser} className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="u-name" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Full name</label>
                <input id="u-name" type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className="input" placeholder="DDMA Officer" />
              </div>
              <div>
                <label htmlFor="u-role" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Role</label>
                <select id="u-role" value={role} onChange={(e) => setRole(e.target.value as Role)} className="input">
                  <option value="viewer">Viewer</option>
                  <option value="official">Official</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="u-email" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Email</label>
              <input id="u-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="input" placeholder="officer@dhara.local" />
            </div>
            <div>
              <label htmlFor="u-pw" className="mb-1 block text-xs font-bold uppercase tracking-wider text-ink-soft">Password (min 8 chars)</label>
              <input id="u-pw" type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="input" />
            </div>
            <button type="submit" disabled={createUser.isPending} className="btn-primary">
              {createUser.isPending ? 'Creating...' : 'Create user'}
            </button>
          </form>
        </section>

        <section aria-labelledby="users-title" className="card overflow-x-auto lg:col-span-2">
          <div className="border-b border-brand-line px-6 py-4">
            <h2 id="users-title" className="flex items-center gap-2 text-lg font-bold text-ink">
              <Users className="h-5 w-5 text-brand" aria-hidden />Registered accounts
            </h2>
          </div>
          {users.isLoading ? <Skeleton className="m-6 h-40" /> : users.isError ? <div className="p-6"><ErrorState error={users.error} onRetry={() => users.refetch()} /></div> : (
            <table className="w-full min-w-[640px] text-left">
              <thead className="border-b border-brand-line bg-brand-soft">
                <tr>{['Name', 'Email', 'Role', 'Status', 'Actions'].map((h) => <th key={h} scope="col" className="th">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-brand-line/60">
                {(users.data ?? []).map((u) => (
                  <tr key={u.id}>
                    <td className="td font-semibold text-ink">{u.full_name}</td>
                    <td className="td font-mono text-xs">{u.email}</td>
                    <td className="td">
                      <select aria-label={`Role for ${u.email}`} value={u.role} disabled={patchUser.isPending}
                        onChange={(e) => patchUser.mutate({ id: u.id, body: { role: e.target.value as Role } })} className="input w-auto py-1 text-xs">
                        <option value="viewer">viewer</option>
                        <option value="official">official</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td className="td"><Badge tone={u.active ? 'ok' : 'warn'}>{u.active ? 'Active' : 'Disabled'}</Badge></td>
                    <td className="td">
                      <button type="button" disabled={patchUser.isPending}
                        onClick={() => patchUser.mutate({ id: u.id, body: { active: !u.active } })} className="btn-outline text-xs">
                        {u.active ? 'Disable' : 'Enable'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  );
}
