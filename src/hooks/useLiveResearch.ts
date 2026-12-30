import { useEffect, useMemo, useRef, useState } from 'react';
import { WORKFLOW_STAGES } from '@/lib/constants';
import { clamp } from '@/lib/utils';
import { API_BASE_URL, USE_MOCKS } from '@/services/apiClient';
import { buildLiveEvents, getTargetSourceCount } from '@/services/mockEngine';
import type {
  ActivityItem,
  LiveEventPayload,
  ProjectStatus,
  ResearchProject,
  StageStatus,
  WorkflowStage,
} from '@/types';

export interface LiveStage extends WorkflowStage {
  status: StageStatus;
}

export interface LiveResearchState {
  progress: number;
  stages: LiveStage[];
  stageIndex: number;
  currentStageTitle: string;
  stageProgress: number;
  activities: ActivityItem[];
  sourcesDiscovered: number;
  sourcesAccepted: number;
  questionsCompleted: number;
  questionsTotal: number;
  evidenceCollected: number;
  elapsedSeconds: number;
  isComplete: boolean;
  isRunning: boolean;
  isStopped: boolean;
  completedStages: number;
  /** True while findings are waiting for (or just received) human approval. */
  awaitingReview?: boolean;
  workflowStatus?: string;
  error?: string | null;
}

export interface LiveResearchHandlers {
  onProgress?: (progress: number) => void;
  onComplete?: () => void;
  /** API mode: called for every snapshot/progress payload from the backend stream. */
  onEvent?: (payload: LiveEventPayload) => void;
}

const TICK_MS = 450;
const INCREMENT_BY_DEPTH = { quick: 2.1, standard: 1.65, comprehensive: 1.3 } as const;
const BASE_DURATION = { quick: 312, standard: 667, comprehensive: 1124 } as const;
const STAGE_SPAN = 100 / WORKFLOW_STAGES.length;
const CLOSING_WORKFLOW_STATUSES = new Set([
  'awaiting_plan_approval',
  'awaiting_findings_approval',
  'findings_approved',
  'completed',
  'cancelled',
  'failed',
]);

function initialActivities(events: ReturnType<typeof buildLiveEvents>, progress: number, msPerPoint: number): ActivityItem[] {
  const now = Date.now();
  return events
    .filter((event) => event.at <= progress)
    .map((event) => ({
      ...event.item,
      timestamp: new Date(now - (progress - event.at) * msPerPoint).toISOString(),
    }))
    .reverse();
}

/**
 * Drives the mocked live research simulation. Swap this hook for a websocket or
 * polling subscription when the FastAPI backend is connected.
 */
function useMockLiveResearch(project: ResearchProject, handlers: LiveResearchHandlers): LiveResearchState {
  const increment = INCREMENT_BY_DEPTH[project.config.depth];
  const msPerPoint = TICK_MS / increment;
  const msPerPointRef = useRef(msPerPoint);
  msPerPointRef.current = msPerPoint;

  const onProgressRef = useRef(handlers.onProgress);
  const onCompleteRef = useRef(handlers.onComplete);
  onProgressRef.current = handlers.onProgress;
  onCompleteRef.current = handlers.onComplete;

  // Events only depend on the project identity; live project updates must not rebuild them.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const events = useMemo(() => buildLiveEvents(project), [project.id]);

  const initialProgress = project.status === 'completed' ? 100 : clamp(project.progress, 0, 100);
  const [progress, setProgress] = useState(initialProgress);
  const [activities, setActivities] = useState<ActivityItem[]>(() => initialActivities(events, initialProgress, msPerPoint));
  const addedUpToRef = useRef(initialProgress);
  const completionSentRef = useRef(false);

  useEffect(() => {
    if (project.status !== 'in_progress' || progress >= 100) return;
    const timer = window.setInterval(() => {
      setProgress((current) => Math.min(100, Number((current + increment).toFixed(3))));
    }, TICK_MS);
    return () => window.clearInterval(timer);
  }, [project.id, project.status, increment, progress >= 100]);

  useEffect(() => {
    if (!events.length || progress <= addedUpToRef.current) return;
    const fresh = events.filter((event) => event.at > addedUpToRef.current && event.at <= progress);
    addedUpToRef.current = progress;
    if (!fresh.length) return;
    const now = Date.now();
    const mapped: ActivityItem[] = fresh.map((event) => ({
      ...event.item,
      timestamp: new Date(now - (progress - event.at) * msPerPointRef.current).toISOString(),
    }));
    setActivities((current) => [...mapped.reverse(), ...current].slice(0, 48));
  }, [progress, events]);

  useEffect(() => {
    if (project.status === 'in_progress') {
      onProgressRef.current?.(progress);
    }
  }, [progress, project.id, project.status]);

  useEffect(() => {
    if (progress >= 100 && project.status === 'in_progress' && !completionSentRef.current) {
      completionSentRef.current = true;
      onCompleteRef.current?.();
    }
  }, [progress, project.id, project.status]);

  const isComplete = progress >= 100;
  const isRunning = project.status === 'in_progress' && !isComplete;
  const isStopped = project.status === 'cancelled' || project.status === 'failed';
  const stageIndex = isComplete ? WORKFLOW_STAGES.length : Math.min(WORKFLOW_STAGES.length - 1, Math.floor(progress / (100 / WORKFLOW_STAGES.length)));

  const stages: LiveStage[] = WORKFLOW_STAGES.map((stage, index) => {
    let status: StageStatus = 'pending';
    if (isComplete || index < stageIndex) status = 'completed';
    else if (index === stageIndex) status = isRunning ? 'in_progress' : 'failed';
    return { ...stage, status };
  });

  const completedStages = stages.filter((stage) => stage.status === 'completed').length;
  const stageProgress = stageIndex < WORKFLOW_STAGES.length ? ((progress % (100 / WORKFLOW_STAGES.length)) / (100 / WORKFLOW_STAGES.length)) * 100 : 100;

  const completedProject = project.status === 'completed';
  const targetSources = getTargetSourceCount(project.config);
  const sourcesDiscovered = completedProject
    ? project.metrics.sourcesDiscovered
    : Math.floor(targetSources * clamp((progress - 8) / 54, 0, 1));
  const sourcesAccepted = completedProject ? project.metrics.sourcesAccepted : Math.floor(sourcesDiscovered * 0.72);
  const questionsTotal = project.questions.length;
  const questionsCompleted = completedProject
    ? project.metrics.questionsAnswered
    : Math.round(questionsTotal * clamp((progress - 16) / 72, 0, 1));
  const evidenceCollected = completedProject
    ? project.metrics.evidenceCollected
    : Math.floor(sourcesDiscovered * 1.8);
  const elapsedSeconds = completedProject
    ? project.metrics.durationSeconds || project.durationSeconds || 0
    : Math.round((progress / 100) * BASE_DURATION[project.config.depth]);

  const currentStageTitle = isComplete
    ? 'Research complete — ready for review'
    : isStopped
      ? 'Research stopped before completion'
      : WORKFLOW_STAGES[stageIndex]?.title ?? '';

  return {
    progress,
    stages,
    stageIndex,
    currentStageTitle,
    stageProgress,
    activities,
    sourcesDiscovered,
    sourcesAccepted,
    questionsCompleted: Math.min(questionsTotal, questionsCompleted),
    questionsTotal,
    evidenceCollected,
    elapsedSeconds,
    isComplete,
    isRunning,
    isStopped,
    completedStages,
  };
}

interface StageSnapshot {
  id: string;
  status: StageStatus;
}

function stagesFromWorkflow(workflowStatus: string, progress: number): { stages: LiveStage[]; stageIndex: number } {
  if (workflowStatus === 'completed') {
    return {
      stages: WORKFLOW_STAGES.map((stage) => ({ ...stage, status: 'completed' as StageStatus })),
      stageIndex: WORKFLOW_STAGES.length,
    };
  }

  if (workflowStatus === 'awaiting_findings_approval' || workflowStatus === 'findings_approved') {
    return {
      stages: WORKFLOW_STAGES.map((stage, index) => ({
        ...stage,
        status: index < WORKFLOW_STAGES.length - 1 ? ('completed' as StageStatus) : ('pending' as StageStatus),
      })),
      stageIndex: WORKFLOW_STAGES.length - 1,
    };
  }

  if (workflowStatus === 'generating_report') {
    return {
      stages: WORKFLOW_STAGES.map((stage, index) => ({
        ...stage,
        status:
          index < WORKFLOW_STAGES.length - 1
            ? ('completed' as StageStatus)
            : ('in_progress' as StageStatus),
      })),
      stageIndex: WORKFLOW_STAGES.length - 1,
    };
  }

  if (workflowStatus === 'failed' || workflowStatus === 'cancelled') {
    const index = Math.min(
      WORKFLOW_STAGES.length - 1,
      Math.max(0, Math.floor(clamp(progress, 0, 100) / STAGE_SPAN) - (progress > 0 && progress % STAGE_SPAN === 0 ? 1 : 0)),
    );
    return {
      stages: WORKFLOW_STAGES.map((stage, position) => ({
        ...stage,
        status:
          position < index
            ? ('completed' as StageStatus)
            : position === index
              ? ('failed' as StageStatus)
              : ('pending' as StageStatus),
      })),
      stageIndex: index,
    };
  }

  const index = Math.min(WORKFLOW_STAGES.length - 1, Math.floor(clamp(progress, 0, 100) / STAGE_SPAN));
  return {
    stages: WORKFLOW_STAGES.map((stage, position) => ({
      ...stage,
      status:
        position < index
          ? ('completed' as StageStatus)
          : position === index
            ? ('in_progress' as StageStatus)
            : ('pending' as StageStatus),
    })),
    stageIndex: index,
  };
}

function mergeStages(stageStates: StageSnapshot[] | undefined): LiveStage[] | null {
  if (!stageStates?.length) return null;
  const byId = new Map(stageStates.map((state) => [state.id, state.status]));
  return WORKFLOW_STAGES.map((stage) => ({
    ...stage,
    status: byId.get(stage.id) ?? 'pending',
  }));
}

function stageIndexFromStages(stages: LiveStage[]): number {
  const active = stages.findIndex((stage) => stage.status === 'in_progress');
  if (active >= 0) return active;
  const failed = stages.findIndex((stage) => stage.status === 'failed');
  if (failed >= 0) return failed;
  const pending = stages.findIndex((stage) => stage.status === 'pending');
  if (pending >= 0) return pending;
  return stages.length;
}

function currentStageTitleFor(payload: LiveEventPayload | null, workflowStatus: string, project: ResearchProject): string {
  if (payload?.currentStageTitle) return payload.currentStageTitle;
  switch (workflowStatus) {
    case 'completed':
      return 'Research complete — ready for review';
    case 'awaiting_findings_approval':
      return 'Findings ready for your review';
    case 'findings_approved':
      return 'Findings approved — ready to generate report';
    case 'generating_report':
      return 'Generating final report';
    case 'cancelled':
    case 'failed':
      return 'Research stopped before completion';
    default:
      return project.currentStage ?? 'Preparing research';
  }
}

/**
 * API mode: subscribes to the backend SSE stream (`GET /research/{id}/events`).
 * The first `snapshot` restores persisted state; later `progress` events arrive live.
 */
function useApiLiveResearch(project: ResearchProject, handlers: LiveResearchHandlers): LiveResearchState {
  const [payload, setPayload] = useState<LiveEventPayload | null>(null);
  const [activities, setActivities] = useState<ActivityItem[]>(() => project.activities ?? []);
  const onEventRef = useRef(handlers.onEvent);
  onEventRef.current = handlers.onEvent;

  const shouldStream =
    project.workflowStatus === 'researching' ||
    (!project.workflowStatus && project.status === 'in_progress');

  useEffect(() => {
    if (!shouldStream) return;
    if (typeof EventSource === 'undefined') return;

    let closed = false;
    const source = new EventSource(`${API_BASE_URL}/research/${project.id}/events`);

    const handlePayload = (raw: string) => {
      if (closed) return;
      let parsed: LiveEventPayload;
      try {
        parsed = JSON.parse(raw) as LiveEventPayload;
      } catch {
        return;
      }
      setPayload(parsed);
      if (Array.isArray(parsed.activities)) {
        // Snapshot activities are oldest-first; the feed shows newest first.
        setActivities([...parsed.activities].reverse());
      } else if (parsed.activity) {
        const nextActivity = parsed.activity;
        setActivities((current) => {
          if (current.some((item) => item.id === nextActivity.id)) return current;
          return [nextActivity, ...current].slice(0, 80);
        });
      }
      onEventRef.current?.(parsed);
      if (CLOSING_WORKFLOW_STATUSES.has(parsed.workflowStatus)) {
        source.close();
      }
    };

    const handleSnapshot = (event: Event) => handlePayload((event as MessageEvent<string>).data);
    const handleProgress = (event: Event) => handlePayload((event as MessageEvent<string>).data);
    source.addEventListener('snapshot', handleSnapshot);
    source.addEventListener('progress', handleProgress);
    source.onerror = () => {
      // EventSource reconnects automatically. A normal stream close after a terminal
      // event is handled by closing above, so no noisy error state is needed here.
    };

    return () => {
      closed = true;
      source.removeEventListener('snapshot', handleSnapshot);
      source.removeEventListener('progress', handleProgress);
      source.close();
    };
  }, [project.id, shouldStream]);

  const status: ProjectStatus = payload?.status ?? project.status;
  const workflowStatus = payload?.workflowStatus ?? project.workflowStatus ?? '';
  const progress = clamp(
    payload?.progress ?? (status === 'completed' ? 100 : project.progress),
    0,
    100,
  );

  const mergedStages = mergeStages(payload?.stageStates);
  const derivedStages = mergedStages ?? stagesFromWorkflow(workflowStatus, progress).stages;
  const stages = derivedStages;
  const stageIndex = mergedStages ? stageIndexFromStages(mergedStages) : stagesFromWorkflow(workflowStatus, progress).stageIndex;
  const completedStages = stages.filter((stage) => stage.status === 'completed').length;
  const stageProgress =
    stageIndex >= stages.length
      ? 100
      : clamp(((progress - stageIndex * STAGE_SPAN) / STAGE_SPAN) * 100, 0, 100);

  const isComplete = status === 'completed' || workflowStatus === 'completed';
  const isRunning = workflowStatus === 'researching' || status === 'in_progress';
  const isStopped = status === 'cancelled' || status === 'failed';
  const awaitingReview = workflowStatus === 'awaiting_findings_approval' || workflowStatus === 'findings_approved';

  const questionsTotal = payload?.questionsTotal ?? project.metrics.questionsTotal ?? project.questions.length;
  const questionsCompleted = Math.min(
    questionsTotal,
    payload?.questionsCompleted ?? project.metrics.questionsAnswered ?? 0,
  );

  return {
    progress,
    stages,
    stageIndex,
    currentStageTitle: currentStageTitleFor(payload, workflowStatus, project),
    stageProgress,
    activities,
    sourcesDiscovered: payload?.sourcesDiscovered ?? project.metrics.sourcesDiscovered ?? 0,
    sourcesAccepted: payload?.sourcesAccepted ?? project.metrics.sourcesAccepted ?? 0,
    questionsCompleted,
    questionsTotal,
    evidenceCollected: payload?.evidenceCollected ?? project.metrics.evidenceCollected ?? 0,
    elapsedSeconds:
      payload?.elapsedSeconds ?? project.metrics.durationSeconds ?? project.durationSeconds ?? 0,
    isComplete,
    isRunning,
    isStopped,
    completedStages,
    awaitingReview,
    workflowStatus,
    error: payload?.error ?? project.error ?? null,
  };
}

export const useLiveResearch: (project: ResearchProject, handlers: LiveResearchHandlers) => LiveResearchState =
  USE_MOCKS ? useMockLiveResearch : useApiLiveResearch;
