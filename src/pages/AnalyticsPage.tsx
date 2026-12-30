import { useCallback, useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { Clock4, FileText, Globe2, Timer, TrendingDown, TrendingUp } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import {
  CategoryDonutCard,
  CompletionTimeCard,
  ReportsBarCard,
  ResearchActivityCard,
  SourcesAreaCard,
} from '@/components/analytics/Charts';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import {
  ANALYTICS_ACTIVITY,
  ANALYTICS_CATEGORIES,
  ANALYTICS_COMPLETION,
  ANALYTICS_SOURCES,
  ANALYTICS_SUMMARY,
  type AnalyticsData,
} from '@/data/analytics';
import { cn, formatNumber } from '@/lib/utils';
import { Loader2 } from 'lucide-react';
import { researchService } from '@/services/researchService';
import { USE_MOCKS } from '@/services/apiClient';
import { ErrorState } from '@/components/common/States';

type Timeframe = '12m' | '6m';

interface KpiItem {
  label: string;
  value: string;
  change: string;
  detail: string;
  icon: LucideIcon;
  iconClass: string;
  direction: 'up' | 'down';
}

export default function AnalyticsPage() {
  const [timeframe, setTimeframe] = useState<Timeframe>('12m');
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(!USE_MOCKS);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    if (USE_MOCKS) return;
    setLoading(true);
    setError(null);
    try {
      setAnalytics(await researchService.getAnalytics());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load analytics from the backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const activitySource = USE_MOCKS ? ANALYTICS_ACTIVITY : (analytics?.activity ?? []);
  const sourcesSource = USE_MOCKS ? ANALYTICS_SOURCES : (analytics?.sources ?? []);
  const categorySource = USE_MOCKS ? ANALYTICS_CATEGORIES : (analytics?.categories ?? []);
  const completionSource = USE_MOCKS ? ANALYTICS_COMPLETION : (analytics?.completion ?? []);
  const summary = USE_MOCKS
    ? {
        averageMinutes: ANALYTICS_SUMMARY.averageMinutes,
        averageChange: ANALYTICS_SUMMARY.averageChange,
        reportsThisMonth: ANALYTICS_SUMMARY.reportsThisMonth,
        reportsChange: ANALYTICS_SUMMARY.reportsChange,
        sourcesThisMonth: ANALYTICS_SUMMARY.sourcesThisMonth,
        sourcesChange: ANALYTICS_SUMMARY.sourcesChange,
        hoursSaved: ANALYTICS_SUMMARY.hoursSaved,
        hoursSavedChange: ANALYTICS_SUMMARY.hoursSavedChange,
      }
    : (analytics?.summary ?? {
        averageMinutes: 0,
        averageChange: 0,
        reportsThisMonth: 0,
        reportsChange: 0,
        sourcesThisMonth: 0,
        sourcesChange: 0,
        hoursSaved: 0,
        hoursSavedChange: 0,
      });

  const activityData = useMemo(
    () => (timeframe === '12m' ? activitySource : activitySource.slice(-6)),
    [timeframe, activitySource],
  );
  const sourcesData = useMemo(
    () => (timeframe === '12m' ? sourcesSource : sourcesSource.slice(-6)),
    [timeframe, sourcesSource],
  );
  const scopeLabel = timeframe === '12m' ? 'Last 12 months' : 'Last 6 months';

  const averageChangeLabel =
    summary.averageChange === 0
      ? 'No prior baseline'
      : `${Math.abs(summary.averageChange)}% ${summary.averageChange < 0 ? 'faster' : 'slower'}`;
  const reportsChangeLabel = `${summary.reportsChange >= 0 ? '+' : ''}${summary.reportsChange}%`;
  const sourcesChangeLabel = `${summary.sourcesChange >= 0 ? '+' : ''}${summary.sourcesChange}%`;
  const hoursChangeLabel = `${summary.hoursSavedChange >= 0 ? '+' : ''}${summary.hoursSavedChange}%`;

  const kpis: KpiItem[] = [
    {
      label: 'Average completion time',
      value: `${summary.averageMinutes} min`,
      change: averageChangeLabel,
      detail: 'than the previous quarter',
      icon: Timer,
      iconClass: 'bg-accent text-accent-foreground',
      direction: summary.averageChange <= 0 ? 'down' : 'up',
    },
    {
      label: 'Reports generated this month',
      value: String(summary.reportsThisMonth),
      change: reportsChangeLabel,
      detail: 'compared with last month',
      icon: FileText,
      iconClass: 'bg-[hsl(262_70%_96%)] text-[hsl(262_60%_50%)] dark:bg-[hsl(262_35%_19%)] dark:text-[hsl(262_80%_78%)]',
      direction: 'up',
    },
    {
      label: 'Sources collected this month',
      value: formatNumber(summary.sourcesThisMonth),
      change: sourcesChangeLabel,
      detail: 'compared with last month',
      icon: Globe2,
      iconClass: 'bg-info-soft text-info',
      direction: 'up',
    },
    {
      label: 'Research hours saved',
      value: `${summary.hoursSaved}h`,
      change: hoursChangeLabel,
      detail: 'compared with last quarter',
      icon: Clock4,
      iconClass: 'bg-success-soft text-success',
      direction: 'up',
    },
  ];

  if (!USE_MOCKS && loading) {
    return (
      <div className="page-shell">
        <div className="flex items-center justify-center gap-2 py-24 text-[13px] text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading analytics…
        </div>
      </div>
    );
  }

  if (!USE_MOCKS && error) {
    return (
      <div className="page-shell">
        <ErrorState
          title="Could not load analytics"
          description={error}
          onRetry={() => {
            void loadAnalytics();
          }}
        />
      </div>
    );
  }

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[280px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
        >
          <div className="max-w-2xl">
            <p className="label-caps mb-2.5 text-primary">Insights</p>
            <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
              Analytics
            </h1>
            <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
              See how your research activity, source volume and report output are trending.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="text-[12px] text-muted-foreground">Time range</span>
            <Select value={timeframe} onValueChange={(value) => setTimeframe(value as Timeframe)}>
              <SelectTrigger aria-label="Analytics time range" className="h-9 w-[152px] text-[12.5px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="12m">Last 12 months</SelectItem>
                <SelectItem value="6m">Last 6 months</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </motion.header>

        <motion.section
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.05 }}
          aria-label="Key analytics"
          className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4"
        >
          {kpis.map((kpi) => (
            <div key={kpi.label} className="surface-card p-5 transition-shadow duration-200 hover:shadow-lift">
              <div className="flex items-start justify-between gap-3">
                <p className="text-[12.5px] font-medium leading-snug text-muted-foreground">{kpi.label}</p>
                <span className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-lg', kpi.iconClass)}>
                  <kpi.icon className="h-4 w-4" strokeWidth={1.9} />
                </span>
              </div>
              <p className="mt-2.5 text-[28px] font-semibold leading-none tracking-[-0.035em] text-foreground tabular-nums">
                {kpi.value}
              </p>
              <p className="mt-3 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11.5px] text-muted-foreground">
                <span className="inline-flex items-center gap-1 font-semibold text-success">
                  {kpi.direction === 'up' ? <TrendingUp className="h-3.5 w-3.5" /> : <TrendingDown className="h-3.5 w-3.5" />}
                  {kpi.change}
                </span>
                {kpi.detail}
              </p>
            </div>
          ))}
        </motion.section>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.12 }}
          className="mt-5 grid gap-4 lg:grid-cols-2 xl:grid-cols-3"
        >
          <ResearchActivityCard data={activityData} className="lg:col-span-2" />
          <CategoryDonutCard data={categorySource} />
          <ReportsBarCard data={activityData} scopeLabel={scopeLabel} change={summary.reportsChange} />
          <SourcesAreaCard data={sourcesData} monthTotal={summary.sourcesThisMonth} />
          <CompletionTimeCard
            data={completionSource}
            averageMinutes={summary.averageMinutes}
            change={summary.averageChange}
          />
        </motion.div>

        <p className="mt-6 text-center text-[11.5px] leading-relaxed text-muted-foreground">
          {USE_MOCKS
            ? 'Analytics are based on the sample workspace data for this demo. Completed projects and generated reports feed these charts.'
            : 'Analytics are computed from your saved research, reports and accepted sources. Empty series mean no data has been recorded yet.'}
        </p>
      </div>
    </div>
  );
}
