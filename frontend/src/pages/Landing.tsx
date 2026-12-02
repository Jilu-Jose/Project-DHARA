import { Link } from 'react-router-dom';
import { ArrowRight, Eye, Brain, BellRing, ShieldCheck, Gauge as GaugeIcon, UserCheck, Satellite, CloudRain, Mountain, Waves, Thermometer, CloudLightning } from 'lucide-react';
import { useLatest, useStatus, useSubbasins } from '../api/hooks';
import { IMAGES } from '../config/images';
import { LevelBadge, Skeleton } from '../components/ui';
import { SubbasinMap } from '../components/SubbasinMap';
import { RiskLegend } from '../components/RiskLegend';
import { formatPct, formatNum, formatTimeIST, formatPlainDate } from '../lib/format';
import { LEVEL_STYLES } from '../lib/levels';

const SOURCES = [
  { icon: Satellite, label: 'GPM IMERG satellite rainfall' },
  { icon: CloudRain, label: 'ECMWF IFS rainfall forecast' },
  { icon: Waves, label: 'SMAP soil moisture' },
  { icon: Thermometer, label: 'ERA5-Land reanalysis' },
  { icon: Mountain, label: 'NASADEM terrain' },
  { icon: CloudLightning, label: 'HiFlo-DAT flood events' },
];

export default function Landing() {
  const { data: status } = useStatus();
  const { data: latest } = useLatest(1);
  const { data: subs } = useSubbasins();
  const top = [...(latest?.items ?? [])].sort((a, b) => (b.probability ?? 0) - (a.probability ?? 0)).slice(0, 3);
  const horizon = status ? Object.keys(status.horizon_labels).length : null;

  return (
    <>
      {/* HERO */}
      <section className="relative isolate overflow-hidden bg-brand-soft">
        <img src={IMAGES.hero.src} alt={IMAGES.hero.alt} className="absolute inset-0 -z-10 h-full w-full object-cover object-bottom" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-white/90 via-white/50 to-transparent lg:via-white/20" aria-hidden />
        <div className="container-x grid min-h-[560px] items-center gap-10 py-14 lg:grid-cols-[1.1fr_0.9fr] lg:py-20">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full bg-white/80 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-brand shadow-card"><span className="h-2 w-2 rounded-full bg-accent" aria-hidden />Beas basin, Himachal Pradesh</p>
            <h1 className="mt-5 text-4xl font-extrabold leading-[1.05] text-brand-dark sm:text-5xl lg:text-6xl">Warning time for every sub-basin.</h1>
            <p className="mt-5 max-w-xl text-lg text-ink">
              Day-ahead flash-flood probabilities built from satellite rainfall, weather forecasts and soil moisture. Calibrated, with uncertainty shown, and every alert approved by an official.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to="/map" className="btn-accent px-6 py-3 text-base">View Live Forecast<ArrowRight className="h-5 w-5" aria-hidden /></Link>
              <Link to="/how-it-works" className="btn-outline bg-white/90 px-6 py-3 text-base">How It Works</Link>
            </div>
          </div>

          <aside aria-label="Live risk summary" className="rounded-2xl border border-white/70 bg-white/75 p-5 shadow-pop backdrop-blur-md lg:ml-auto lg:w-full lg:max-w-md">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-brand-dark">Basin risk summary</h2>
              {latest && <span className="text-xs text-ink-soft">Valid {formatPlainDate(latest.valid_date)}</span>}
            </div>
            {status ? (
              <div className="mt-4 grid grid-cols-3 gap-2 text-center">
                {(['normal', 'watch', 'warning'] as const).map((n) => (
                  <div key={n} className="rounded-lg px-2 py-3" style={{ background: LEVEL_STYLES[n].tint }}>
                    <div className="text-2xl font-extrabold" style={{ color: LEVEL_STYLES[n].text }}>{status.counts[n]}</div>
                    <div className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: LEVEL_STYLES[n].text }}>{LEVEL_STYLES[n].label}</div>
                  </div>
                ))}
              </div>
            ) : <Skeleton className="mt-4 h-20" />}
            <ul className="mt-4 divide-y divide-brand-line/70">
              {latest ? top.map((i) => (
                <li key={i.subbasin_id}>
                  <Link to={`/subbasins/${i.subbasin_id}`} className="flex items-center justify-between gap-2 py-2.5 text-sm hover:text-brand">
                    <span className="min-w-0 truncate font-medium">{i.name}</span>
                    <span className="flex shrink-0 items-center gap-2"><span className="font-bold tabular-nums">{formatPct(i.probability)}</span><LevelBadge level={i.level} size="sm" /></span>
                  </Link>
                </li>
              )) : [0, 1, 2].map((k) => <li key={k} className="py-2"><Skeleton className="h-6" /></li>)}
            </ul>
            <p className="mt-2 text-xs text-ink-mute">Highest-probability sub-basins for tomorrow{status?.last_run ? `. Updated ${formatTimeIST(status.last_run.issued_at)}` : ''}.</p>
          </aside>
        </div>
      </section>

      {/* STATS */}
      <section aria-label="System at a glance" className="container-x -mt-8 relative z-10">
        <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-brand-line bg-brand-line shadow-card lg:grid-cols-4">
          {[
            { k: 'Sub-basins monitored', v: status ? String(status.basin.n_subbasins) : null, s: status?.basin.name },
            { k: 'Basin area', v: status ? `${formatNum(status.basin.area_km2, 0)} km²` : null, s: 'Contributing area' },
            { k: 'Forecast horizon', v: horizon ? `${horizon} days ahead` : null, s: status ? Object.values(status.horizon_labels).join(' and ') : undefined },
            { k: 'Human in the loop', v: 'Every alert approved', s: 'By an authorised official' },
          ].map((s) => (
            <div key={s.k} className="bg-white px-5 py-5">
              <dt className="text-xs font-semibold uppercase tracking-wider text-ink-mute">{s.k}</dt>
              <dd className="mt-1 text-2xl font-extrabold text-brand-dark sm:text-3xl">{s.v ?? <Skeleton className="h-8 w-24" />}</dd>
              <dd className="mt-0.5 text-xs text-ink-soft">{s.s}</dd>
            </div>
          ))}
        </dl>
      </section>

      {/* PROBLEM */}
      <section className="container-x py-20">
        <div className="grid items-center gap-10 lg:grid-cols-2">
          <figure className="overflow-hidden rounded-card shadow-card">
            <img src={IMAGES.problem.src} alt={IMAGES.problem.alt} className="aspect-[4/3] w-full object-cover" loading="lazy" />
            {IMAGES.problem.caption && <figcaption className="bg-brand-soft px-4 py-2 text-xs text-ink-soft">{IMAGES.problem.caption}</figcaption>}
          </figure>
          <div>
            <p className="eyebrow">The problem</p>
            <h2 className="mt-2 text-3xl font-extrabold text-brand-dark sm:text-4xl">Why mountain flood forecasting falls short</h2>
            <p className="mt-4 text-ink-soft">In July 2023, intense monsoon rainfall brought floods and landslides across Himachal Pradesh, including the Beas valley. Steep catchments respond within hours, and warnings that arrive late leave little time to move people and close roads.</p>
            <ul className="mt-6 space-y-3">
              {[
                [GaugeIcon, 'Sparse gauges', 'Few rain and river gauges cover high, steep catchments, so rainfall is often under-measured.'],
                [CloudLightning, 'Fast response', 'Small sub-basins react quickly to intense rain on saturated soil.'],
                [Brain, 'Raw forecasts are not probabilities', 'Weather-model rainfall must be bias-corrected and turned into calibrated flood probabilities.'],
              ].map(([I, t, d]) => {
                const Icon = I as typeof Eye;
                return (
                  <li key={t as string} className="flex gap-3 rounded-card bg-brand-soft p-4">
                    <Icon className="mt-0.5 h-5 w-5 shrink-0 text-accent" aria-hidden />
                    <div><h3 className="font-semibold text-ink">{t as string}</h3><p className="text-sm text-ink-soft">{d as string}</p></div>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </section>

      {/* THREE STEPS */}
      <section className="bg-brand-soft py-20">
        <div className="container-x">
          <div className="mx-auto max-w-2xl text-center">
            <p className="eyebrow">How it works</p>
            <h2 className="mt-2 text-3xl font-extrabold text-brand-dark sm:text-4xl">From remote sensing to action in three steps</h2>
          </div>
          <ol className="mt-12 grid gap-6 md:grid-cols-3">
            {[
              [Eye, 'Observe', 'Satellite rainfall, forecast rainfall and soil moisture are collected for every sub-basin and bias-corrected against ground truth.'],
              [Brain, 'Understand', 'A hydrological model estimates runoff and compares it with history. A calibrated event head converts it to a flood probability.'],
              [BellRing, 'Warn', 'Probabilities cross cost-loss thresholds, a draft alert is prepared in English and Hindi, and an official approves before dispatch.'],
            ].map(([I, t, d], n) => {
              const Icon = I as typeof Eye;
              return (
                <li key={t as string} className="card relative p-6">
                  <span className="absolute right-5 top-5 text-5xl font-extrabold text-brand-tint" aria-hidden>{n + 1}</span>
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand text-white"><Icon className="h-5 w-5" aria-hidden /></span>
                  <h3 className="mt-4 text-xl font-bold text-ink">{t as string}</h3>
                  <p className="mt-2 text-sm text-ink-soft">{d as string}</p>
                </li>
              );
            })}
          </ol>
          <div className="mt-10 flex flex-wrap justify-center gap-2" aria-label="Data sources">
            {SOURCES.map(({ icon: I, label }) => (
              <span key={label} className="inline-flex items-center gap-2 rounded-full border border-brand-line bg-white px-3.5 py-1.5 text-xs font-semibold text-ink-soft"><I className="h-4 w-4 text-brand" aria-hidden />{label}</span>
            ))}
            <Link to="/data-sources" className="inline-flex items-center gap-1 rounded-full bg-brand px-3.5 py-1.5 text-xs font-semibold text-white">Live source status<ArrowRight className="h-3.5 w-3.5" aria-hidden /></Link>
          </div>
        </div>
      </section>

      {/* MAP PREVIEW */}
      <section className="container-x py-20">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div><p className="eyebrow">Live preview</p><h2 className="mt-2 text-3xl font-extrabold text-brand-dark sm:text-4xl">Sub-basin risk at a glance</h2></div>
          <Link to="/map" className="btn-outline">Open full map<ArrowRight className="h-4 w-4" aria-hidden /></Link>
        </div>
        <div className="mt-8 grid gap-4 lg:grid-cols-[1fr_240px]">
          <Link to="/map" aria-label="Open the live map" className="relative block h-[360px] overflow-hidden rounded-card border border-brand-line shadow-card sm:h-[440px]">
            {subs ? <SubbasinMap collection={subs} items={latest?.items} interactive={false} showLabels={false} className="pointer-events-none h-full w-full" ariaLabel="Preview map of sub-basins" /> : <Skeleton className="h-full w-full" />}
          </Link>
          <div className="card p-5 self-start">
            <h3 className="text-sm font-bold uppercase tracking-wider text-ink">Legend</h3>
            <RiskLegend thresholds={status?.thresholds} className="mt-3" />
            <p className="mt-4 text-xs text-ink-mute">Colours show tomorrow&apos;s alert level for each sub-basin.</p>
          </div>
        </div>
      </section>

      {/* TRUST */}
      <section className="bg-brand-soft py-20">
        <div className="container-x">
          <div className="mx-auto max-w-2xl text-center"><p className="eyebrow">Built for trust</p><h2 className="mt-2 text-3xl font-extrabold text-brand-dark sm:text-4xl">Designed for decisions where lives are at stake</h2></div>
          <div className="mt-12 grid gap-6 md:grid-cols-3">
            {[
              [GaugeIcon, 'Calibrated probabilities', 'A forecast of 40% should verify about 40% of the time. Reliability is measured and published on the Model Performance page.'],
              [ShieldCheck, 'Uncertainty shown, never hidden', 'Every probability carries a confidence range and the data completeness behind it, so officials know how much to trust it.'],
              [UserCheck, 'Every alert is official-approved', 'The system only drafts. A named official reviews, edits, approves and dispatches. All actions are written to a tamper-evident audit log.'],
            ].map(([I, t, d]) => {
              const Icon = I as typeof Eye;
              return <div key={t as string} className="card p-6"><Icon className="h-7 w-7 text-accent" aria-hidden /><h3 className="mt-4 text-lg font-bold">{t as string}</h3><p className="mt-2 text-sm text-ink-soft">{d as string}</p></div>;
            })}
          </div>
        </div>
      </section>

      {/* GALLERY */}
      <section className="container-x py-16" aria-label="Gallery">
        <div className="grid gap-4 sm:grid-cols-3">
          {IMAGES.gallery.map((g) => (
            <figure key={g.src} className="group relative overflow-hidden rounded-card shadow-card">
              <img src={g.src} alt={g.alt} loading="lazy" className="aspect-[3/2] w-full object-cover transition-transform duration-500 group-hover:scale-105" />
              {g.caption && <figcaption className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-brand-dark/85 to-transparent px-4 pb-3 pt-8 text-sm font-semibold text-white">{g.caption}</figcaption>}
            </figure>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="relative isolate overflow-hidden bg-brand">
        <img src={IMAGES.cta.src} alt="" aria-hidden className="absolute inset-0 -z-10 h-full w-full object-cover object-bottom" />
        <div className="container-x flex flex-col items-start justify-between gap-6 py-14 md:flex-row md:items-center">
          <h2 className="max-w-2xl text-3xl font-extrabold text-white sm:text-4xl">Protecting lives and infrastructure across the Beas basin.</h2>
          <Link to="/map" className="btn-accent px-6 py-3 text-base">See today&apos;s forecast<ArrowRight className="h-5 w-5" aria-hidden /></Link>
        </div>
      </section>
    </>
  );
}
