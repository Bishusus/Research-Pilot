import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  CalendarDays,
  Check,
  ChevronDown,
  Clock3,
  Copy,
  Download,
  Ellipsis,
  ExternalLink,
  FileX2,
  List,
  Loader2,
  MessageSquarePlus,
  Pencil,
  Printer,
  RefreshCw,
  Send,
} from 'lucide-react';
import { CitationsDialog } from '@/components/report/CitationsDialog';
import { QualityPanel } from '@/components/report/QualityPanel';
import { ReportToc, ReportTocContent } from '@/components/report/ReportToc';
import { RichText } from '@/components/report/RichText';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { LogoMark } from '@/components/common/Logo';
import { SourceDialog } from '@/components/common/SourceDialog';
import { EmptyState } from '@/components/common/States';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import { REPORT_TYPE_LABELS, SOURCE_TYPE_LABELS } from '@/lib/constants';
import { copyReportToClipboard, exportReportAsDocx } from '@/lib/exportReport';
import { cn, formatDate, formatNumber, getInitials } from '@/lib/utils';
import { researchService } from '@/services/researchService';
import { USE_MOCKS } from '@/services/apiClient';
import type { Report, ReportSection, Source } from '@/types';

const FOLLOW_UP_SUGGESTIONS = [
  'Find more recent 2026 data',
  'Add a counter-argument',
  'Compare outcomes by region',
];

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { getReport, isLoading } = useResearch();
  const report = getReport(id);

  if (!report && isLoading) {
    return (
      <div className="page-shell">
        <div className="flex items-center justify-center gap-2 py-24 text-[13px] text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading report…
        </div>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={FileX2}
          title="Report not found"
          description="This report may not exist yet, or the link is incorrect. Generate it from the project results or open a saved report."
          action={
            <Button onClick={() => navigate('/saved')}>
              <ArrowLeft className="h-4 w-4" />
              Back to saved reports
            </Button>
          }
        />
      </div>
    );
  }

  return <ReportViewer key={report.id} report={report} />;
}

function ReportViewer({ report }: { report: Report }) {
  const navigate = useNavigate();
  const { profile, getProjectForReport, toggleReportSaved, updateReportSection, regenerateReportSection } = useResearch();
  const { toast } = useToast();
  const project = getProjectForReport(report);

  const sources = useMemo<Source[]>(() => {
    const pool = project?.sources ?? [];
    const byId = new Map(pool.map((source) => [source.id, source]));
    return report.referenceIds.map((sourceId) => byId.get(sourceId)).filter((source): source is Source => Boolean(source));
  }, [project, report.referenceIds]);

  const [editMode, setEditMode] = useState(false);
  const [draftSections, setDraftSections] = useState<ReportSection[] | null>(null);
  const [citationsOpen, setCitationsOpen] = useState(false);
  const [followUpOpen, setFollowUpOpen] = useState(false);
  const [followUpText, setFollowUpText] = useState('');
  const [followUpLoading, setFollowUpLoading] = useState(false);
  const [regenerateTarget, setRegenerateTarget] = useState<ReportSection | null>(null);
  const [regeneratingId, setRegeneratingId] = useState<string | null>(null);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [exportingDocx, setExportingDocx] = useState(false);
  const [savingEdits, setSavingEdits] = useState(false);
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [citationNumber, setCitationNumber] = useState<number | undefined>(undefined);
  const [sourceDialogOpen, setSourceDialogOpen] = useState(false);
  const [activeSection, setActiveSection] = useState(report.sections[0]?.id ?? 'references');
  const detailsRef = useRef<HTMLDetailsElement>(null);

  const sectionKey = report.sections.map((section) => section.id).join('|');
  const reportTypeLabel = REPORT_TYPE_LABELS[project?.config.reportType ?? 'general'];

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;
    const ids = [...report.sections.map((section) => section.id), 'references'];
    const elements = ids
      .map((sectionId) => document.getElementById(`section-${sectionId}`))
      .filter((element): element is HTMLElement => Boolean(element));
    if (!elements.length) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]?.target.id) {
          setActiveSection(visible[0].target.id.replace('section-', ''));
        }
      },
      { rootMargin: '-140px 0px -62% 0px', threshold: 0 },
    );
    elements.forEach((element) => observer.observe(element));
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sectionKey, editMode]);

  const scrollToSection = (sectionId: string) => {
    setActiveSection(sectionId);
    document.getElementById(`section-${sectionId}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const handleMobileNavigate = (sectionId: string) => {
    scrollToSection(sectionId);
    detailsRef.current?.removeAttribute('open');
  };

  const openSource = (source: Source, number: number) => {
    setSelectedSource(source);
    setCitationNumber(number);
    setSourceDialogOpen(true);
  };

  const handleCitationClick = (number: number) => {
    const source = sources[number - 1];
    if (!source) {
      toast({
        title: 'Citation not available',
        description: `Reference ${number} is not attached to this report.`,
        variant: 'warning',
      });
      return;
    }
    openSource(source, number);
  };

  const handleCitationFromList = (source: Source, number: number) => {
    setCitationsOpen(false);
    window.setTimeout(() => openSource(source, number), 120);
  };

  const handleToggleSaved = async () => {
    const wasSaved = report.saved;
    try {
      await toggleReportSaved(report.id);
      toast({
        title: wasSaved ? 'Removed from saved reports' : 'Saved to your library',
        description: wasSaved ? 'You can save it again at any time.' : 'Find this report under Saved Reports.',
        variant: wasSaved ? 'default' : 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not update saved reports',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    }
  };

  const startEditing = () => {
    setDraftSections(
      report.sections.map((section) => ({
        ...section,
        content: [...section.content],
        bullets: section.bullets ? [...section.bullets] : undefined,
      })),
    );
    setEditMode(true);
    setRegenerateTarget(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const discardEditing = () => {
    setEditMode(false);
    setDraftSections(null);
    toast({ title: 'Edits discarded', description: 'The report is back to its saved version.' });
  };

  const updateDraftParagraph = (sectionId: string, paragraphIndex: number, value: string) => {
    setDraftSections((current) =>
      current
        ? current.map((section) =>
            section.id === sectionId
              ? { ...section, content: section.content.map((paragraph, index) => (index === paragraphIndex ? value : paragraph)) }
              : section,
          )
        : current,
    );
  };

  const updateDraftBullet = (sectionId: string, bulletIndex: number, value: string) => {
    setDraftSections((current) =>
      current
        ? current.map((section) =>
            section.id === sectionId && section.bullets
              ? { ...section, bullets: section.bullets.map((bullet, index) => (index === bulletIndex ? value : bullet)) }
              : section,
          )
        : current,
    );
  };

  const finishEditing = async () => {
    if (savingEdits) return;
    if (!draftSections) {
      setEditMode(false);
      return;
    }

    const prepared = draftSections.map((section) => ({
      id: section.id,
      content: section.content.map((paragraph) => paragraph.trim()).filter(Boolean),
      bullets: (section.bullets ?? []).map((bullet) => bullet.trim()).filter(Boolean),
    }));

    const emptySection = prepared.find((section) => section.content.length === 0 && section.bullets.length === 0);
    if (emptySection) {
      const title = report.sections.find((section) => section.id === emptySection.id)?.title ?? 'section';
      toast({
        title: 'A section cannot be empty',
        description: `Add text to "${title}" before finishing your edits.`,
        variant: 'warning',
      });
      return;
    }

    const changedSections = prepared.filter((section) => {
      const original = report.sections.find((item) => item.id === section.id);
      if (!original) return false;
      const contentChanged = JSON.stringify(original.content) !== JSON.stringify(section.content);
      const bulletsChanged = JSON.stringify(original.bullets ?? []) !== JSON.stringify(section.bullets);
      return contentChanged || bulletsChanged;
    });

    if (changedSections.length === 0) {
      setEditMode(false);
      setDraftSections(null);
      toast({ title: 'No changes to save', description: 'The report content is unchanged.' });
      return;
    }

    setSavingEdits(true);
    try {
      let changed = 0;
      for (const section of changedSections) {
        await updateReportSection(report.id, section.id, section.content, section.bullets);
        changed += 1;
      }
      setEditMode(false);
      setDraftSections(null);
      toast({
        title: 'Report updated',
        description: `${changed} ${changed === 1 ? 'section' : 'sections'} saved with your edits.`,
        variant: 'success',
      });
    } catch (error) {
      // Keep edit mode and the draft text so the user does not lose changes after a failed save.
      toast({
        title: 'Could not save your edits',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setSavingEdits(false);
    }
  };

  const requestRegenerate = (section: ReportSection) => {
    if (editMode) {
      toast({ title: 'Finish editing first', description: 'Save or discard your edits before regenerating a section.', variant: 'warning' });
      return;
    }
    if (regeneratingId) {
      toast({ title: 'A section is already being regenerated', variant: 'info' });
      return;
    }
    setRegenerateTarget(section);
  };

  const handleRegenerate = async () => {
    const target = regenerateTarget;
    if (!target || regeneratingId) return;
    setRegenerateTarget(null);
    setRegeneratingId(target.id);
    scrollToSection(target.id);
    try {
      await regenerateReportSection(report.id, target.id);
      toast({
        title: 'Section regenerated',
        description: `"${target.title}" was rewritten using the same evidence and citations.`,
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not regenerate the section',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setRegeneratingId(null);
    }
  };

  const handleCopy = async () => {
    try {
      await copyReportToClipboard(report, sources);
      toast({
        title: 'Report copied',
        description: 'The full report and references are on your clipboard.',
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not copy the report',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    }
  };

  const handleExportPdf = async () => {
    if (editMode) {
      toast({ title: 'Finish editing before exporting', description: 'Save or discard your edits, then export the PDF.', variant: 'warning' });
      return;
    }
    if (exportingPdf) return;
    if (USE_MOCKS) {
      toast({
        title: 'Opening print dialog',
        description: "Choose 'Save as PDF' as the destination to export this report.",
        variant: 'info',
      });
      window.setTimeout(() => window.print(), 180);
      return;
    }
    setExportingPdf(true);
    try {
      await researchService.downloadReportExport(report.id, 'pdf');
      toast({
        title: 'PDF export ready',
        description: 'The PDF was downloaded with your report and references.',
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not export the PDF file',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setExportingPdf(false);
    }
  };

  const handleExportDocx = async () => {
    if (editMode) {
      toast({ title: 'Finish editing before exporting', description: 'Save or discard your edits, then export the DOCX file.', variant: 'warning' });
      return;
    }
    if (exportingDocx) return;
    setExportingDocx(true);
    try {
      if (USE_MOCKS) {
        await exportReportAsDocx(report, sources, profile.name);
      } else {
        await researchService.downloadReportExport(report.id, 'docx');
      }
      toast({
        title: 'DOCX export ready',
        description: 'The Word document was downloaded with your report and references.',
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not export the DOCX file',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setExportingDocx(false);
    }
  };

  const handleFollowUp = async () => {
    const note = followUpText.trim();
    if (note.length < 8) {
      toast({ title: 'Describe what to investigate', description: 'Add a little more detail so the follow-up is useful.', variant: 'warning' });
      return;
    }
    setFollowUpLoading(true);
    try {
      await researchService.requestFurtherResearch(project?.id ?? report.projectId, note);
      setFollowUpOpen(false);
      setFollowUpText('');
      toast({
        title: 'Follow-up research requested',
        description: 'Your note was attached to this project for the next investigation.',
        variant: 'success',
      });
    } catch (error) {
      toast({
        title: 'Could not send the request',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    } finally {
      setFollowUpLoading(false);
    }
  };

  const currentSection = report.sections.find((section) => section.id === activeSection);
  const regeneratingSection = report.sections.find((section) => section.id === regeneratingId);

  return (
    <div className="relative">
      <div className="page-shell print-reset relative">
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="print-hidden mb-4 flex flex-wrap items-center justify-between gap-2"
        >
          <div className="flex flex-wrap items-center gap-2">
            <span className="label-caps text-primary">Report viewer</span>
            <span className="text-border">/</span>
            <span className="text-[11.5px] text-muted-foreground">{reportTypeLabel} report</span>
          </div>
          <p className="text-[11.5px] text-muted-foreground">
            Last updated {formatDate(report.updatedAt, { month: 'short', day: 'numeric', year: 'numeric' })} · v{report.version}
          </p>
        </motion.div>

        {/* Sticky report toolbar */}
        <div className="print-hidden sticky top-14 z-30 -mx-5 mb-5 border-b border-border bg-background/92 px-5 py-2.5 backdrop-blur-md sm:-mx-7 sm:px-7 lg:top-0 lg:-mx-10 lg:px-10">
          <div className="flex items-center gap-1.5">
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => navigate(project ? `/research/${project.id}/results` : '/saved')}
              title={project ? 'Back to research results' : 'Back to saved reports'}
              aria-label={project ? 'Back to research results' : 'Back to saved reports'}
            >
              <ArrowLeft className="h-4 w-4" />
            </Button>
            <span className="mx-1 hidden h-5 w-px bg-border sm:block" aria-hidden="true" />
            <p className="hidden min-w-0 flex-1 truncate text-[12.5px] font-medium text-foreground md:block">{report.title}</p>

            <div className="flex flex-1 items-center justify-end gap-1 md:flex-none">
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => {
                  void handleToggleSaved();
                }}
                title={report.saved ? 'Remove from saved reports' : 'Save report'}
                aria-label={report.saved ? 'Remove from saved reports' : 'Save report'}
                aria-pressed={report.saved}
                className={cn(report.saved && 'text-primary hover:text-primary')}
              >
                {report.saved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
              </Button>

              <Button variant="outline" size="sm" className="px-2.5" onClick={handleCopy} title="Copy report content">
                <Copy className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Copy</span>
              </Button>

              <Button
                variant={editMode ? 'default' : 'outline'}
                size="sm"
                className="px-2.5"
                onClick={() => {
                  if (editMode) {
                    void finishEditing();
                  } else {
                    startEditing();
                  }
                }}
                disabled={savingEdits}
                title={editMode ? 'Finish editing and save changes' : 'Edit report content'}
              >
                {editMode ? (
                  savingEdits ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />
                ) : (
                  <Pencil className="h-3.5 w-3.5" />
                )}
                <span className="hidden sm:inline">
                  {editMode ? (savingEdits ? 'Saving…' : 'Finish editing') : 'Edit report'}
                </span>
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="px-2.5"
                onClick={() => {
                  void handleExportPdf();
                }}
                disabled={exportingPdf}
                title="Export as PDF"
              >
                {exportingPdf ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Printer className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{exportingPdf ? 'Exporting…' : 'Export PDF'}</span>
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="px-2.5"
                onClick={handleExportDocx}
                disabled={exportingDocx}
                title="Export as DOCX"
              >
                {exportingDocx ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{exportingDocx ? 'Exporting…' : 'Export DOCX'}</span>
              </Button>

              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" size="icon-sm" title="More report actions" aria-label="More report actions">
                    <Ellipsis className="h-4 w-4" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-60">
                  <DropdownMenuLabel>Report tools</DropdownMenuLabel>
                  <DropdownMenuItem onSelect={() => setCitationsOpen(true)}>
                    <List className="h-4 w-4" />
                    View citations
                    <span className="ml-auto text-[11px] tabular-nums text-muted-foreground">{sources.length}</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => setFollowUpOpen(true)}>
                    <MessageSquarePlus className="h-4 w-4" />
                    Request further research
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    disabled={editMode || activeSection === 'references' || !currentSection || Boolean(regeneratingId)}
                    onSelect={() => {
                      if (currentSection) requestRegenerate(currentSection);
                    }}
                  >
                    <RefreshCw className="h-4 w-4" />
                    Regenerate current section
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </div>
        </div>

        <div className="grid items-start gap-5 xl:grid-cols-[228px_minmax(0,1fr)] 2xl:grid-cols-[244px_minmax(0,1fr)]">
          <ReportToc
            sections={report.sections}
            sources={sources}
            activeSection={activeSection}
            regeneratingId={regeneratingId}
            onNavigate={scrollToSection}
            onOpenSource={openSource}
            readingTimeMinutes={report.readingTimeMinutes}
          />

          <main className="min-w-0">
            {/* Mobile / tablet contents */}
            <details ref={detailsRef} className="surface-card print-hidden group mb-4 overflow-hidden xl:hidden">
              <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3.5 text-[13px] font-semibold text-foreground [&::-webkit-details-marker]:hidden">
                <span className="flex items-center gap-2">
                  <List className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
                  Contents &amp; references
                  <span className="text-[11px] font-normal text-muted-foreground">({sources.length} references)</span>
                </span>
                <ChevronDown className="h-4 w-4 text-muted-foreground transition-transform duration-200 group-open:rotate-180" />
              </summary>
              <div className="border-t border-border p-2.5">
                <ReportTocContent
                  sections={report.sections}
                  sources={sources}
                  activeSection={activeSection}
                  regeneratingId={regeneratingId}
                  onNavigate={handleMobileNavigate}
                  onOpenSource={openSource}
                />
              </div>
            </details>

            <motion.article
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.05, ease: [0.22, 1, 0.36, 1] }}
              className="surface-card print-full relative mx-auto w-full max-w-[820px] overflow-hidden"
            >
              <div className="px-5 py-8 sm:px-10 sm:py-11 lg:px-14 lg:py-14">
                {/* Masthead */}
                <header className="border-b border-border pb-8">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <LogoMark className="h-6 w-6 rounded-lg" />
                      <span className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                        ResearchPilot · {reportTypeLabel} Report
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="secondary">v{report.version}</Badge>
                      {report.saved && (
                        <Badge variant="success">
                          <BookmarkCheck className="h-3 w-3" />
                          Saved
                        </Badge>
                      )}
                    </div>
                  </div>

                  <h1 className="mt-6 font-serif text-[34px] font-medium leading-[1.12] tracking-[-0.02em] text-foreground sm:text-[42px]">
                    {report.title}
                  </h1>
                  <p className="mt-4 max-w-2xl font-serif text-[17px] italic leading-relaxed text-muted-foreground sm:text-[19px]">
                    {report.subtitle}
                  </p>

                  <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2.5 text-[11.5px] text-muted-foreground">
                    <span className="inline-flex items-center gap-2">
                      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-primary text-[8.5px] font-semibold text-primary-foreground">
                        {getInitials(profile.name)}
                      </span>
                      <span className="font-medium text-foreground/80">{profile.name}</span>
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <CalendarDays className="h-3.5 w-3.5" strokeWidth={1.8} />
                      {formatDate(report.createdAt, { month: 'long', day: 'numeric', year: 'numeric' })}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Clock3 className="h-3.5 w-3.5" strokeWidth={1.8} />
                      {report.readingTimeMinutes} min read
                    </span>
                    <span>{formatNumber(report.wordCount)} words</span>
                    <button
                      type="button"
                      onClick={() => setCitationsOpen(true)}
                      className="print-hidden inline-flex items-center gap-1.5 font-medium text-primary transition-colors hover:text-primary/80"
                    >
                      <List className="h-3.5 w-3.5" strokeWidth={1.9} />
                      {sources.length} references
                    </button>
                  </div>
                </header>

                {editMode && (
                  <div className="print-hidden mt-7 flex flex-col gap-3 rounded-xl border border-primary/20 bg-accent/50 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex items-start gap-2.5">
                      <Pencil className="mt-0.5 h-4 w-4 shrink-0 text-primary" strokeWidth={1.9} />
                      <p className="text-[12.5px] leading-relaxed text-accent-foreground">
                        <span className="font-semibold">Editing mode.</span> Change any paragraph or key point below. Keep{' '}
                        <code className="rounded bg-card px-1 py-0.5 font-sans text-[11px]">**text**</code> for bold and{' '}
                        <code className="rounded bg-card px-1 py-0.5 font-sans text-[11px]">[[1]]</code> for citations.
                      </p>
                    </div>
                    <Button variant="ghost" size="sm" onClick={discardEditing} className="shrink-0 self-start text-muted-foreground sm:self-auto">
                      Discard changes
                    </Button>
                  </div>
                )}

                <QualityPanel report={report} />

                {/* Report sections */}
                <div className="mt-9 space-y-10">
                  {report.sections.map((section, index) => {
                    const draft = draftSections?.find((item) => item.id === section.id);
                    const isRegenerating = regeneratingId === section.id;
                    return (
                      <section
                        key={section.id}
                        id={`section-${section.id}`}
                        className="report-section scroll-mt-32 border-t border-border/70 pt-9 first:border-t-0 first:pt-0"
                        aria-labelledby={`heading-${section.id}`}
                      >
                        <div className="mb-5 flex items-start justify-between gap-3">
                          <div className="flex items-baseline gap-3">
                            <span className="font-sans text-[11px] font-semibold tabular-nums tracking-[0.08em] text-primary">
                              {String(index + 1).padStart(2, '0')}
                            </span>
                            <h2
                              id={`heading-${section.id}`}
                              className="font-serif text-[25px] font-medium leading-tight tracking-[-0.015em] text-foreground sm:text-[28px]"
                            >
                              {section.title}
                            </h2>
                          </div>
                          {!editMode && (
                            <Button
                              variant="ghost"
                              size="sm"
                              className="print-hidden -mr-2 shrink-0 gap-1.5 text-[11.5px] text-muted-foreground"
                              onClick={() => requestRegenerate(section)}
                              disabled={Boolean(regeneratingId) || savingEdits}
                              title={`Regenerate ${section.title}`}
                            >
                              {isRegenerating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                              <span className="hidden sm:inline">Regenerate</span>
                            </Button>
                          )}
                        </div>

                        {isRegenerating ? (
                          <div role="status" className="rounded-xl border border-primary/15 bg-accent/30 p-5">
                            <div className="flex items-center gap-2 text-[12.5px] font-medium text-accent-foreground">
                              <Loader2 className="h-4 w-4 animate-spin" />
                              Regenerating with the existing evidence base…
                            </div>
                            <div className="mt-4 space-y-2.5">
                              <Skeleton className="h-4 w-full" />
                              <Skeleton className="h-4 w-[94%]" />
                              <Skeleton className="h-4 w-[88%]" />
                              <Skeleton className="h-4 w-[62%]" />
                            </div>
                          </div>
                        ) : editMode && draft ? (
                          <div className="space-y-4">
                            {draft.content.map((paragraph, paragraphIndex) => (
                              <div key={paragraphIndex}>
                                <label
                                  htmlFor={`edit-${section.id}-${paragraphIndex}`}
                                  className="mb-1.5 block font-sans text-[10.5px] font-semibold uppercase tracking-[0.09em] text-muted-foreground"
                                >
                                  Paragraph {paragraphIndex + 1}
                                </label>
                                <Textarea
                                  id={`edit-${section.id}-${paragraphIndex}`}
                                  value={paragraph}
                                  rows={Math.min(10, Math.max(3, Math.ceil(paragraph.length / 92)))}
                                  onChange={(event) => updateDraftParagraph(section.id, paragraphIndex, event.target.value)}
                                  className="min-h-[96px] resize-y bg-background/60 font-serif text-[15.5px] leading-[1.7]"
                                />
                              </div>
                            ))}
                            {draft.bullets && draft.bullets.length > 0 && (
                              <div>
                                <p className="mb-1.5 font-sans text-[10.5px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">
                                  Key points
                                </p>
                                <div className="space-y-2">
                                  {draft.bullets.map((bullet, bulletIndex) => (
                                    <div key={bulletIndex} className="flex items-start gap-2.5">
                                      <span className="mt-4 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/60" />
                                      <Textarea
                                        aria-label={`${section.title} key point ${bulletIndex + 1}`}
                                        value={bullet}
                                        rows={Math.min(5, Math.max(1, Math.ceil(bullet.length / 78)))}
                                        onChange={(event) => updateDraftBullet(section.id, bulletIndex, event.target.value)}
                                        className="min-h-[58px] resize-y bg-background/60 font-serif text-[15px] leading-[1.65]"
                                      />
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        ) : (
                          <div className="report-prose">
                            {section.content.map((paragraph, paragraphIndex) => (
                              <p key={paragraphIndex}>
                                <RichText text={paragraph} onCitationClick={handleCitationClick} />
                              </p>
                            ))}
                            {section.bullets && section.bullets.length > 0 && (
                              <ul className="mt-5 space-y-2.5">
                                {section.bullets.map((bullet, bulletIndex) => (
                                  <li key={bulletIndex} className="flex items-start gap-3">
                                    <span className="mt-[11px] h-1.5 w-1.5 shrink-0 rounded-full bg-primary/55" aria-hidden="true" />
                                    <span className="font-serif text-[16.5px] leading-[1.7] text-foreground/90">
                                      <RichText text={bullet} onCitationClick={handleCitationClick} />
                                    </span>
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        )}
                      </section>
                    );
                  })}

                  {/* References */}
                  <section
                    id="section-references"
                    className="report-section scroll-mt-32 border-t border-border/70 pt-9"
                    aria-labelledby="heading-references"
                  >
                    <div className="mb-5 flex items-baseline gap-3">
                      <span className="font-sans text-[11px] font-semibold tabular-nums tracking-[0.08em] text-primary">
                        {String(report.sections.length + 1).padStart(2, '0')}
                      </span>
                      <h2 id="heading-references" className="font-serif text-[25px] font-medium leading-tight tracking-[-0.015em] text-foreground sm:text-[28px]">
                        References
                      </h2>
                    </div>

                    {report.referenceSummary && (() => {
                      const summary = report.referenceSummary;
                      const lifecycle = [
                        { label: 'Discovered', value: summary.discovered },
                        { label: 'Verified page', value: summary.verified },
                        { label: 'Accepted', value: summary.accepted },
                        { label: 'With evidence', value: summary.withEvidence },
                        { label: 'Used in findings', value: summary.usedInFindings },
                        { label: 'Cited in report', value: summary.citedInReport },
                        { label: 'Unused (excluded)', value: summary.unused },
                        { label: 'Duplicates', value: summary.duplicates },
                        { label: 'Invalid URL', value: summary.invalid },
                      ];
                      return (
                        <div className="print-hidden mb-5 rounded-xl border border-border bg-secondary/25 p-4">
                          <p className="font-sans text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                            Reference lifecycle
                          </p>
                          <dl className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-5">
                            {lifecycle.map((item) => (
                              <div key={item.label} className="rounded-lg border border-border bg-background/50 px-2.5 py-2">
                                <dt className="font-sans text-[10.5px] text-muted-foreground">{item.label}</dt>
                                <dd className="mt-0.5 font-sans text-[15px] font-semibold tabular-nums text-foreground">{item.value}</dd>
                              </div>
                            ))}
                          </dl>
                          {summary.unusedReferences && summary.unusedReferences.length > 0 && (
                            <details className="mt-3 rounded-lg border border-border bg-background/40 px-3 py-2">
                              <summary className="cursor-pointer font-sans text-[11.5px] font-medium text-muted-foreground">
                                {summary.unusedReferences.length} accepted source{summary.unusedReferences.length === 1 ? '' : 's'} not cited in the final report
                              </summary>
                              <ul className="mt-2 list-disc space-y-1 pl-4 font-sans text-[11.5px] leading-relaxed text-muted-foreground">
                                {summary.unusedReferences.map((item) => (
                                  <li key={item.id || item.title}>
                                    {item.title || 'Untitled source'} — {item.reason}
                                  </li>
                                ))}
                              </ul>
                            </details>
                          )}
                          {summary.duplicateGroups && summary.duplicateGroups.length > 0 && (
                            <p className="mt-2 font-sans text-[11.5px] leading-relaxed text-muted-foreground">
                              Duplicate groups: {summary.duplicateGroups.map((item) => `${item.duplicateTitle || item.duplicateId} (matched by ${item.matchedBy})`).join('; ')}
                            </p>
                          )}
                        </div>
                      );
                    })()}

                    {sources.length === 0 ? (
                      <p className="font-sans text-[13px] text-muted-foreground">No references are attached to this report.</p>
                    ) : (
                      <>
                        <p className="font-sans text-[12px] leading-relaxed text-muted-foreground">
                          Only sources cited in the report text are listed. Numbers match the citation markers. Select a title to inspect the source.
                        </p>
                        <ol className="mt-5 space-y-4">
                          {sources.map((source, index) => (
                            <li key={source.id} className="flex gap-3">
                              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-secondary font-sans text-[11px] font-semibold tabular-nums text-muted-foreground">
                                {index + 1}
                              </span>
                              <div className="min-w-0 flex-1">
                                <p className="font-serif text-[16px] leading-[1.55] text-foreground/90">
                                  {source.author ? `${source.author}. ` : ''}
                                  <button
                                    type="button"
                                    onClick={() => openSource(source, index + 1)}
                                    className="text-left underline decoration-border underline-offset-[3px] transition-colors hover:text-primary hover:decoration-primary/50"
                                  >
                                    {source.title}
                                  </button>
                                  . <span className="italic text-muted-foreground">{source.domain}</span>, {formatDate(source.publishedAt)}.
                                </p>
                                <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 font-sans">
                                  <a
                                    href={source.url}
                                    target="_blank"
                                    rel="noreferrer noopener"
                                    className="print-hidden inline-flex items-center gap-1 text-[11.5px] font-medium text-primary hover:underline"
                                  >
                                    View online
                                    <ExternalLink className="h-3 w-3" />
                                  </a>
                                  <span className="text-[11px] text-muted-foreground">{SOURCE_TYPE_LABELS[source.type]} source</span>
                                  <span className="text-[11px] text-muted-foreground">Relevance {source.relevance}%</span>
                                </div>
                              </div>
                            </li>
                          ))}
                        </ol>
                      </>
                    )}
                  </section>
                </div>

                <footer className="mt-12 border-t border-border pt-5 text-center font-sans text-[11px] leading-relaxed text-muted-foreground">
                  Generated with ResearchPilot · {formatDate(report.createdAt, { month: 'long', year: 'numeric' })} · Prepared for{' '}
                  {project?.config.targetAudience ?? 'decision-makers'}
                </footer>
              </div>
            </motion.article>
          </main>
        </div>
      </div>

      {/* Regenerate confirmation */}
      <ConfirmDialog
        open={Boolean(regenerateTarget)}
        onOpenChange={(open) => {
          if (!open) setRegenerateTarget(null);
        }}
        title="Regenerate this section?"
        description={
          regenerateTarget
            ? `ResearchPilot will rewrite the "${regenerateTarget.title}" section using the same evidence base and citation set. The current text will be replaced.`
            : ''
        }
        confirmLabel="Regenerate section"
        cancelLabel="Keep current text"
        onConfirm={() => {
          void handleRegenerate();
        }}
      />

      {regeneratingSection && (
        <span className="sr-only" role="status">
          Regenerating {regeneratingSection.title}
        </span>
      )}

      {/* Follow-up research request */}
      <Dialog
        open={followUpOpen}
        onOpenChange={(open) => {
          if (!followUpLoading) setFollowUpOpen(open);
        }}
      >
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-accent text-accent-foreground">
              <MessageSquarePlus className="h-5 w-5" strokeWidth={1.9} />
            </div>
            <DialogTitle>Request further research</DialogTitle>
            <DialogDescription>
              Tell ResearchPilot what is missing, what to verify or which angle to explore next. Your note is attached
              to this project for a follow-up investigation.
            </DialogDescription>
          </DialogHeader>

          <div>
            <Label htmlFor="follow-up-note" className="mb-2 block text-[13px]">
              What should we investigate next?
            </Label>
            <Textarea
              id="follow-up-note"
              autoFocus
              value={followUpText}
              maxLength={500}
              rows={4}
              disabled={followUpLoading}
              onChange={(event) => setFollowUpText(event.target.value)}
              placeholder="e.g. Find 2026 data on mid-market deployments and compare outcomes by region."
              className="min-h-[112px]"
            />
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {FOLLOW_UP_SUGGESTIONS.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  disabled={followUpLoading}
                  onClick={() =>
                    setFollowUpText((current) => {
                      const next = current.trim() ? `${current.trim()} ${suggestion}` : suggestion;
                      return next.slice(0, 500);
                    })
                  }
                  className="rounded-full border border-border bg-card px-2.5 py-1 text-[11px] font-medium text-muted-foreground transition-colors hover:border-primary/30 hover:text-foreground disabled:opacity-50"
                >
                  + {suggestion}
                </button>
              ))}
            </div>
            <p className="mt-2 text-right text-[11px] tabular-nums text-muted-foreground">{followUpText.length}/500</p>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setFollowUpOpen(false)} disabled={followUpLoading}>
              Cancel
            </Button>
            <Button onClick={handleFollowUp} disabled={followUpText.trim().length < 8 || followUpLoading}>
              {followUpLoading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending…
                </>
              ) : (
                <>
                  <Send className="h-3.5 w-3.5" />
                  Send request
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <CitationsDialog
        open={citationsOpen}
        onOpenChange={setCitationsOpen}
        sources={sources}
        onSelectSource={handleCitationFromList}
      />

      <SourceDialog
        source={selectedSource}
        open={sourceDialogOpen}
        onOpenChange={setSourceDialogOpen}
        citationNumber={citationNumber}
      />
    </div>
  );
}
