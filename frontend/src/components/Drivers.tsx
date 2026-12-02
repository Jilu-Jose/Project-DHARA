import type { Drivers } from '../api/types';
import { formatNum } from '../lib/format';

export function DriverGrid({ drivers, mode }: { drivers: Drivers; mode: string }) {
  const rows: [string, string][] = [
    ['Rain, last 24 h', formatNum(drivers.rain_24h_mm, 1, 'mm')],
    ['Rain, last 72 h', formatNum(drivers.rain_72h_mm, 1, 'mm')],
    ['Forecast rain', formatNum(drivers.forecast_rain_mm, 1, 'mm')],
    ['Soil moisture', drivers.soil_moisture_pct == null ? 'n/a' : `${formatNum(drivers.soil_moisture_pct, 0)}%`],
    ['Antecedent precip. index', formatNum(drivers.api_mm, 0, 'mm')],
    ['Runoff percentile', drivers.runoff_percentile == null ? (mode === 'full' ? 'n/a' : 'n/a (rule mode)') : `${formatNum(drivers.runoff_percentile, 0)}th`],
  ];
  return (
    <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
      {rows.map(([k, v]) => (
        <div key={k} className="rounded-lg bg-brand-soft px-3 py-2.5">
          <dt className="text-[11px] font-semibold uppercase tracking-wider text-ink-soft">{k}</dt>
          <dd className="mt-0.5 text-base font-bold text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
