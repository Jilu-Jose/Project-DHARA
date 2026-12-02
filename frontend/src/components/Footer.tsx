import { Link } from 'react-router-dom';
import { Phone } from 'lucide-react';
import { LogoMark } from './Logo';
import { SITE } from '../config/site';

export function Footer() {
  const numbers = [SITE.emergency.national, ...SITE.emergency.extras];
  return (
    <footer className="mt-auto border-t border-brand-line bg-brand-soft">
      <div className="container-x grid gap-8 py-10 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <div className="flex items-center gap-2"><LogoMark size={30} /><span className="text-lg font-extrabold text-brand">DHARA</span></div>
          <p className="mt-3 text-sm text-ink-soft">{SITE.fullName}. Day-ahead flash-flood early warning for the Beas basin, Himachal Pradesh.</p>
        </div>
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-ink">Project</h2>
          <ul className="mt-3 space-y-1.5 text-sm text-ink-soft">
            <li>{SITE.institution}</li>
            <li>{SITE.hackathon}</li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-ink">Explore</h2>
          <ul className="mt-3 space-y-1.5 text-sm">
            {[['/map', 'Live Map'], ['/how-it-works', 'How It Works'], ['/performance', 'Model Performance'], ['/data-sources', 'Data Sources'], ['/about', 'About and limitations']].map(([to, l]) => (
              <li key={to}><Link to={to} className="text-brand underline-offset-2 hover:underline">{l}</Link></li>
            ))}
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-ink">Emergency</h2>
          <ul className="mt-3 space-y-1.5 text-sm text-ink-soft">
            {numbers.map((n) => (
              <li key={n.number} className="flex items-center gap-2"><Phone className="h-4 w-4 text-accent" aria-hidden />{n.label}: <a className="font-bold text-ink underline-offset-2 hover:underline" href={`tel:${n.number}`}>{n.number}</a></li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-ink-mute">In an emergency, call the number above. DHARA does not replace official instructions.</p>
        </div>
      </div>
      <div className="border-t border-brand-line/70">
        <div className="container-x py-4 text-xs text-ink-mute">{SITE.project}. {SITE.institution}.</div>
      </div>
    </footer>
  );
}
