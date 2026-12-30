import { ArrowRight, FileText, Loader2, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { DEPTH_LABELS, DEPTH_OPTIONS, REPORT_TYPE_LABELS, SOURCE_TYPE_LABELS, DATE_RANGE_LABELS } from '@/lib/constants';
import type { ResearchConfig } from '@/types';

interface BriefSummaryCardProps {
  config: ResearchConfig;
  loading: boolean;
  errorMessage?: string;
  onGenerate: () => void;
}

export function BriefSummaryCard({ config, loading, errorMessage, onGenerate }: BriefSummaryCardProps) {
  const depthMeta = DEPTH_OPTIONS.find((option) => option.value === config.depth) ?? DEPTH_OPTIONS[1];
  const estimatedSources = Math.min(config.maxSources, depthMeta.sources);
  const topic = config.topic.trim();
  const objectives = config.objectives.trim();

  const rows: { label: string; value: string }[] = [
    { label: 'Research depth', value: DEPTH_LABELS[config.depth] },
    { label: 'Report type', value: REPORT_TYPE_LABELS[config.reportType] },
    { label: 'Audience', value: config.targetAudience || 'Not set' },
    { label: 'Source limit', value: `Up to ${config.maxSources}` },
    {
      label: 'Source types',
      value: config.sourceTypes.length
        ? config.sourceTypes.map((type) => SOURCE_TYPE_LABELS[type]).join(', ')
        : 'None selected',
    },
    { label: 'Date range', value: DATE_RANGE_LABELS[config.dateRange] },
    { label: 'Languages', value: config.languages.length ? config.languages.join(', ') : 'None selected' },
  ];

  return (
    <aside className="surface-card sticky top-6 overflow-hidden">
      <div className="flex items-center justify-between border-b border-border bg-secondary/30 px-5 py-3.5">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
          <h2 className="text-[13px] font-semibold text-foreground">Research brief</h2>
        </div>
        <span className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-muted-foreground">Summary</span>
      </div>

      <div className="p-5">
        <p className="label-caps">Topic</p>
        <p className={topic ? 'mt-2 text-[14px] font-semibold leading-snug tracking-[-0.01em] text-foreground' : 'mt-2 text-[13.5px] italic leading-snug text-muted-foreground/75'}>
          {topic || 'Your research topic will appear here'}
        </p>

        <p className="label-caps mt-4">Objective</p>
        {objectives ? (
          <p className="mt-1.5 line-clamp-3 text-[12.5px] leading-relaxed text-muted-foreground">{objectives}</p>
        ) : (
          <p className="mt-1.5 text-[12.5px] italic leading-relaxed text-muted-foreground/75">
            Add an objective so the plan targets the right decision.
          </p>
        )}

        <div className="my-4 border-t border-border/80" />

        <dl className="space-y-2.5">
          {rows.map((row) => (
            <div key={row.label} className="flex items-start justify-between gap-4 text-[12.5px]">
              <dt className="shrink-0 text-muted-foreground">{row.label}</dt>
              <dd className="text-right font-medium leading-snug text-foreground">{row.value}</dd>
            </div>
          ))}
        </dl>

        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <div className="rounded-lg border border-border bg-secondary/30 px-3 py-2.5">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">Est. sources</p>
            <p className="mt-1 text-lg font-semibold leading-none tracking-[-0.02em] text-foreground tabular-nums">
              {estimatedSources}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-secondary/30 px-3 py-2.5">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">Est. plan time</p>
            <p className="mt-1 text-lg font-semibold leading-none tracking-[-0.02em] text-foreground tabular-nums">
              {depthMeta.duration}
            </p>
          </div>
        </div>

        {errorMessage && (
          <p className="mt-4 rounded-lg border border-destructive/20 bg-destructive/[0.05] px-3 py-2 text-[12px] font-medium text-destructive" role="alert">
            {errorMessage}
          </p>
        )}

        <Button size="lg" className="group mt-5 w-full" onClick={onGenerate} disabled={loading} aria-busy={loading}>
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Building your plan…
            </>
          ) : (
            <>
              <Sparkles className="h-4 w-4" />
              Generate Research Plan
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </>
          )}
        </Button>
        <p className="mt-3 text-center text-[11.5px] leading-relaxed text-muted-foreground">
          Next, you will review and edit the research questions. Nothing runs until you approve the plan.
        </p>
      </div>
    </aside>
  );
}
