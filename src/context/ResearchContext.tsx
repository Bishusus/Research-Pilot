import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { APP_STORAGE_KEYS, DEFAULT_CONFIG, EMPTY_METRICS } from '@/lib/constants';
import { clamp, countWords, readingTimeFromWords, uid } from '@/lib/utils';
import { DEFAULT_PREFERENCES, MOCK_PROFILE } from '@/data/profile';
import { MOCK_PROJECTS, MOCK_REPORTS } from '@/data/mockData';
import { buildResearchOutcome, titleFromTopic } from '@/services/mockEngine';
import { researchService } from '@/services/researchService';
import { USE_MOCKS } from '@/services/apiClient';
import type {
  DraftResearch,
  LiveEventPayload,
  Report,
  ResearchConfig,
  ResearchPlan,
  ResearchProject,
  ResearchQuestion,
  UserPreferences,
  UserProfile,
} from '@/types';

interface PersistedWorkspace {
  projects: ResearchProject[];
  reports: Report[];
  draft: DraftResearch | null;
  profile: UserProfile;
  preferences: UserPreferences;
}

interface ResearchContextValue {
  projects: ResearchProject[];
  reports: Report[];
  draft: DraftResearch | null;
  profile: UserProfile;
  preferences: UserPreferences;
  isLoading: boolean;
  error: string | null;
  getProject: (id: string | undefined) => ResearchProject | undefined;
  getReport: (id: string | undefined) => Report | undefined;
  getProjectForReport: (report: Report | undefined) => ResearchProject | undefined;
  refreshAll: () => Promise<void>;
  refreshProject: (projectId: string) => Promise<ResearchProject>;
  beginDraft: (partial?: Partial<ResearchConfig>) => void;
  setDraft: (draft: DraftResearch | null) => void;
  clearDraft: () => void;
  startPlanDraft: (project: ResearchProject) => void;
  approvePlan: (projectId: string, questions: ResearchQuestion[]) => Promise<ResearchProject>;
  approveFindings: (projectId: string) => Promise<ResearchProject>;
  applyLiveEvent: (projectId: string, payload: LiveEventPayload) => void;
  // Mock workflow controls (used only when VITE_USE_MOCKS is not "false").
  startResearch: (plan: ResearchPlan, config: ResearchConfig) => ResearchProject;
  updateProgress: (projectId: string, progress: number) => void;
  completeResearch: (projectId: string) => void;
  cancelResearch: (projectId: string) => Promise<void>;
  generateReport: (projectId: string) => Promise<Report>;
  toggleReportSaved: (reportId: string) => Promise<void>;
  updateReportSection: (reportId: string, sectionId: string, content: string[], bullets?: string[]) => Promise<Report>;
  regenerateReportSection: (reportId: string, sectionId: string) => Promise<Report>;
  updateReportTitle: (reportId: string, title: string) => Promise<void>;
  updateProfile: (partial: Partial<UserProfile>) => void;
  updatePreferences: (partial: Partial<UserPreferences>) => void;
  resetDemoData: () => void;
}

const ResearchContext = createContext<ResearchContextValue | undefined>(undefined);

function loadWorkspace(): PersistedWorkspace {
  const fallback: PersistedWorkspace = {
    projects: USE_MOCKS ? MOCK_PROJECTS : [],
    reports: USE_MOCKS ? MOCK_REPORTS : [],
    draft: null,
    profile: MOCK_PROFILE,
    preferences: DEFAULT_PREFERENCES,
  };
  try {
    const raw = localStorage.getItem(APP_STORAGE_KEYS.workspace);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<PersistedWorkspace>;
    if (!Array.isArray(parsed.projects) || !Array.isArray(parsed.reports)) return fallback;
    return {
      // In API mode, projects and reports always come from the backend, never from stale cache or mocks.
      projects: USE_MOCKS ? parsed.projects : [],
      reports: USE_MOCKS ? parsed.reports : [],
      draft: parsed.draft ?? null,
      profile: { ...MOCK_PROFILE, ...(parsed.profile ?? {}) },
      preferences: { ...DEFAULT_PREFERENCES, ...(parsed.preferences ?? {}) },
    };
  } catch {
    return fallback;
  }
}

function recalcReport(sections: Report['sections']): Pick<Report, 'wordCount' | 'readingTimeMinutes'> {
  const words = sections.reduce((total, section) => {
    const contentWords = section.content.reduce(
      (sum, paragraph) => sum + countWords(paragraph.replace(/\[\[\d+\]\]/g, '')),
      0,
    );
    const bulletWords = (section.bullets ?? []).reduce((sum, bullet) => sum + countWords(bullet), 0);
    return total + contentWords + bulletWords;
  }, 0);
  return { wordCount: words, readingTimeMinutes: readingTimeFromWords(words) };
}

function applySectionEdit(
  report: Report,
  sectionId: string,
  content: string[],
  bullets?: string[],
): Report {
  const sections = report.sections.map((section) =>
    section.id === sectionId
      ? {
          ...section,
          content,
          bullets: bullets === undefined ? section.bullets : bullets.length > 0 ? bullets : undefined,
        }
      : section,
  );
  return {
    ...report,
    sections,
    ...recalcReport(sections),
    updatedAt: new Date().toISOString(),
    version: report.version + 1,
  };
}

export function ResearchProvider({ children }: { children: ReactNode }) {
  const initial = useMemo(loadWorkspace, []);
  const [projects, setProjects] = useState<ResearchProject[]>(initial.projects);
  const [reports, setReports] = useState<Report[]>(initial.reports);
  const [draft, setDraft] = useState<DraftResearch | null>(initial.draft);
  const [profile, setProfile] = useState<UserProfile>(initial.profile);
  const [preferences, setPreferences] = useState<UserPreferences>(initial.preferences);
  const [isLoading, setIsLoading] = useState(!USE_MOCKS);
  const [error, setError] = useState<string | null>(null);

  const upsertProject = useCallback((project: ResearchProject) => {
    setProjects((current) => {
      const exists = current.some((item) => item.id === project.id);
      if (exists) return current.map((item) => (item.id === project.id ? project : item));
      return [project, ...current];
    });
  }, []);

  const upsertReport = useCallback((report: Report) => {
    setReports((current) => {
      const exists = current.some((item) => item.id === report.id);
      if (exists) return current.map((item) => (item.id === report.id ? report : item));
      return [report, ...current];
    });
  }, []);

  const refreshAll = useCallback(async () => {
    if (USE_MOCKS) return;
    setIsLoading(true);
    try {
      const [nextProjects, nextReports] = await Promise.all([
        researchService.listResearch(),
        researchService.listReports(),
      ]);
      setProjects(nextProjects);
      setReports(nextReports);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load data from the backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!USE_MOCKS) {
      void refreshAll();
    }
  }, [refreshAll]);

  useEffect(() => {
    try {
      if (USE_MOCKS) {
        const workspace: PersistedWorkspace = { projects, reports, draft, profile, preferences };
        localStorage.setItem(APP_STORAGE_KEYS.workspace, JSON.stringify(workspace));
      } else {
        // Only local workspace settings are cached in API mode; projects and reports are server-owned.
        localStorage.setItem(
          APP_STORAGE_KEYS.workspace,
          JSON.stringify({ draft, profile, preferences }),
        );
      }
    } catch {
      // The app still works in-memory if storage is full or unavailable.
    }
  }, [projects, reports, draft, profile, preferences]);

  const getProject = useCallback((id: string | undefined) => projects.find((project) => project.id === id), [projects]);
  const getReport = useCallback((id: string | undefined) => reports.find((report) => report.id === id), [reports]);
  const getProjectForReport = useCallback(
    (report: Report | undefined) => (report ? projects.find((project) => project.id === report.projectId) : undefined),
    [projects],
  );

  const beginDraft = useCallback((partial?: Partial<ResearchConfig>) => {
    setDraft({
      config: { ...DEFAULT_CONFIG, ...(partial ?? {}) },
      plan: null,
    });
  }, []);

  const clearDraft = useCallback(() => setDraft(null), []);

  const startPlanDraft = useCallback((project: ResearchProject) => {
    upsertProject(project);
    setDraft({ config: project.config, plan: project.plan, projectId: project.id });
  }, [upsertProject]);

  const approvePlan = useCallback(async (projectId: string, questions: ResearchQuestion[]) => {
    const updated = await researchService.approvePlan(projectId, questions);
    upsertProject(updated);
    setDraft(null);
    return updated;
  }, [upsertProject]);

  const approveFindings = useCallback(async (projectId: string) => {
    const updated = await researchService.approveFindings(projectId);
    upsertProject(updated);
    return updated;
  }, [upsertProject]);

  const refreshProject = useCallback(async (projectId: string) => {
    const updated = await researchService.getResearch(projectId);
    upsertProject(updated);
    return updated;
  }, [upsertProject]);

  const applyLiveEvent = useCallback((projectId: string, payload: LiveEventPayload) => {
    setProjects((current) =>
      current.map((project) => {
        if (project.id !== projectId) return project;
        return {
          ...project,
          status: payload.status,
          workflowStatus: payload.workflowStatus,
          currentStage: payload.stage,
          progress: clamp(payload.progress, 0, 100),
          findingsApproved: payload.findingsApproved,
          error: payload.error ?? project.error ?? null,
          updatedAt: new Date().toISOString(),
          metrics: {
            ...project.metrics,
            questionsTotal: payload.questionsTotal || project.metrics.questionsTotal,
            questionsAnswered: payload.questionsCompleted,
            sourcesDiscovered: payload.sourcesDiscovered,
            sourcesAccepted: payload.sourcesAccepted,
            evidenceCollected: payload.evidenceCollected,
            durationSeconds: payload.elapsedSeconds,
          },
        };
      }),
    );
  }, []);

  // ------------------------------------------------------------------
  // Mock simulation controls
  // ------------------------------------------------------------------
  const startResearch = useCallback((plan: ResearchPlan, config: ResearchConfig): ResearchProject => {
    const now = new Date().toISOString();
    const id = uid('proj');
    const project: ResearchProject = {
      id,
      title: titleFromTopic(config.topic),
      config,
      plan,
      status: 'in_progress',
      progress: 0,
      createdAt: now,
      updatedAt: now,
      questions: plan.questions,
      sources: [],
      metrics: { ...EMPTY_METRICS, questionsTotal: plan.questions.length },
    };
    setProjects((current) => [project, ...current]);
    setDraft(null);
    return project;
  }, []);

  const updateProgress = useCallback((projectId: string, progress: number) => {
    setProjects((current) =>
      current.map((project) =>
        project.id === projectId && project.status === 'in_progress'
          ? { ...project, progress: clamp(progress, 0, 100), updatedAt: new Date().toISOString() }
          : project,
      ),
    );
  }, []);

  const completeResearch = useCallback((projectId: string) => {
    setProjects((current) =>
      current.map((project) => {
        if (project.id !== projectId || project.status !== 'in_progress') return project;
        return buildResearchOutcome(project);
      }),
    );
  }, []);

  const cancelResearch = useCallback(async (projectId: string) => {
    if (!USE_MOCKS) {
      const updated = await researchService.cancelResearch(projectId);
      upsertProject(updated);
      return;
    }
    setProjects((current) =>
      current.map((project) =>
        project.id === projectId
          ? { ...project, status: 'cancelled', updatedAt: new Date().toISOString() }
          : project,
      ),
    );
  }, [upsertProject]);

  const generateReport = useCallback(
    async (projectId: string): Promise<Report> => {
      const project = projects.find((item) => item.id === projectId);
      if (!project) throw new Error('Research project not found.');
      if (project.reportId) {
        const existing = reports.find((item) => item.id === project.reportId);
        if (existing) return existing;
      }
      const report = await researchService.generateReport(project);
      upsertReport(report);
      setProjects((current) =>
        current.map((item) =>
          item.id === projectId
            ? {
                ...item,
                reportId: report.id,
                status: 'completed',
                workflowStatus: 'completed',
                progress: 100,
                findingsApproved: true,
                error: null,
                updatedAt: new Date().toISOString(),
              }
            : item,
        ),
      );
      return report;
    },
    [projects, reports, upsertReport],
  );

  const toggleReportSaved = useCallback(async (reportId: string) => {
    const existing = reports.find((report) => report.id === reportId);
    if (!existing) throw new Error('Report not found.');
    if (!USE_MOCKS) {
      const updated = await researchService.updateReport(reportId, { saved: !existing.saved });
      upsertReport(updated);
      return;
    }
    setReports((current) =>
      current.map((report) => (report.id === reportId ? { ...report, saved: !report.saved } : report)),
    );
  }, [reports, upsertReport]);

  const updateReportSection = useCallback(
    async (reportId: string, sectionId: string, content: string[], bullets?: string[]): Promise<Report> => {
      if (!USE_MOCKS) {
        const payload: { content: string[]; bullets?: string[] } = { content };
        if (bullets !== undefined) payload.bullets = bullets;
        const updated = await researchService.updateReportSection(reportId, sectionId, payload);
        upsertReport(updated);
        return updated;
      }
      const existing = reports.find((report) => report.id === reportId);
      if (!existing) throw new Error('Report not found.');
      const updatedReport = applySectionEdit(existing, sectionId, content, bullets);
      setReports((current) => current.map((report) => (report.id === reportId ? updatedReport : report)));
      return updatedReport;
    },
    [reports, upsertReport],
  );

  const regenerateReportSection = useCallback(
    async (reportId: string, sectionId: string): Promise<Report> => {
      if (!USE_MOCKS) {
        const updated = await researchService.regenerateReportSection(reportId, sectionId);
        upsertReport(updated);
        return updated;
      }
      const report = reports.find((item) => item.id === reportId);
      if (!report) throw new Error('Report not found.');
      const project = projects.find((item) => item.id === report.projectId);
      const regenerated = await researchService.regenerateSection(report, sectionId, project);
      const currentSection = report.sections.find((section) => section.id === sectionId);
      const next = applySectionEdit(report, sectionId, regenerated, currentSection?.bullets);
      setReports((current) => current.map((item) => (item.id === reportId ? next : item)));
      return next;
    },
    [projects, reports, upsertReport],
  );

  const updateReportTitle = useCallback(
    async (reportId: string, title: string) => {
      const existing = reports.find((report) => report.id === reportId);
      const nextTitle = title.trim() || existing?.title || 'Untitled report';
      if (!USE_MOCKS) {
        const updated = await researchService.updateReport(reportId, { title: nextTitle });
        upsertReport(updated);
        return;
      }
      setReports((current) =>
        current.map((report) =>
          report.id === reportId ? { ...report, title: nextTitle, updatedAt: new Date().toISOString() } : report,
        ),
      );
    },
    [reports, upsertReport],
  );

  const updateProfile = useCallback((partial: Partial<UserProfile>) => {
    setProfile((current) => ({ ...current, ...partial }));
  }, []);

  const updatePreferences = useCallback((partial: Partial<UserPreferences>) => {
    setPreferences((current) => ({ ...current, ...partial }));
  }, []);

  const resetDemoData = useCallback(() => {
    setDraft(null);
    if (USE_MOCKS) {
      setProjects(MOCK_PROJECTS);
      setReports(MOCK_REPORTS);
      setProfile(MOCK_PROFILE);
      setPreferences(DEFAULT_PREFERENCES);
      return;
    }
    // API mode: never inject demo projects; reload server data and clear the local draft.
    setError(null);
    void refreshAll();
  }, [refreshAll]);

  const value = useMemo<ResearchContextValue>(
    () => ({
      projects,
      reports,
      draft,
      profile,
      preferences,
      isLoading,
      error,
      getProject,
      getReport,
      getProjectForReport,
      refreshAll,
      refreshProject,
      beginDraft,
      setDraft,
      clearDraft,
      startPlanDraft,
      approvePlan,
      approveFindings,
      applyLiveEvent,
      startResearch,
      updateProgress,
      completeResearch,
      cancelResearch,
      generateReport,
      toggleReportSaved,
      updateReportSection,
      regenerateReportSection,
      updateReportTitle,
      updateProfile,
      updatePreferences,
      resetDemoData,
    }),
    [
      projects,
      reports,
      draft,
      profile,
      preferences,
      isLoading,
      error,
      getProject,
      getReport,
      getProjectForReport,
      refreshAll,
      refreshProject,
      beginDraft,
      clearDraft,
      startPlanDraft,
      approvePlan,
      approveFindings,
      applyLiveEvent,
      startResearch,
      updateProgress,
      completeResearch,
      cancelResearch,
      generateReport,
      toggleReportSaved,
      updateReportSection,
      regenerateReportSection,
      updateReportTitle,
      updateProfile,
      updatePreferences,
      resetDemoData,
    ],
  );

  return <ResearchContext.Provider value={value}>{children}</ResearchContext.Provider>;
}

export function useResearch() {
  const context = useContext(ResearchContext);
  if (!context) throw new Error('useResearch must be used inside ResearchProvider');
  return context;
}
