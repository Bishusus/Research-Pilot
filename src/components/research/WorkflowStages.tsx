import { Check, Loader2, Workflow, X } from 'lucide-react';
import { Progress } from '@/components/ui/progress';
import { cn } from '@/lib/utils';
import type { LiveStage } from '@/hooks/useLiveResearch';

interface WorkflowStagesProps {
  stages: LiveStage[];
  stageProgress: number;
  completedStages: number;
  isComplete: boolean;
  isStopped: boolean;
}

export function WorkflowStages({ stages, stageProgress, completedStages, isComplete, isStopped }: WorkflowStagesProps) {
  return (
    <section className="surface-card flex flex-col overflow-hidden" aria-labelledby="workflow-heading">
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-border px-4 py-3.5">
        <div className="flex items-center gap-2">
          <Workflow className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
          <h2 id="workflow-heading" className="text-[13px] font-semibold text-foreground">
            Research progress
          </h2>
        </div>
        <span className="rounded-full border border-border bg-secondary/50 px-2 py-0.5 text-[10.5px] font-medium tabular-nums text-muted-foreground">
          {completedStages}/{stages.length} stages
        </span>
      </div>

      <ol className="scrollbar-thin flex-1 space-y-0.5 overflow-y-auto p-3.5 sm:p-4">
        {stages.map((stage, index) => {
          const active = stage.status === 'in_progress';
          const completed = stage.status === 'completed';
          const failed = stage.status === 'failed';
          const isLast = index === stages.length - 1;

          return (
            <li
              key={stage.id}
              className={cn(
                'relative flex gap-3 rounded-xl transition-colors duration-200',
                active && '-mx-1.5 border border-primary/20 bg-accent/45 px-2.5 py-2.5 shadow-[0_1px_2px_rgba(24,24,27,0.03)]',
                failed && '-mx-1.5 border border-destructive/20 bg-destructive/[0.04] px-2.5 py-2.5',
              )}
              aria-current={active ? 'step' : undefined}
            >
              <div className="flex w-6 shrink-0 flex-col items-center">
                <span
                  className={cn(
                    'relative z-10 flex h-6 w-6 items-center justify-center rounded-full border text-[10.5px] font-semibold tabular-nums transition-all duration-300',
                    completed && 'border-success/25 bg-success-soft text-success',
                    active && 'border-primary bg-primary text-primary-foreground shadow-[0_0_0_4px_hsl(var(--primary)/0.13)]',
                    failed && 'border-destructive/25 bg-destructive/10 text-destructive',
                    stage.status === 'pending' && 'border-border bg-card text-muted-foreground/75',
                  )}
                >
                  {completed ? (
                    <Check className="h-3 w-3" strokeWidth={2.8} />
                  ) : active ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : failed ? (
                    <X className="h-3 w-3" strokeWidth={2.6} />
                  ) : (
                    index + 1
                  )}
                  {active && <span className="absolute inset-0 -z-10 animate-pulse-ring rounded-full bg-primary/25" />}
                </span>
                {!isLast && (
                  <span
                    className={cn(
                      'mt-1 w-px flex-1 transition-colors duration-500',
                      completed ? 'bg-success/30' : 'bg-border',
                    )}
                    aria-hidden="true"
                  />
                )}
              </div>

              <div className={cn('min-w-0 flex-1', isLast ? 'pb-0.5' : 'pb-4')}>
                <div className="flex items-start justify-between gap-2">
                  <p
                    className={cn(
                      'text-[12.5px] font-medium leading-[1.45] tracking-[-0.005em]',
                      active || failed ? 'text-foreground' : completed ? 'text-foreground/80' : 'text-muted-foreground',
                    )}
                  >
                    {stage.title}
                  </p>
                  {active && (
                    <span className="mt-0.5 inline-flex shrink-0 items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-primary">
                      <span className="relative flex h-1.5 w-1.5">
                        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-70" />
                        <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-primary" />
                      </span>
                      Now
                    </span>
                  )}
                  {failed && (
                    <span className="mt-0.5 shrink-0 text-[10px] font-semibold uppercase tracking-[0.08em] text-destructive">
                      Stopped
                    </span>
                  )}
                </div>
                <p className={cn('mt-0.5 text-[11.5px] leading-relaxed', active ? 'text-foreground/65' : 'text-muted-foreground/85')}>
                  {stage.description}
                </p>
                {active && (
                  <Progress value={stageProgress} className="mt-2 h-1" aria-label={`${stage.title} progress`} />
                )}
              </div>
            </li>
          );
        })}
      </ol>

      {(isComplete || isStopped) && (
        <div
          className={cn(
            'shrink-0 border-t px-4 py-2.5 text-[11.5px] font-medium',
            isComplete
              ? 'border-success/15 bg-success-soft/60 text-success'
              : 'border-destructive/15 bg-destructive/[0.04] text-destructive',
          )}
        >
          {isComplete ? 'All workflow stages completed successfully.' : 'Workflow halted. Completed stages were saved.'}
        </div>
      )}
    </section>
  );
}
