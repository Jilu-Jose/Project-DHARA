import { useId } from 'react';

export function LogoMark({ size = 36, className = '' }: { size?: number; className?: string }) {
  const id = useId();
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label="DHARA logo" className={className}>
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2A8A4D" />
          <stop offset="1" stopColor="#1E6B3A" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="15" fill={`url(#g${id})`} />
      <path d="M5 51 23 25l9 12 6-8.5L59 51z" fill="#fff" opacity=".96" />
      <path d="M23 25l5.2 7-3.6-1.6-2.4 3.3-3-4.2z" fill="#E3F1E6" />
      <path d="M32 7c6.2 8 10.4 13.2 10.4 18.3a10.4 10.4 0 0 1-20.8 0C21.6 20.2 25.8 15 32 7z" fill="#F57C20" />
      <path d="M26.6 26.4a5.2 5.2 0 0 0 4.2 5.2" stroke="#fff" strokeWidth="2.2" fill="none" strokeLinecap="round" opacity=".9" />
    </svg>
  );
}

export function Logo({ subtitle = true, light = false }: { subtitle?: boolean; light?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark size={38} />
      <span className="flex flex-col leading-none">
        <span className={`text-xl font-extrabold tracking-tight ${light ? 'text-white' : 'text-brand'}`}>DHARA</span>
        {subtitle && (
          <span className={`mt-1 hidden text-[10px] font-semibold uppercase tracking-[0.12em] sm:block ${light ? 'text-white/80' : 'text-ink-mute'}`}>
            Flash-flood early warning
          </span>
        )}
      </span>
    </span>
  );
}
