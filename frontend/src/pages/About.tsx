import { Link } from 'react-router-dom';
import { AlertOctagon, Clock, Percent, Mail, Users, Target } from 'lucide-react';
import { PageHeader } from '../components/ui';
import { SITE } from '../config/site';

export default function About() {
  return (
    <>
      <PageHeader eyebrow="About" title="About DHARA">{SITE.fullName}. A day-ahead flash-flood early-warning prototype for the Beas basin, Himachal Pradesh.</PageHeader>
      <div className="container-x grid gap-6 py-10 lg:grid-cols-3">
        <section className="card p-6 lg:col-span-2">
          <h2 className="flex items-center gap-2 text-xl font-bold"><Target className="h-5 w-5 text-brand" aria-hidden />The project</h2>
          <p className="mt-3 text-ink-soft">DHARA combines satellite rainfall, weather-model forecasts and soil moisture to estimate, for each sub-basin, the probability of a flash flood tomorrow and the day after. Probabilities are calibrated and shown with uncertainty. A human official reviews every alert before it is sent.</p>
          <p className="mt-3 text-ink-soft">The project is developed at {SITE.institution} for {SITE.hackathon}. See <Link className="font-semibold text-brand underline" to="/how-it-works">How It Works</Link> for the method and <Link className="font-semibold text-brand underline" to="/performance">Model Performance</Link> for verified skill.</p>
        </section>
        <section className="card p-6"><h2 className="flex items-center gap-2 text-xl font-bold"><Users className="h-5 w-5 text-brand" aria-hidden />Team</h2>
          <p className="mt-3 text-sm text-ink-soft">Team member names and roles will be added here.</p></section>
        <section className="card p-6 lg:col-span-3" aria-labelledby="lim">
          <h2 id="lim" className="flex items-center gap-2 text-xl font-bold"><AlertOctagon className="h-5 w-5 text-warn" aria-hidden />Limitations</h2>
          <ul className="mt-4 grid gap-4 md:grid-cols-3">
            {[[AlertOctagon, 'Not for GLOFs or dam-burst floods', 'DHARA targets rainfall-driven flash floods. Glacial-lake outburst floods and landslide-dam bursts are not modelled.'],
              [Clock, 'Day-level lead time', 'Forecasts are for tomorrow and the day after. They do not give hour-level timing of a flood peak.'],
              [Percent, 'Probabilities, not certainty', 'A 40% probability means the event is expected about 4 times in 10 such forecasts. Low probability does not mean zero risk.']].map(([I, t, d]) => {
              const Icon = I as typeof Clock; return <li key={t as string} className="rounded-lg bg-brand-soft p-4"><Icon className="h-5 w-5 text-accent" aria-hidden /><h3 className="mt-2 font-bold">{t as string}</h3><p className="mt-1 text-sm text-ink-soft">{d as string}</p></li>; })}
          </ul>
        </section>
        <section className="card p-6 lg:col-span-3"><h2 className="flex items-center gap-2 text-xl font-bold"><Mail className="h-5 w-5 text-brand" aria-hidden />Contact</h2>
          <p className="mt-3 text-sm text-ink-soft">{SITE.contact.note} <a className="font-semibold text-brand underline" href={`mailto:${SITE.contact.email}`}>{SITE.contact.email}</a></p>
          <p className="mt-2 text-sm text-ink-soft">In an emergency call <a className="font-bold text-ink underline" href={`tel:${SITE.emergency.national.number}`}>{SITE.emergency.national.number}</a>.</p></section>
      </div>
    </>
  );
}
