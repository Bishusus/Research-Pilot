import { sleep } from '@/lib/utils';
import {
  ANALYTICS_ACTIVITY,
  ANALYTICS_CATEGORIES,
  ANALYTICS_COMPLETION,
  ANALYTICS_SOURCES,
  ANALYTICS_SUMMARY,
  type AnalyticsData,
} from '@/data/analytics';
import type {
  EvidenceItem,
  Report,
  ReportEvaluation,
  ResearchClaim,
  ResearchConfig,
  ResearchCoverage,
  ResearchFinding,
  ResearchPlan,
  ResearchProject,
  ResearchQuestion,
} from '@/types';
import { API_BASE_URL, apiRequest, USE_MOCKS } from '@/services/apiClient';
import { buildReportFromProject, buildResearchPlan, regenerateSectionContent } from '@/services/mockEngine';

export type ReportExportFormat = 'pdf' | 'docx';

export interface FindingsResponse {
  researchId: string;
  status: string;
  workflowStatus: string;
  findingsApproved: boolean;
  result?: ResearchProject['result'];
  questions: {
    id: string;
    text: string;
    status: string;
    findings?: string | null;
    sourceIds: string[];
    confidence?: string | null;
  }[];
  sources: ResearchProject['sources'];
  evidence?: EvidenceItem[];
  coverage?: ResearchCoverage[];
  findings?: ResearchFinding[];
  claims?: ResearchClaim[];
}

export interface EvidenceResponse {
  researchId: string;
  evidence: EvidenceItem[];
  coverage: ResearchCoverage[];
  findings: ResearchFinding[];
  claims: ResearchClaim[];
}

async function downloadReportExport(reportId: string, format: ReportExportFormat): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/reports/${reportId}/export/${format}`);
  if (!response.ok) {
    let detail = `Export failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === 'string') detail = payload.detail;
    } catch {
      // Keep the status-based message when the body is not JSON.
    }
    throw new Error(detail);
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename = match?.[1] || `research-report.${format}`;
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1500);
}

/**
 * Research API surface. Each method uses the mock engine when VITE_USE_MOCKS
 * is not "false", and calls the matching FastAPI endpoint otherwise.
 */
export const researchService = {
  async generateResearchPlan(config: ResearchConfig): Promise<ResearchPlan> {
    if (!USE_MOCKS) {
      throw new Error('Use createResearch() in API mode.');
    }
    await sleep(1300);
    return buildResearchPlan(config);
  },

  // ------------------------------------------------------------------
  // API mode: research projects
  // ------------------------------------------------------------------
  async createResearch(config: ResearchConfig): Promise<ResearchProject> {
    return apiRequest<ResearchProject>('/research', { method: 'POST', body: config });
  },

  async listResearch(): Promise<ResearchProject[]> {
    return apiRequest<ResearchProject[]>('/research');
  },

  async getResearch(projectId: string): Promise<ResearchProject> {
    return apiRequest<ResearchProject>(`/research/${projectId}`);
  },

  async getPlan(projectId: string): Promise<ResearchPlan> {
    return apiRequest<ResearchPlan>(`/research/${projectId}/plan`);
  },

  async approvePlan(projectId: string, questions: ResearchQuestion[]): Promise<ResearchProject> {
    return apiRequest<ResearchProject>(`/research/${projectId}/approve-plan`, {
      method: 'POST',
      body: {
        questions: questions.map((question) => ({
          id: question.id,
          text: question.text,
          rationale: question.rationale,
        })),
      },
    });
  },

  async getFindings(projectId: string): Promise<FindingsResponse> {
    return apiRequest<FindingsResponse>(`/research/${projectId}/findings`);
  },

  async getEvidence(projectId: string): Promise<EvidenceResponse> {
    return apiRequest<EvidenceResponse>(`/research/${projectId}/evidence`);
  },

  async approveFindings(projectId: string): Promise<ResearchProject> {
    return apiRequest<ResearchProject>(`/research/${projectId}/approve-findings`, {
      method: 'POST',
      body: { approved: true },
    });
  },

  async cancelResearch(projectId: string): Promise<ResearchProject> {
    const response = await apiRequest<{ cancelled: boolean; research: ResearchProject }>(
      `/research/${projectId}/cancel`,
      { method: 'POST' },
    );
    return response.research;
  },

  async deleteResearch(projectId: string): Promise<void> {
    return apiRequest<void>(`/research/${projectId}`, { method: 'DELETE' });
  },

  async generateReport(project: ResearchProject): Promise<Report> {
    if (!USE_MOCKS) {
      return apiRequest<Report>(`/research/${project.id}/generate-report`, { method: 'POST' });
    }
    await sleep(1700);
    return buildReportFromProject(project, {
      id: `report-${project.id}`,
      createdAt: new Date().toISOString(),
      saved: false,
    });
  },

  // ------------------------------------------------------------------
  // API mode: reports
  // ------------------------------------------------------------------
  async listReports(params?: { saved?: boolean; projectId?: string }): Promise<Report[]> {
    const query = new URLSearchParams();
    if (params?.saved !== undefined) query.set('saved', String(params.saved));
    if (params?.projectId) query.set('projectId', params.projectId);
    const suffix = query.toString() ? `?${query.toString()}` : '';
    return apiRequest<Report[]>(`/reports${suffix}`);
  },

  async getReport(reportId: string): Promise<Report> {
    return apiRequest<Report>(`/reports/${reportId}`);
  },

  async getReportEvaluations(reportId: string): Promise<ReportEvaluation[]> {
    return apiRequest<ReportEvaluation[]>(`/reports/${reportId}/evaluations`);
  },

  async updateReport(reportId: string, payload: { saved?: boolean; title?: string }): Promise<Report> {
    return apiRequest<Report>(`/reports/${reportId}`, { method: 'PATCH', body: payload });
  },

  async updateReportSection(
    reportId: string,
    sectionId: string,
    payload: { content: string[]; bullets?: string[] },
  ): Promise<Report> {
    return apiRequest<Report>(`/reports/${reportId}/sections/${sectionId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  async regenerateReportSection(reportId: string, sectionId: string): Promise<Report> {
    return apiRequest<Report>(`/reports/${reportId}/sections/${sectionId}/regenerate`, { method: 'POST' });
  },

  async regenerateSection(report: Report, sectionId: string, project?: ResearchProject): Promise<string[]> {
    if (!USE_MOCKS) {
      throw new Error('Use regenerateReportSection() in API mode.');
    }
    await sleep(1200);
    return regenerateSectionContent(report, sectionId, project);
  },

  async downloadReportExport(reportId: string, format: ReportExportFormat): Promise<void> {
    if (USE_MOCKS) {
      throw new Error('Backend export downloads are available when VITE_USE_MOCKS=false.');
    }
    await downloadReportExport(reportId, format);
  },

  // ------------------------------------------------------------------
  // Shared
  // ------------------------------------------------------------------
  async getAnalytics(): Promise<AnalyticsData> {
    if (!USE_MOCKS) {
      return apiRequest<AnalyticsData>('/analytics');
    }
    return {
      activity: ANALYTICS_ACTIVITY,
      sources: ANALYTICS_SOURCES,
      categories: ANALYTICS_CATEGORIES,
      completion: ANALYTICS_COMPLETION,
      summary: {
        averageMinutes: ANALYTICS_SUMMARY.averageMinutes,
        averageChange: -18,
        reportsThisMonth: ANALYTICS_SUMMARY.reportsThisMonth,
        reportsChange: 20,
        sourcesThisMonth: ANALYTICS_SUMMARY.sourcesThisMonth,
        sourcesChange: 23,
        hoursSaved: ANALYTICS_SUMMARY.hoursSaved,
        hoursSavedChange: 14,
      },
    };
  },

  async requestFurtherResearch(projectId: string, note: string): Promise<{ queued: boolean; note: string }> {
    if (!USE_MOCKS) {
      return apiRequest<{ queued: boolean; note: string }>(`/research/${projectId}/follow-up`, {
        method: 'POST',
        body: { note },
      });
    }
    await sleep(900);
    return { queued: true, note };
  },
};
