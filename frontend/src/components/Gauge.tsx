import { clamp } from '../lib/format';

/** Circular gauge; value 0..1 (or 0..100 with max). */
export function CircleGauge({ value, color = '#F57C20', size = 132, label, sub, stroke = 12 }: {
  value: number | null; color?: string; size?: number; label?: string; sub?: string; stroke?: number;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = value == null ? 0 : clamp(value, 0, 1);
  return (
    <div className="relative" style={{ width: size, height: size }} role="img" aria-label={`${label ?? 'Value'}: ${value == null ? 'not available' : Math.round(v * 100) + ' percent'}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#E3F1E6" strokeWidth={stroke} />
        {value != null && (
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={c} strokeDashoffset={c * (1 - v)} />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="text-3xl font-extrabold text-ink" style={{ fontSize: size * 0.26 }}>{value == null ? 'n/a' : `${Math.round(v * 100)}%`}</span>
        {sub && <span className="text-[10px] font-semibold uppercase tracking-wider text-ink-mute">{sub}</span>}
      </div>
    </div>
  );
}

/** Semi-circular gauge with marker lines (dry / trigger). Values in 0..100. */
export function SemiGauge({ value, dry, trigger, color = '#F57C20', width = 260 }: {
  value: number | null; dry?: number | null; trigger?: number | null; color?: string; width?: number;
}) {
  const stroke = 18;
  const r = (width - stroke) / 2;
  const cx = width / 2, cy = r + stroke / 2;
  const pt = (pct: number, rr = r) => {
    const a = Math.PI * (1 - clamp(pct, 0, 100) / 100);
    return [cx + rr * Math.cos(a), cy - rr * Math.sin(a)] as const;
  };
  const arc = (from: number, to: number) => {
    const [x1, y1] = pt(from), [x2, y2] = pt(to);
    return `M ${x1} ${y1} A ${r} ${r} 0 ${to - from > 50 ? 1 : 0} 1 ${x2} ${y2}`;
  };
  const tick = (pct: number, stroke2: string) => {
    const [x1, y1] = pt(pct, r - stroke / 2 - 3), [x2, y2] = pt(pct, r + stroke / 2 + 3);
    return <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={stroke2} strokeWidth={3} strokeLinecap="round" />;
  };
  return (
    <svg width="100%" viewBox={`0 0 ${width} ${cy + 18}`} style={{ maxWidth: width }} role="img"
      aria-label={`Soil moisture ${value == null ? 'not available' : Math.round(value) + ' percent'}`}>
      <path d={arc(0, 100)} fill="none" stroke="#E3F1E6" strokeWidth={stroke} strokeLinecap="round" />
      {value != null && value > 0 && <path d={arc(0, clamp(value, 0.5, 100))} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round" />}
      {dry != null && tick(dry, '#1E6B3A')}
      {trigger != null && tick(trigger, '#8E2A0B')}
      <text x={cx} y={cy - 6} textAnchor="middle" fontSize={width * 0.17} fontWeight={800} fill="#1F2A24">{value == null ? 'n/a' : `${Math.round(value)}%`}</text>
      <text x={cx} y={cy + 12} textAnchor="middle" fontSize={11} fontWeight={600} fill="#6B7770" letterSpacing="1">VOLUMETRIC</text>
    </svg>
  );
}
