import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  FileQuestion,
  FileText,
  FileX2,
  Loader2,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { SourceDialog } from '@/components/common/SourceDialog';
import { EmptyState } from '@/components/common/States';
import { EvidencePanel } from '@/components/results/EvidencePanel';
import { ResultsInsights } from '@/components/results/ResultsInsights';
import { ResultsSummaryCards } from '@/components/results/SummaryCards';
import { SourcesPanel } from '@/components/results/SourcesPanel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import { DATE_RANGE_LABELS, DEPTH_LABELS, REPORT_TYPE_LABELS } from '@/lib/constants';
import { formatDate, formatNumber } from '@/lib/utils';
import { USE_MOCKS } from '@/services/apiClient';
import { researchService } from '@/services/researchService';
import type { EvidenceItem, ResearchCoverage, ResearchProject, Source } from '@/types';

export default function ResultsPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { getProject, isLoading, refreshProject } = useResearch();
  const project = getProject(id);
  const projectId = project?.id;
  const needsFindings = Boolean(project && project.status === 'awaiting_review' && !project.result);
  const [findingsLoadFailed, setFindingsLoadFailed] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);

  useEffect(() => {
    if (!projectId || !needsFindings) {
      setFindingsLoadFailed(false);
      return;
    }
    let active = true;
    setFindingsLoadFailed(false);
    refreshProject(projectId)
      .then(() => {
        if (active) setFindingsLoadFailed(false);
      })
      .catch(() => {
        if (active) setFindingsLoadFailed(true);
      });
    return () => {
      active = false;
    };
  }, [projectId, needsFindings, refreshProject, loadAttempt]);

  if (!project && isLoading) {
    return (
      <div className="page-shell">
        <div className="flex items-center justify-center gap-2 py-24 text-[13px] text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading research results…
        </div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={FileX2}
          title="Research results not found"
          description="This project may not exist, or the link is incorrect. You can reopen any project from your research history."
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

  if (needsFindings && findingsLoadFailed) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={FileQuestion}
          title="Could not load the findings"
          description="The research finished, but its findings could not be loaded. Check that the backend is running and try again."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Button onClick={() => setLoadAttempt((value) => value + 1)}>
                <RotateCcw className="h-4 w-4" />
                Try again
              </Button>
              <Button variant="outline" onClick={() => navigate('/history')}>
                Back to research history
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  if (needsFindings) {
    return (
      <div className="page-shell">
        <div className="flex items-center justify-center gap-2 py-24 text-[13px] text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading findings for review…
        </div>
      </div>
    );
  }

  if (project.status === 'in_progress') {
    return (
      <div className="page-shell">
        <EmptyState
          icon={Clock3}
          title="Research is still in progress"
          description="Results will appear here after all eight workflow stages finish. You can follow the live activity in the workspace."
          action={
            <Button onClick={() => navigate(`/research/${project.id}/live`)}>
              Open live workspace
              <ArrowRight className="h-4 w-4" />
            </Button>
          }
        />
      </div>
    );
  }

  if ((project.status !== 'completed' && project.status !== 'awaiting_review') || !project.result) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={FileQuestion}
          title="No results were generated"
          description="This research was stopped before completion, so there are no findings or sources to review. Partial activity is kept in the workspace."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Button variant="outline" onClick={() => navigate(`/research/${project.id}/live`)}>
                Open workspace
              </Button>
              <Button onClick={() => navigate('/research/new')}>
                <RotateCcw className="h-4 w-4" />
                Start new research
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  return <ResultsContent key={project.id} project={project} />;
}

function ResultsContent({ project }: { project: ResearchProject }) {
  const navigate = useNavigate();
  const { generateReport, getReport, approveFindings } = useResearch();
  const { toast } = useToast();
  const [generating, setGenerating] = useState(false);
  const [approvingFindings, setApprovingFindings] = useState(false);
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [sourceDialogOpen, setSourceDialogOpen] = useState(false);
  const [citationNumber, setCitationNumber] = useState<number | undefined>(undefined);
  const [evidence, setEvidence] = useState<EvidenceItem[]>([]);
  const [evidenceCoverage, setEvidenceCoverage] = useState<ResearchCoverage[]>([]);

  useEffect(() => {
    if (USE_MOCKS) return;
    let active = true;
    researchService
      .getEvidence(project.id)
      .then((response) => {
        if (!active) return;
        setEvidence(response.evidence ?? []);
        setEvidenceCoverage(response.coverage ?? []);
      })
      .catch(() => {
        // Results stay usable even when the optional evidence detail cannot be loaded.
      });
    return () => {
      active = false;
    };
  }, [project.id]);

  const result = project.result;
  const metrics = project.metrics;
  const report = getReport(project.reportId ?? undefined);
  const hasReport = Boolean(report);
  const coverage = evidenceCoverage.length > 0
    ? evidenceCoverage
    : project.result?.coverage ?? project.questions.map((question) => question.coverage).filter((item): item is ResearchCoverage => Boolean(item));
  const awaitingApproval = project.status === 'awaiting_review' && !project.findingsApproved;
  const isAwaitingReview = project.status === 'awaiting_review';
  if (!result) return null;

  const handleViewSource = (source: Source, citation?: number) => {
    setSelectedSource(source);
    setCitationNumber(citation);
    setSourceDialogOpen(true);
  };

  const handleReportAction = async () => {
    if (report) {
      navigate(`/reports/${report.id}`);
      return;
    }
    if (generating) return;
    setGenerating(true);
    try {
      const created = await generateReport(project.id);
      toast({
        title: 'Final report generated',
        description: 'Your formatted report is ready to read, edit and export.',
        variant: 'success',
      });
      navigate(`/reports/${created.id}`);
    } catch (error) {
      toast({
        title: 'Could not generate the report',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
      setGenerating(false);
    }
  };

  const handleApproveFindings = async () => {
    if (approvingFindings) return;
    setApprovingFindings(true);
    try {
      await approveFindings(project.id);
      toast({
        title: 'Findings approved',
        description: 'You can now generate the final report from this evidence base.',
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not approve the findings',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setApprovingFindings(false);
    }
  };

  const reportButton = awaitingApproval ? (
    <Button size="lg" className="group" onClick={handleApproveFindings} disabled={approvingFindings} aria-busy={approvingFindings}>
      {approvingFindings ? (
        <>
          <Loader2 className="h-4 w-4 animate-spin" />
          Approving findings…
        </>
      ) : (
        <>
          <CheckCircle2 className="h-4 w-4" />
          Approve Findings
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
        </>
      )}
    </Button>
  ) : hasReport ? (
    <Button size="lg" className="group" onClick={handleReportAction}>
      <FileText className="h-4 w-4" />
      Open Final Report
      <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
    </Button>
  ) : (
    <Button size="lg" className="group" onClick={handleReportAction} disabled={generating} aria-busy={generating}>
      {generating ? (
        <>
          <Loader2 className="h-4 w-4 animate-spin" />
          Generating report…
        </>
      ) : (
        <>
          <Sparkles className="h-4 w-4" />
          Generate Final Report
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
        </>
      )}
    </Button>
  );

  return (
    <div className="relative">
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6"
        >
          <Button variant="ghost" size="sm" className="-ml-2.5 mb-3 text-muted-foreground" onClick={() => navigate('/history')}>
            <ArrowLeft className="h-3.5 w-3.5" />
            Research history
          </Button>

          <div className="flex flex-col gap-5 xl:flex-row xl:items-end xl:justify-between">
            <div className="min-w-0 max-w-3xl">
              <div className="mb-2.5 flex flex-wrap items-center gap-2">
                <span className="label-caps text-primary">Research results</span>
                <span className="text-border">/</span>
                <span className="text-[11.5px] text-muted-foreground">
                  {REPORT_TYPE_LABELS[project.config.reportType]} report · {DEPTH_LABELS[project.config.depth]}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                <h1 className="text-[25px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
                  {project.title}
                </h1>
                {isAwaitingReview ? (
                  project.findingsApproved ? (
                    <Badge variant="accent" className="px-2.5 py-1">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Findings approved
                    </Badge>
                  ) : (
                    <Badge variant="warning" className="px-2.5 py-1">
                      <Clock3 className="h-3.5 w-3.5" />
                      Awaiting review
                    </Badge>
                  )
                ) : (
                  <Badge variant="success" className="px-2.5 py-1">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Completed
                  </Badge>
                )}
              </div>
              <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px] text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <CalendarDays className="h-3.5 w-3.5" strokeWidth={1.8} />
                  {project.status === 'completed' ? 'Completed' : 'Updated'}{' '}
                  {formatDate(project.completedAt ?? project.updatedAt, { month: 'long', day: 'numeric', year: 'numeric' })}
                </span>
                <span className="text-border">·</span>
                <span>{metrics.questionsAnswered} research questions answered</span>
                <span className="text-border">·</span>
                <span>{formatNumber(metrics.sourcesDiscovered)} sources screened</span>
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap gap-2">{reportButton}</div>
          </div>
        </motion.header>

        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.05 }}>
          <ResultsSummaryCards metrics={metrics} />
        </motion.div>

        <motion.section
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.1 }}
          className="surface-card relative mt-5 overflow-hidden"
          aria-labelledby="executive-summary-heading"
        >
          <div className="relative grid gap-6 p-5 sm:p-6 xl:grid-cols-[minmax(0,1fr)_250px] xl:gap-8 xl:p-7">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                  <Sparkles className="h-4 w-4" strokeWidth={1.9} />
                </span>
                <h2 id="executive-summary-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                  Executive summary
                </h2>
                <Badge variant="accent" className="ml-auto hidden sm:inline-flex">
                  Synthesized from {formatNumber(metrics.sourcesAccepted)} sources
                </Badge>
              </div>
              <p className="editorial-dropcap mt-5 font-serif text-[17px] leading-[1.75] tracking-[-0.005em] text-foreground/90">
                {result.executiveSummary}
              </p>
            </div>

            <div className="rounded-xl border border-border bg-secondary/30 p-4 xl:self-start">
              <p className="label-caps">Research scope</p>
              <dl className="mt-3.5 space-y-3 text-[12px]">
                <div className="flex items-start justify-between gap-3">
                  <dt className="shrink-0 text-muted-foreground">Depth</dt>
                  <dd className="text-right font-medium text-foreground">{DEPTH_LABELS[project.config.depth]}</dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="shrink-0 text-muted-foreground">Report type</dt>
                  <dd className="text-right font-medium text-foreground">{REPORT_TYPE_LABELS[project.config.reportType]}</dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="shrink-0 text-muted-foreground">Audience</dt>
                  <dd className="text-right font-medium text-foreground">{project.config.targetAudience}</dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="shrink-0 text-muted-foreground">Date range</dt>
                  <dd className="text-right font-medium text-foreground">{DATE_RANGE_LABELS[project.config.dateRange]}</dd>
                </div>
                <div className="flex items-start justify-between gap-3 border-t border-border/70 pt-3">
                  <dt className="shrink-0 text-muted-foreground">Evidence points</dt>
                  <dd className="text-right font-semibold tabular-nums text-foreground">{formatNumber(metrics.evidenceCollected)}</dd>
                </div>
              </dl>
            </div>
          </div>
        </motion.section>

        <div className="mt-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_340px] 2xl:grid-cols-[minmax(0,1fr)_370px]">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.14 }}
            className="min-w-0 space-y-5"
          >
            <ResultsInsights
              result={result}
              sources={project.sources}
              questions={project.questions}
              onViewSource={handleViewSource}
            />
            <EvidencePanel
              evidence={evidence}
              coverage={coverage}
              questions={project.questions}
              sources={project.sources}
              onViewSource={handleViewSource}
            />
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.18 }}
            className="min-w-0"
          >
            <SourcesPanel
              sources={project.sources}
              discovered={metrics.sourcesDiscovered}
              accepted={metrics.sourcesAccepted}
              onViewSource={handleViewSource}
            />
          </motion.div>
        </div>

        <motion.section
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.22 }}
          className="surface-card mt-5 flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6"
          aria-label="Next step"
        >
          <div className="flex items-start gap-3.5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-accent-foreground">
              {hasReport ? <FileText className="h-[18px] w-[18px]" /> : awaitingApproval ? <CheckCircle2 className="h-[18px] w-[18px]" /> : <Sparkles className="h-[18px] w-[18px]" />}
            </span>
            <div>
              <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                {awaitingApproval
                  ? 'Review the findings before the report is written'
                  : hasReport
                    ? 'Your final report is ready'
                    : 'Turn this research into a final report'}
              </h2>
              <p className="mt-1 max-w-xl text-[13px] leading-relaxed text-muted-foreground">
                {awaitingApproval
                  ? 'Check the answers, key discoveries, statistics, contradictions and sources above. When you approve, ResearchPilot writes the final report from this exact evidence base.'
                  : hasReport
                    ? 'Open the formatted report to read, edit, export, copy or regenerate sections. Every citation links back to its source.'
                    : 'ResearchPilot will shape the summary, findings, analysis, discussion, conclusion, recommendations and references into a formatted, citation-backed document.'}
              </p>
            </div>
          </div>
          <div className="shrink-0">{reportButton}</div>
        </motion.section>
      </div>

      <SourceDialog
        source={selectedSource}
        open={sourceDialogOpen}
        onOpenChange={setSourceDialogOpen}
        citationNumber={citationNumber}
      />
    </div>
  );
}
