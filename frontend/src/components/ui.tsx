import type { ReactNode } from 'react';
import { AlertTriangle, Inbox, Loader2, RefreshCw } from 'lucide-react';
import { levelStyle } from '../lib/levels';
import type { LevelName } from '../api/types';

export function cx(...a: (string | false | null | undefined)[]) { return a.filter(Boolean).join(' '); }

export function Card({ children, className = '', as: Tag = 'div' }: { children: ReactNode; className?: string; as?: 'div' | 'section' | 'article' }) {
  return <Tag className={cx('card', className)}>{children}</Tag>;
}

export function LevelBadge({ level, size = 'md', label }: { level: number | LevelName; size?: 'sm' | 'md'; label?: string }) {
  const s = levelStyle(level);
  return (
    <span
      className={cx('inline-flex items-center gap-1.5 rounded-full font-semibold whitespace-nowrap', size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs')}
      style={{ background: s.tint, color: s.text }}
    >
      <span className="h-2 w-2 rounded-full" style={{ background: s.color }} aria-hidden />
      {label ?? s.label}
    </span>
  );
}

type Tone = 'green' | 'orange' | 'warn' | 'neutral';
const TONES: Record<Tone, string> = {
  green: 'bg-brand-tint text-brand-dark',
  orange: 'bg-accent-tint text-[#8F4308]',
  warn: 'bg-warn-tint text-[#8E2A0B]',
  neutral: 'bg-[#EEF1EE] text-ink-soft',
};
export function Badge({ children, tone = 'neutral', className = '', title }: { children: ReactNode; tone?: Tone; className?: string; title?: string }) {
  return <span title={title} className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold whitespace-nowrap', TONES[tone], className)}>{children}</span>;
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={cx('skeleton', className)} aria-hidden />;
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return <span role="status" className="inline-flex items-center gap-2 text-sm text-ink-soft"><Loader2 className="h-4 w-4 animate-spin" aria-hidden />{label}</span>;
}

export function EmptyState({ title, children, icon, action }: { title: string; children?: ReactNode; icon?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-card border border-dashed border-brand-line bg-brand-soft px-6 py-10 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-white text-brand shadow-card">{icon ?? <Inbox className="h-5 w-5" aria-hidden />}</div>
      <h3 className="text-base font-semibold text-ink">{title}</h3>
      {children && <p className="mt-1.5 max-w-md text-sm text-ink-soft">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, title = 'Could not load this data' }: { error?: unknown; onRetry?: () => void; title?: string }) {
  const msg = error instanceof Error ? error.message : 'Something went wrong.';
  return (
    <div role="alert" className="flex flex-col items-center rounded-card border border-warn/30 bg-warn-tint/50 px-6 py-8 text-center">
      <AlertTriangle className="mb-2 h-6 w-6 text-warn" aria-hidden />
      <h3 className="text-base font-semibold text-ink">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-ink-soft">{msg}</p>
      {onRetry && <button type="button" onClick={onRetry} className="btn-outline mt-4"><RefreshCw className="h-4 w-4" aria-hidden />Try again</button>}
    </div>
  );
}

export function PageHeader({ eyebrow, title, children, actions }: { eyebrow?: string; title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="border-b border-brand-line/60 bg-gradient-to-b from-brand-soft to-white">
      <div className="container-x flex flex-wrap items-end justify-between gap-4 py-8 sm:py-10">
        <div className="max-w-3xl">
          {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
          <h1 className="text-3xl font-extrabold text-brand-dark sm:text-4xl">{title}</h1>
          {children && <p className="mt-3 text-base text-ink-soft">{children}</p>}
        </div>
        {actions}
      </div>
    </div>
  );
}

export function SkeletonCards({ n = 6, h = 'h-40' }: { n?: number; h?: string }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: n }).map((_, i) => <Skeleton key={i} className={h} />)}
    </div>
  );
}

export function Stat({ label, value, sub, accent }: { label: string; value: ReactNode; sub?: ReactNode; accent?: boolean }) {
  return (
    <div className="rounded-lg bg-brand-soft px-3.5 py-3">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-soft">{label}</div>
      <div className={cx('mt-0.5 text-xl font-bold', accent ? 'text-accent-dark' : 'text-brand-dark')}>{value}</div>
      {sub && <div className="text-xs text-ink-mute">{sub}</div>}
    </div>
  );
}
