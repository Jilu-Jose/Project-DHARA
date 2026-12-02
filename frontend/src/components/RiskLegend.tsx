import { LEVEL_STYLES } from '../lib/levels';
import type { SystemStatus } from '../api/types';

export function RiskLegend({ thresholds, className = '', compact = false }: { thresholds?: SystemStatus['thresholds']; className?: string; compact?: boolean }) {
  const t = thresholds;
  const range = (name: 'normal' | 'watch' | 'warning') => {
    if (!t) return '';
    if (name === 'normal') return `below ${Math.round(t.watch * 100)}%`;
    if (name === 'watch') return `${Math.round(t.watch * 100)}% to ${Math.round(t.warning * 100)}%`;
    return `${Math.round(t.warning * 100)}% and above`;
  };
  return (
    <ul className={`flex ${compact ? 'flex-wrap gap-x-4 gap-y-1' : 'flex-col gap-2'} ${className}`} aria-label="Alert level legend">
      {(['normal', 'watch', 'warning'] as const).map((n) => {
        const s = LEVEL_STYLES[n];
        return (
          <li key={n} className="flex items-center gap-2 text-xs text-ink">
            <span className="inline-block h-4 w-4 shrink-0 rounded-[4px] border-2" style={{ background: s.fill, opacity: 1, borderColor: s.color }} aria-hidden />
            <span className="font-semibold">{s.label}</span>
            {range(n) && <span className="text-ink-mute">{range(n)}</span>}
          </li>
        );
      })}
    </ul>
  );
}
