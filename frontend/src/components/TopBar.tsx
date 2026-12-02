import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Menu as MenuIcon, X, Home, Map as MapIcon, Layers, BellRing, BarChart3, Workflow, Database, Info, LogIn, LogOut, ArrowRight, ScrollText, ClipboardList, Settings } from 'lucide-react';
import { Logo } from './Logo';
import { useStatus } from '../api/hooks';
import { useAuth } from '../auth/AuthContext';
import { formatDateIST, formatTimeIST } from '../lib/format';

const ITEMS = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/map', label: 'Live Map', icon: MapIcon },
  { to: '/subbasins', label: 'Sub-basins', icon: Layers },
  { to: '/alerts', label: 'Alerts', icon: BellRing },
  { to: '/performance', label: 'Model Performance', icon: BarChart3 },
  { to: '/how-it-works', label: 'How It Works', icon: Workflow },
  { to: '/data-sources', label: 'Data Sources', icon: Database },
  { to: '/about', label: 'About', icon: Info },
];

export function TopBar() {
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const nav = useNavigate();
  const { user, logout } = useAuth();
  const { data: status, isError } = useStatus();
  const wrap = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => { setOpen(false); }, [loc.pathname]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent | TouchEvent) => {
      if (wrap.current && !wrap.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); }
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('touchstart', onDown);
    document.addEventListener('keydown', onKey);
    panel.current?.querySelector<HTMLElement>('a,button')?.focus();
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('touchstart', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const onBlurWrap = (e: React.FocusEvent) => {
    if (open && e.relatedTarget && wrap.current && !wrap.current.contains(e.relatedTarget as Node)) setOpen(false);
  };

  return (
    <header className="sticky top-0 z-[1500] border-b border-brand-line/70 bg-white/95 backdrop-blur">
      <div className="container-x flex h-16 items-center justify-between gap-3">
        <Link to="/" aria-label="DHARA home" className="shrink-0"><Logo /></Link>

        <div className="hidden min-w-0 items-center gap-2.5 rounded-full bg-brand-tint px-4 py-1.5 text-sm md:flex" role="status" aria-live="off">
          <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${isError ? 'bg-warn' : 'bg-brand live-dot'}`} aria-hidden />
          <span className="font-semibold text-brand-dark">{isError ? 'Basin status unavailable' : 'Beas basin: live monitoring'}</span>
          {status && (
            <>
              <span className="text-ink-mute" aria-hidden>&bull;</span>
              <time dateTime={status.now} className="whitespace-nowrap text-ink-soft">{formatDateIST(status.now)}, {formatTimeIST(status.now)}</time>
            </>
          )}
        </div>

        <div ref={wrap} className="relative" onBlur={onBlurWrap}>
          <button ref={btn} type="button" aria-expanded={open} aria-controls="site-menu" aria-haspopup="true"
            onClick={() => setOpen((v) => !v)}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-tint px-3.5 py-2 text-sm font-semibold text-brand-dark hover:bg-brand-line">
            {open ? <X className="h-5 w-5" aria-hidden /> : <MenuIcon className="h-5 w-5" aria-hidden />}
            Menu
          </button>
          {open && (
            <div id="site-menu" ref={panel} role="navigation" aria-label="Main menu"
              className="drop-in fixed inset-x-3 top-[68px] max-h-[calc(100vh-80px)] overflow-y-auto rounded-card border border-brand-line bg-white p-2 shadow-pop sm:absolute sm:inset-x-auto sm:right-0 sm:top-[calc(100%+10px)] sm:w-80">
              <ul className="grid gap-0.5">
                {ITEMS.map(({ to, label, icon: Icon, end }) => (
                  <li key={to}>
                    <NavLink to={to} end={end}
                      className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${isActive ? 'bg-brand-tint text-brand-dark' : 'text-ink hover:bg-brand-soft'}`}>
                      <Icon className="h-[18px] w-[18px] text-brand" aria-hidden />{label}
                    </NavLink>
                  </li>
                ))}
                {user && (
                  <>
                    <li>
                      <NavLink to="/events" className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${isActive ? 'bg-brand-tint text-brand-dark' : 'text-ink hover:bg-brand-soft'}`}>
                        <ClipboardList className="h-[18px] w-[18px] text-brand" aria-hidden />Flood Events
                      </NavLink>
                    </li>
                    {(user.role === 'official' || user.role === 'admin') && (
                      <li>
                        <NavLink to="/audit" className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${isActive ? 'bg-brand-tint text-brand-dark' : 'text-ink hover:bg-brand-soft'}`}>
                          <ScrollText className="h-[18px] w-[18px] text-brand" aria-hidden />Audit Log
                        </NavLink>
                      </li>
                    )}
                    {user.role === 'admin' && (
                      <li>
                        <NavLink to="/admin" className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${isActive ? 'bg-brand-tint text-brand-dark' : 'text-ink hover:bg-brand-soft'}`}>
                          <Settings className="h-[18px] w-[18px] text-brand" aria-hidden />Admin Console
                        </NavLink>
                      </li>
                    )}
                  </>
                )}
              </ul>
              <div className="my-2 border-t border-brand-line/70" />
              <div className="grid gap-2 p-1">
                {user ? (
                  <button type="button" className="btn-outline w-full" onClick={() => { logout(); setOpen(false); nav('/'); }}>
                    <LogOut className="h-4 w-4" aria-hidden />Sign out <span className="font-normal text-ink-mute">({user.full_name})</span>
                  </button>
                ) : (
                  <Link to="/login" className="btn-outline w-full"><LogIn className="h-4 w-4" aria-hidden />Sign in</Link>
                )}
                <Link to="/map" className="btn-accent w-full">Open Dashboard<ArrowRight className="h-4 w-4" aria-hidden /></Link>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
