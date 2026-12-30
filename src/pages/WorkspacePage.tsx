import { useCallback, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, ArrowRight, Clock3, Info, Loader2, RotateCcw, SearchX, Square } from 'lucide-react';
import { ActivityFeed } from '@/components/research/ActivityFeed';
import { InsightsPanel } from '@/components/research/InsightsPanel';
import { WorkflowStages } from '@/components/research/WorkflowStages';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { EmptyState } from '@/components/common/States';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import { useLiveResearch } from '@/hooks/useLiveResearch';
import { DEPTH_LABELS, REPORT_TYPE_LABELS } from '@/lib/constants';
import { cn, formatDuration } from '@/lib/utils';
import { USE_MOCKS } from '@/services/apiClient';
import type { LiveEventPayload, ProjectStatus, ResearchProject } from '@/types';

export default function WorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { getProject, isLoading } = useResearch();
  const project = getProject(id);

  if (!project && isLoading) {
    return (
      <div className="page-shell">
        <div className="flex items-center justify-center gap-2 py-24 text-[13px] text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading research workspace…
        </div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={SearchX}
          title="Research project not found"
          description="This project may not exist, or the link is incorrect. You can reopen any saved project from your research history."
          action={
            <Button onClick={() => navigate('/history')}>
              <ArrowLeft className="h-4 w-4" />
              Back to research history
            </Button>
          }
        />
      </div>
    );
  }

  return <LiveWorkspace key={project.id} project={project} />;
}

function LiveWorkspace({ project }: { project: ResearchProject }) {
  const navigate = useNavigate();
  const { updateProgress, completeResearch, cancelResearch, applyLiveEvent, refreshProject } = useResearch();
  const { toast } = useToast();
  const [cancelOpen, setCancelOpen] = useState(false);
  const notifiedRef = useRef<string | null>(null);

  const handleProgress = useCallback(
    (progress: number) => updateProgress(project.id, progress),
    [updateProgress, project.id],
  );

  const handleComplete = useCallback(() => {
    completeResearch(project.id);
    toast({
      title: 'Research complete',
      description: 'Findings, sources and insights are ready to review.',
      variant: 'success',
    });
  }, [completeResearch, project.id, toast]);

  const handleEvent = useCallback(
    (payload: LiveEventPayload) => {
      applyLiveEvent(project.id, payload);
      const ws = payload.workflowStatus;
      if (['awaiting_findings_approval', 'findings_approved', 'completed', 'failed', 'cancelled'].includes(ws)) {
        void refreshProject(project.id).catch(() => {
          // The streamed snapshot already carries enough state to keep the page usable.
        });
      }
      if (notifiedRef.current !== ws) {
        notifiedRef.current = ws;
        if (ws === 'awaiting_findings_approval') {
          toast({
            title: 'Findings ready for review',
            description: 'Open the research results to review and approve the findings before the report is written.',
            variant: 'success',
          });
        } else if (ws === 'completed') {
          toast({
            title: 'Research complete',
            description: 'Findings, sources and insights are ready to review.',
            variant: 'success',
          });
        } else if (ws === 'failed') {
          toast({
            title: 'Research failed',
            description: payload.error || 'The workflow stopped before completion. Check the activity log and try again.',
            variant: 'error',
          });
        }
      }
    },
    [applyLiveEvent, project.id, refreshProject, toast],
  );

  const live = useLiveResearch(
    project,
    USE_MOCKS ? { onProgress: handleProgress, onComplete: handleComplete } : { onEvent: handleEvent },
  );

  const isStopped = project.status === 'cancelled' || project.status === 'failed' || live.isStopped;
  const displayStatus: ProjectStatus = live.isComplete
    ? 'completed'
    : live.awaitingReview
      ? 'awaiting_review'
      : isStopped
        ? (live.workflowStatus as ProjectStatus) || project.status
        : project.status;
  const awaitingReview = Boolean(live.awaitingReview);
  const showResults =
    live.isComplete || project.status === 'completed' || project.status === 'awaiting_review' || Boolean(project.result);
  const stageNumber = Math.min(live.stageIndex + 1, live.stages.length);

  const subtitle = live.isComplete
    ? 'All eight stages are complete. Review your findings, key discoveries and source list.'
    : awaitingReview
      ? project.findingsApproved
        ? 'Your findings are approved. Open the research results to generate the final report.'
        : 'Research is complete and the findings are ready for your review. Approve them before the final report is written.'
      : isStopped
        ? 'This research was stopped before completion. Completed stages and partial activity are kept, but no report was generated.'
        : 'ResearchPilot is searching, evaluating and synthesizing sources. Follow each step in real time.';

  const handleCancel = async () => {
    try {
      await cancelResearch(project.id);
      toast({
        title: 'Research cancelled',
        description: 'The workflow has stopped. Partial activity is kept in your research history.',
        variant: 'info',
      });
    } catch (error) {
      toast({
        title: 'Could not cancel the research',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[320px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-5"
        >
          <Button variant="ghost" size="sm" className="-ml-2.5 mb-3 text-muted-foreground" onClick={() => navigate('/history')}>
            <ArrowLeft className="h-3.5 w-3.5" />
            Research history
          </Button>

          <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
            <div className="min-w-0 max-w-3xl">
              <div className="mb-2.5 flex flex-wrap items-center gap-2">
                <span className="label-caps text-primary">Live research workspace</span>
                <span className="text-border">/</span>
                <span className="text-[11.5px] text-muted-foreground">
                  {REPORT_TYPE_LABELS[project.config.reportType]} report · {DEPTH_LABELS[project.config.depth]}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[28px]">
                  {project.title}
                </h1>
                <StatusBadge status={displayStatus} />
              </div>
              <p className="mt-2 max-w-2xl text-[13.5px] leading-relaxed text-muted-foreground">{subtitle}</p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2">
              {showResults && (
                <Button className="group" onClick={() => navigate(`/research/${project.id}/results`)}>
                  {awaitingReview && !project.findingsApproved ? 'Review Findings' : 'View Research Results'}
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                </Button>
              )}
              {live.isRunning && !live.isComplete && !awaitingReview && (
                <Button variant="destructive-soft" onClick={() => setCancelOpen(true)}>
                  <Square className="h-3 w-3 fill-current" />
                  Cancel Research
                </Button>
              )}
              {isStopped && (
                <Button variant="outline" onClick={() => navigate('/research/new')}>
                  <RotateCcw className="h-4 w-4" />
                  Start new research
                </Button>
              )}
            </div>
          </div>

          <div className="mt-5 rounded-xl border border-border bg-card p-4 shadow-soft">
            <div className="mb-2 flex items-center justify-between gap-3">
              <p className="flex min-w-0 items-center gap-2 text-[12.5px] font-medium text-foreground">
                {live.isRunning && !awaitingReview && <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-primary" />}
                {live.isComplete ? (
                  <span>Research complete</span>
                ) : awaitingReview ? (
                  <span>{project.findingsApproved ? 'Findings approved — ready to generate report' : 'Awaiting review — findings ready'}</span>
                ) : isStopped ? (
                  <span>Research stopped</span>
                ) : (
                  <>
                    <span className="hidden shrink-0 sm:inline">Running stage {stageNumber} of {live.stages.length}:</span>
                    <span className="truncate">{live.currentStageTitle}</span>
                  </>
                )}
              </p>
              <span className="shrink-0 text-[12.5px] font-semibold tabular-nums text-foreground">{Math.round(live.progress)}%</span>
            </div>
            <Progress
              value={live.progress}
              className="h-2"
              indicatorClassName={cn(
                live.isComplete
                  ? 'bg-success'
                  : isStopped
                    ? 'bg-muted-foreground'
                    : awaitingReview
                      ? 'bg-warning'
                      : 'bg-primary',
              )}
              aria-label="Overall research progress"
            />
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11.5px] text-muted-foreground">
              <span>
                {live.sourcesDiscovered} sources discovered · {live.questionsCompleted} of {live.questionsTotal} questions answered
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock3 className="h-3.5 w-3.5" strokeWidth={1.8} />
                Elapsed <span className="font-medium tabular-nums text-foreground/80">{formatDuration(live.elapsedSeconds)}</span>
              </span>
            </div>
          </div>
        </motion.header>

        <div className="grid items-start gap-4 lg:grid-cols-2 xl:grid-cols-[282px_minmax(0,1fr)_292px]">
          <div className="order-2 min-w-0 lg:order-1">
            <WorkflowStages
              stages={live.stages}
              stageProgress={live.stageProgress}
              completedStages={live.completedStages}
              isComplete={live.isComplete}
              isStopped={isStopped}
            />
          </div>

          <div className="order-3 min-w-0 lg:order-2">
            <ActivityFeed
              activities={live.activities}
              isRunning={live.isRunning && !awaitingReview}
              isComplete={live.isComplete}
              isStopped={isStopped}
              awaitingReview={awaitingReview}
              currentStageTitle={live.currentStageTitle}
            />
          </div>

          <div className="order-1 min-w-0 lg:order-3 lg:col-span-2 xl:sticky xl:top-6 xl:col-span-1">
            <InsightsPanel
              sourcesDiscovered={live.sourcesDiscovered}
              sourcesAccepted={live.sourcesAccepted}
              questionsCompleted={live.questionsCompleted}
              questionsTotal={live.questionsTotal}
              evidenceCollected={live.evidenceCollected}
              currentStageTitle={live.currentStageTitle}
              stageNumber={stageNumber}
              totalStages={live.stages.length}
              progress={live.progress}
              elapsedSeconds={live.elapsedSeconds}
              isComplete={live.isComplete}
              isRunning={live.isRunning && !awaitingReview}
              isStopped={isStopped}
              awaitingReview={awaitingReview}
            />
          </div>
        </div>

        {live.isRunning && !awaitingReview && (
          <p className="mt-4 flex items-center justify-center gap-1.5 text-center text-[11.5px] leading-relaxed text-muted-foreground">
            <Info className="h-3.5 w-3.5 shrink-0" />
            {USE_MOCKS
              ? 'You can leave this page and come back. This demo keeps the simulation running while the tab stays open.'
              : 'Research continues on the backend. You can leave this page and progress is restored when you return.'}
          </p>
        )}
      </div>

      <ConfirmDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title="Cancel this research?"
        description="ResearchPilot will stop searching and analyzing sources. Completed stages and partial activity are kept, but no report will be generated."
        confirmLabel="Cancel research"
        cancelLabel="Keep researching"
        destructive
        onConfirm={() => {
          void handleCancel();
        }}
      />
    </div>
  );
}
