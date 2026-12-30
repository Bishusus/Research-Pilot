import { CheckCircle2, ChevronRight, Clock3, Globe2, Lightbulb, ShieldCheck, XCircle } from 'lucide-react';
import { Progress } from '@/components/ui/progress';
import { cn, formatDuration } from '@/lib/utils';

interface InsightsPanelProps {
  sourcesDiscovered: number;
  sourcesAccepted: number;
  questionsCompleted: number;
  questionsTotal: number;
  evidenceCollected: number;
  currentStageTitle: string;
  stageNumber: number;
  totalStages: number;
  progress: number;
  elapsedSeconds: number;
  isComplete: boolean;
  isRunning: boolean;
  isStopped: boolean;
  awaitingReview?: boolean;
}

export function InsightsPanel({
  sourcesDiscovered,
  sourcesAccepted,
  questionsCompleted,
  questionsTotal,
  evidenceCollected,
  currentStageTitle,
  stageNumber,
  totalStages,
  progress,
  elapsedSeconds,
  isComplete,
  isRunning,
  isStopped,
  awaitingReview = false,
}: InsightsPanelProps) {
  const acceptanceRate = sourcesDiscovered > 0 ? Math.round((sourcesAccepted / sourcesDiscovered) * 100) : 0;
  const questionProgress = questionsTotal > 0 ? (questionsCompleted / questionsTotal) * 100 : 0;

  return (
    <section className="surface-card overflow-hidden" aria-labelledby="insights-heading">
      <div className="flex items-center justify-between border-b border-border px-4 py-3.5">
        <div className="flex items-center gap-2">
          <Lightbulb className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
          <h2 id="insights-heading" className="text-[13px] font-semibold text-foreground">
            Research insights
          </h2>
        </div>
        <span className="inline-flex items-center gap-1.5 text-[10.5px] font-medium uppercase tracking-[0.1em] text-muted-foreground">
          <span
            className={cn(
              'h-1.5 w-1.5 rounded-full',
              isComplete
                ? 'bg-success'
                : isStopped
                  ? 'bg-muted-foreground'
                  : awaitingReview
                    ? 'bg-warning'
                    : 'bg-primary',
              isRunning && !awaitingReview && 'animate-pulse',
            )}
          />
          {isComplete ? 'Complete' : isStopped ? 'Stopped' : awaitingReview ? 'Review' : 'Live'}
        </span>
      </div>

      <div className="p-4">
        <div className="grid grid-cols-2 gap-2.5">
          <div className="rounded-xl border border-border bg-background/45 p-3.5">
            <p className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
              <Globe2 className="h-3.5 w-3.5" strokeWidth={1.8} />
              Sources discovered
            </p>
            <p className="mt-2 text-[26px] font-semibold leading-none tracking-[-0.035em] text-foreground tabular-nums">
              {sourcesDiscovered}
            </p>
            <p className="mt-1.5 text-[10.5px] leading-snug text-muted-foreground">unique web sources</p>
          </div>
          <div className="rounded-xl border border-border bg-background/45 p-3.5">
            <p className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.8} />
              Sources accepted
            </p>
            <p className="mt-2 text-[26px] font-semibold leading-none tracking-[-0.035em] text-primary tabular-nums">
              {sourcesAccepted}
            </p>
            <p className="mt-1.5 text-[10.5px] leading-snug text-muted-foreground">{acceptanceRate}% of discovered</p>
          </div>
        </div>

        <div className="mt-2.5">
          <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
            <div
              className="h-full rounded-full bg-primary transition-[width] duration-500 ease-out"
              style={{ width: `${acceptanceRate}%` }}
            />
          </div>
          <div className="mt-1.5 flex items-center justify-between text-[10.5px] tabular-nums text-muted-foreground">
            <span>{sourcesAccepted} accepted for evidence</span>
            <span>{Math.max(0, sourcesDiscovered - sourcesAccepted)} filtered out</span>
          </div>
        </div>

        <div className="mt-3 rounded-xl border border-border bg-background/45 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11px] font-medium text-muted-foreground">Questions completed</p>
            <p className="text-[13px] font-semibold tabular-nums text-foreground">
              {questionsCompleted}
              <span className="font-normal text-muted-foreground"> / {questionsTotal}</span>
            </p>
          </div>
          <Progress value={questionProgress} className="mt-2.5 h-1.5" aria-label="Questions completed" />
          <div className="mt-3 flex items-center justify-between gap-2 border-t border-border/70 pt-2.5">
            <p className="text-[11px] font-medium text-muted-foreground">Evidence collected</p>
            <p className="text-[13px] font-semibold tabular-nums text-foreground">
              {evidenceCollected}
              <span className="ml-1 text-[10.5px] font-normal text-muted-foreground">points</span>
            </p>
          </div>
        </div>

        <div
          className={cn(
            'mt-3 rounded-xl border p-3.5 transition-colors',
            isComplete
              ? 'border-success/25 bg-success-soft/70'
              : isStopped
                ? 'border-destructive/20 bg-destructive/[0.04]'
                : awaitingReview
                  ? 'border-warning/25 bg-warning-soft/70'
                  : 'border-primary/20 bg-accent/50',
          )}
        >
          <div className="flex items-center justify-between gap-2">
            <p
              className={cn(
                'text-[10.5px] font-semibold uppercase tracking-[0.1em]',
                isComplete
                  ? 'text-success'
                  : isStopped
                    ? 'text-destructive'
                    : awaitingReview
                      ? 'text-warning'
                      : 'text-accent-foreground',
              )}
            >
              Current processing stage
            </p>
            {isComplete ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-success" />
            ) : isStopped ? (
              <XCircle className="h-3.5 w-3.5 text-destructive" />
            ) : awaitingReview ? (
              <Clock3 className="h-3.5 w-3.5 text-warning" />
            ) : (
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-70" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-primary" />
              </span>
            )}
          </div>
          <p className="mt-2 flex items-start gap-1.5 text-[13px] font-semibold leading-snug tracking-[-0.005em] text-foreground">
            <ChevronRight className="mt-0.5 hidden h-3.5 w-3.5 shrink-0 text-primary xl:block" />
            <span>{currentStageTitle}</span>
          </p>
          <p className="mt-1 text-[11px] text-muted-foreground">
            {isComplete
              ? `All ${totalStages} stages completed`
              : isStopped
                ? `Stopped at stage ${stageNumber} of ${totalStages}`
                : awaitingReview
                  ? 'Awaiting human review before the report is generated'
                  : `Stage ${stageNumber} of ${totalStages}`}
          </p>
        </div>

        <div className="mt-3.5 flex items-center justify-between gap-2 border-t border-border/70 pt-3 text-[11.5px]">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <Clock3 className="h-3.5 w-3.5" strokeWidth={1.8} />
            Elapsed
            <span className="font-medium tabular-nums text-foreground">{formatDuration(elapsedSeconds)}</span>
          </span>
          <span className="font-semibold tabular-nums text-foreground">{Math.round(progress)}%</span>
        </div>
      </div>
    </section>
  );
}
