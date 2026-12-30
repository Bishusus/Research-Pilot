import { ArrowLeft, ArrowRight, CheckCircle2, Loader2, Play, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface PlanDecisionCardProps {
  questionsCount: number;
  estimatedSources: number;
  estimatedDuration: string;
  reportTypeLabel: string;
  audience: string;
  editing: boolean;
  approving?: boolean;
  onApprove: () => void;
  onBack: () => void;
}

export function PlanDecisionCard({
  questionsCount,
  estimatedSources,
  estimatedDuration,
  reportTypeLabel,
  audience,
  editing,
  approving = false,
  onApprove,
  onBack,
}: PlanDecisionCardProps) {
  const canStart = questionsCount > 0 && !editing && !approving;

  return (
    <aside className="surface-card sticky top-6 overflow-hidden">
      <div className="flex items-center justify-between border-b border-border bg-secondary/30 px-5 py-3.5">
        <div className="flex items-center gap-2">
          <Play className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
          <h2 className="text-[13px] font-semibold text-foreground">Plan summary</h2>
        </div>
        <span className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-muted-foreground">Step 2 of 3</span>
      </div>

      <div className="p-5">
        <p className="text-[14px] font-semibold tracking-[-0.01em] text-foreground">Ready to begin?</p>
        <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">
          ResearchPilot will use this approved plan to guide searching, evidence collection and analysis.
        </p>

        <dl className="mt-4 space-y-2.5 text-[12.5px]">
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted-foreground">Research questions</dt>
            <dd className="font-semibold tabular-nums text-foreground">{questionsCount}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted-foreground">Estimated sources</dt>
            <dd className="font-semibold tabular-nums text-foreground">Up to {estimatedSources}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted-foreground">Estimated duration</dt>
            <dd className="font-semibold tabular-nums text-foreground">{estimatedDuration}</dd>
          </div>
          <div className="flex items-start justify-between gap-3">
            <dt className="text-muted-foreground">Report type</dt>
            <dd className="text-right font-semibold text-foreground">{reportTypeLabel}</dd>
          </div>
          <div className="flex items-start justify-between gap-3">
            <dt className="text-muted-foreground">Audience</dt>
            <dd className="text-right font-semibold text-foreground">{audience}</dd>
          </div>
        </dl>

        <div className="my-4 border-t border-border/80" />

        <ul className="space-y-2">
          <li className="flex items-start gap-2 text-[12px] leading-snug text-muted-foreground">
            <CheckCircle2 className="mt-px h-3.5 w-3.5 shrink-0 text-success" />
            Your edits define the scope of every search.
          </li>
          <li className="flex items-start gap-2 text-[12px] leading-snug text-muted-foreground">
            <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-muted-foreground/70" />
            You can cancel research at any time from the workspace.
          </li>
        </ul>

        {editing && (
          <p className="mt-4 rounded-lg border border-warning/20 bg-warning-soft px-3 py-2 text-[12px] font-medium leading-snug text-warning">
            Save or cancel your question edit before starting research.
          </p>
        )}
        {questionsCount === 0 && !editing && (
          <p className="mt-4 rounded-lg border border-destructive/20 bg-destructive/[0.05] px-3 py-2 text-[12px] font-medium leading-snug text-destructive">
            Add at least one research question to start.
          </p>
        )}

        <Button size="lg" className="group mt-5 w-full" onClick={onApprove} disabled={!canStart} aria-busy={approving}>
          {approving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {approving ? 'Starting research…' : 'Approve & Start Research'}
          {!approving && <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />}
        </Button>
        <Button variant="outline" className="mt-2.5 w-full" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" />
          Back to Configuration
        </Button>
      </div>
    </aside>
  );
}
