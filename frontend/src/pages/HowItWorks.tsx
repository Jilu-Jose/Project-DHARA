import { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { ArrowDown, ArrowRight, CloudRain, SlidersHorizontal, Waves, Activity, Target, Scale, UserCheck, Layers, Check } from 'lucide-react';
import { PageHeader } from '../components/ui';
import { MODE_INFO } from '../lib/levels';

function Tex({ tex, block = true }: { tex: string; block?: boolean }) {
  const html = useMemo(() => katex.renderToString(tex, { displayMode: block, throwOnError: false }), [tex, block]);
  return <div className="overflow-x-auto py-1" dangerouslySetInnerHTML={{ __html: html }} />;
}

const STEPS = [
  { icon: CloudRain, tag: 'Inputs', title: 'Satellite rain, forecast rain, soil, terrain', text: 'GPM IMERG observed rainfall, ECMWF IFS forecast rainfall, SMAP soil moisture, ERA5-Land and static terrain for each sub-basin.' },
  { icon: SlidersHorizontal, tag: 'Pre-processing', title: 'Bias-corrected rainfall', text: 'Satellite and forecast rainfall are adjusted against reference data so systematic over- or under-estimation is removed before modelling.' },
  { icon: Waves, tag: 'Stage 1', title: 'Hindcast-forecast LSTM', text: 'A neural network trained on many basins estimates streamflow from the past weeks of weather and from the forecast days ahead.' },
  { icon: Activity, tag: 'Stage 2', title: 'Runoff anomaly percentile', text: 'Modelled runoff is ranked against its own history for the season. A high percentile means unusually high flow.' },
  { icon: Target, tag: 'Stage 3', title: 'Calibrated event head', text: 'A small logistic model turns the runoff anomaly and rainfall drivers into a flood probability, then calibrated so probabilities match observed frequencies.' },
  { icon: Scale, tag: 'Decision', title: 'Cost-loss alert thresholds', text: 'Watch and warning levels come from the cost of acting versus the loss of being caught unprepared.' },
  { icon: UserCheck, tag: 'Human approval', title: 'An official approves every alert', text: 'DHARA drafts bilingual messages. A named official reviews, edits, approves and dispatches. Nothing is sent automatically.' },
];

export default function HowItWorks() {
  return (
    <>
      <PageHeader eyebrow="Method" title="How DHARA works">From raw satellite data to an approved alert, in plain language.</PageHeader>
      <div className="container-x py-10">
        <ol className="grid gap-3 lg:grid-cols-1" aria-label="Pipeline">
          {STEPS.map((s, i) => (
            <li key={s.tag}>
              <div className="card flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
                <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl text-white ${i === STEPS.length - 1 ? 'bg-accent' : 'bg-brand'}`}><s.icon className="h-6 w-6" aria-hidden /></span>
                <div className="min-w-0 flex-1"><p className="eyebrow">{s.tag}</p><h2 className="text-lg font-bold text-ink">{s.title}</h2><p className="mt-1 text-sm text-ink-soft">{s.text}</p></div>
                <span className="hidden text-3xl font-extrabold text-brand-tint sm:block" aria-hidden>{String(i + 1).padStart(2, '0')}</span>
              </div>
              {i < STEPS.length - 1 && <div className="flex justify-center py-1 text-brand/60" aria-hidden><ArrowDown className="h-5 w-5" /></div>}
            </li>))}
        </ol>

        <section className="mt-16" aria-labelledby="eq">
          <p className="eyebrow">The mathematics</p>
          <h2 id="eq" className="mt-1 text-2xl font-extrabold text-brand-dark">Key equations</h2>
          <div className="mt-6 grid gap-5 lg:grid-cols-2 [&>*]:min-w-0">
            <div className="card p-6"><h3 className="font-bold">Calibrated logistic event head</h3>
              <Tex tex={String.raw`p \;=\; \sigma\!\left(a\,\bigl(\beta_0 + \boldsymbol{\beta}^{\top}\mathbf{x}\bigr) + b\right), \qquad \sigma(u)=\frac{1}{1+e^{-u}}`} />
              <p className="mt-2 text-sm text-ink-soft">Here <i>x</i> holds the runoff anomaly and rainfall drivers, and <i>a</i>, <i>b</i> are fitted on held-out data (Platt scaling) so that forecasts of <i>p</i> verify about <i>p</i> of the time.</p></div>
            <div className="card p-6"><h3 className="font-bold">Cost-loss decision rule</h3>
              <Tex tex={String.raw`\text{issue alert if } p \;\ge\; p^{*} = \frac{C}{L}`} />
              <p className="mt-2 text-sm text-ink-soft"><i>C</i> is the cost of taking protective action and <i>L</i> the loss if a flood strikes unprepared. When the probability exceeds <i>C/L</i>, acting is worth it on average. The watch and warning thresholds shown on the map are set this way.</p></div>
            <div className="card p-6 lg:col-span-2"><h3 className="font-bold">Runoff anomaly percentile</h3>
              <Tex tex={String.raw`\pi_t \;=\; 100\cdot \widehat{F}_{s}\!\left(Q_t\right)`} />
              <p className="mt-2 text-sm text-ink-soft">The modelled flow <i>Q</i><sub>t</sub> is ranked within the empirical distribution of flows for the same sub-basin and season; &pi;<sub>t</sub> = 90 means flow higher than 90% of comparable days.</p></div>
          </div>
        </section>

        <section className="mt-16" aria-labelledby="modes">
          <p className="eyebrow">Model modes</p>
          <h2 id="modes" className="mt-1 text-2xl font-extrabold text-brand-dark">What the model mode means</h2>
          <p className="mt-2 max-w-2xl text-ink-soft">DHARA falls back gracefully when inputs are missing. The mode is always shown next to a forecast so officials know what it is based on.</p>
          <div className="mt-6 grid gap-5 md:grid-cols-3">
            {([['full', Layers, 'All stages run: LSTM, runoff percentile and calibrated head.'], ['rainfall_only', CloudRain, 'Hydrological state is missing, so a logistic model on rainfall features is used.'], ['rule', Check, 'Only basic rainfall is available, so a simple IMD rainfall-category rule gives a coarse level.']] as const).map(([k, I, d]) => (
              <div key={k} className="card p-6"><span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-tint text-brand"><I className="h-5 w-5" aria-hidden /></span>
                <h3 className="mt-3 text-lg font-bold">{MODE_INFO[k].label}</h3><code className="text-xs text-ink-mute">{k}</code><p className="mt-2 text-sm text-ink-soft">{d}</p><p className="mt-2 text-sm text-ink-soft">{MODE_INFO[k].text}</p>
                {k === 'rule' && <p className="mt-2 flex items-center gap-1 text-xs font-semibold text-accent-dark"><ArrowRight className="h-3.5 w-3.5" aria-hidden />Runoff percentile shows &ldquo;n/a (rule mode)&rdquo;.</p>}</div>))}
          </div>
        </section>
      </div>
    </>
  );
}
