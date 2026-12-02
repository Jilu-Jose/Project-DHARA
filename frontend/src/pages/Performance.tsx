import { type ReactNode } from 'react';
import { Info } from 'lucide-react';
import { useMetrics } from '../api/hooks';
import type { MetricsAvailable } from '../api/types';
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, Stat } from '../components/ui';
import { AblationChart, BiasCard, CdfChart, EventTable, GroupTable, PRChart, ReliabilityChart, StopRuleCard, SubsetTable } from '../components/charts/MetricsCharts';
import { formatFixed, formatIST } from '../lib/format';

function Section({ title, sub, children }: { title: string; sub?: string; children: ReactNode }) {
  return (
    <Card as="section" className="p-5 sm:p-6">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div><h2 className="text-xl font-bold text-ink">{title}</h2>{sub && <p className="mt-0.5 text-sm text-ink-soft">{sub}</p>}</div>
      </div>
      {children}
    </Card>
  );
}

export default function Performance() {
  const q = useMetrics();
  const m: MetricsAvailable | null = q.data && q.data.available ? q.data : null;

  return (
    <>
      <PageHeader eyebrow="Verification" title="Model performance">
        How well DHARA predicts flash floods on held-out years, compared with simple baselines. Skill, calibration and ablations are all reported here.
      </PageHeader>
      <div className="container-x space-y-6 py-8">
        {q.isLoading ? <Skeleton className="h-64" /> : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (
          <>
            {!m && (
              <EmptyState title="Evaluation results are not available yet" icon={<Info className="h-5 w-5" />}>
                The research pipeline has not exported <code>metrics.json</code>. Each section below will fill in automatically when it does.
              </EmptyState>)}
            <div className="grid gap-3 sm:grid-cols-4">
              <Stat label="Model version" value={m?.model_version ?? 'n/a'} />
              <Stat label="Test period" value={m?.test_period ?? 'n/a'} />
              <Stat label="Median NSE" value={formatFixed(m?.stage1?.median_nse)} />
              <Stat label="Median KGE" value={formatFixed(m?.stage1?.median_kge)} />
            </div>
            {m && m.generated_at && <p className="text-xs text-ink-mute">Metrics generated {formatIST(m.generated_at)}.</p>}

            <Section title="Stage 1: streamflow skill" sub="Hindcast-forecast LSTM, Nash-Sutcliffe (NSE) and Kling-Gupta (KGE) efficiency across basins.">
              <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]"><CdfChart nse={m?.stage1?.nse_cdf} kge={m?.stage1?.kge_cdf} /><GroupTable groups={m?.stage1?.groups} /></div>
            </Section>
            <Section title="Event skill vs baselines" sub="Probability of detection, false alarm ratio, critical success index and Brier skill score. B0-B3 are baselines."><EventTable models={m?.events?.models} /></Section>
            <div className="grid gap-6 lg:grid-cols-2">
              <Section title="Reliability diagram" sub="Points on the dashed line mean forecast probabilities match observed frequencies."><ReliabilityChart data={m?.events?.reliability} /></Section>
              <Section title="Precision-recall" sub="Trade-off between catching events and avoiding false alarms."><PRChart data={m?.events?.pr} /></Section>
            </div>
            <Section title="Ablation study" sub="Effect of removing one component at a time (A0 is the full model)."><AblationChart rows={m?.ablation} /></Section>
            <Section title="Subset analysis" sub="Skill on all test years, without 2023, on July 2023 alone, and by elevation band."><SubsetTable rows={m?.subsets} /></Section>
            <div className="grid gap-6 lg:grid-cols-2">
              <Section title="Bias correction" sub="Relative bias of rainfall before and after correction."><BiasCard data={m?.bias_correction} /></Section>
              <Section title="Stop rule" sub="Pre-registered check that the full model adds value over the baselines."><StopRuleCard data={m?.stop_rule} /></Section>
            </div>
          </>)}
      </div>
    </>
  );
}
