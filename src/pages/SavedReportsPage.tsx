import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Bookmark,
  BookmarkMinus,
  CalendarDays,
  FolderKanban,
  Plus,
  Search,
  SearchX,
  X,
} from 'lucide-react';
import { ReportTypeGlyph } from '@/components/common/ReportTypeGlyph';
import { EmptyState } from '@/components/common/States';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import { REPORT_TYPE_LABELS } from '@/lib/constants';
import { formatDate, formatNumber } from '@/lib/utils';
import type { Report } from '@/types';

export default function SavedReportsPage() {
  const navigate = useNavigate();
  const { reports, projects, toggleReportSaved, beginDraft } = useResearch();
  const { toast } = useToast();
  const [query, setQuery] = useState('');

  const savedReports = useMemo(
    () =>
      reports
        .filter((report) => report.saved)
        .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()),
    [reports],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return savedReports;
    return savedReports.filter((report) => `${report.title} ${report.subtitle}`.toLowerCase().includes(needle));
  }, [savedReports, query]);

  const handleUnsave = async (report: Report) => {
    try {
      await toggleReportSaved(report.id);
      toast({
        title: 'Removed from saved reports',
        description: `"${report.title}" can be saved again from the report viewer.`,
      });
    } catch (error) {
      toast({
        title: 'Could not update saved reports',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[280px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
        >
          <div className="max-w-2xl">
            <p className="label-caps mb-2.5 text-primary">Library</p>
            <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
              Saved Reports
            </h1>
            <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
              Reports you bookmarked for quick access, editing and export.
            </p>
          </div>
          <Button
            variant="outline"
            className="w-fit"
            onClick={() => {
              beginDraft();
              navigate('/research/new');
            }}
          >
            <Plus className="h-4 w-4" />
            New Research
          </Button>
        </motion.header>

        {savedReports.length === 0 ? (
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.05 }}>
            <EmptyState
              icon={Bookmark}
              title="No saved reports yet"
              description="Open any finished report and select the bookmark icon to keep it in this library. Saved reports stay one click away."
              action={
                <Button asChild variant="outline">
                  <Link to="/history">
                    Browse research history
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
              }
            />
          </motion.div>
        ) : (
          <>
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: 0.05 }}
              className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="relative w-full sm:max-w-sm">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground/75" />
                <Input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search saved reports…"
                  aria-label="Search saved reports"
                  className="h-10 pl-9 pr-10 text-[13px]"
                />
                {query && (
                  <button
                    type="button"
                    onClick={() => setQuery('')}
                    aria-label="Clear search"
                    className="absolute right-2.5 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
              <p className="text-[11.5px] text-muted-foreground">
                <span className="font-semibold text-foreground">{filtered.length}</span> of {savedReports.length} saved{' '}
                {savedReports.length === 1 ? 'report' : 'reports'}
              </p>
            </motion.div>

            {filtered.length === 0 ? (
              <EmptyState
                icon={SearchX}
                title="No saved reports match your search"
                description="Try a shorter keyword or clear the search to see all saved reports."
                action={
                  <Button variant="outline" onClick={() => setQuery('')}>
                    <X className="h-4 w-4" />
                    Clear search
                  </Button>
                }
              />
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {filtered.map((report, index) => {
                  const project = projects.find((item) => item.id === report.projectId);
                  const reportType = project?.config.reportType ?? 'general';
                  return (
                    <motion.article
                      key={report.id}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.3, delay: 0.08 + index * 0.05 }}
                      className="surface-card group relative flex flex-col overflow-hidden transition-colors hover:border-primary/35"
                    >
                      <div className="flex flex-1 flex-col p-5 sm:p-6">
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                              <ReportTypeGlyph type={reportType} />
                            </span>
                            <Badge variant="secondary">{REPORT_TYPE_LABELS[reportType]} report</Badge>
                            {project && (
                              <Badge variant="outline" className="hidden sm:inline-flex">
                                {project.config.depth === 'quick' ? 'Quick Overview' : project.config.depth === 'standard' ? 'Standard' : 'Comprehensive'}
                              </Badge>
                            )}
                          </div>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            onClick={() => handleUnsave(report)}
                            title="Remove from saved reports"
                            aria-label={`Remove ${report.title} from saved reports`}
                            className="-mr-1 -mt-1 shrink-0 text-muted-foreground hover:text-foreground"
                          >
                            <BookmarkMinus className="h-4 w-4" />
                          </Button>
                        </div>

                        <h2 className="mt-4 font-serif text-[22px] font-medium leading-[1.2] tracking-[-0.015em] text-foreground transition-colors group-hover:text-primary sm:text-[24px]">
                          <Link to={`/reports/${report.id}`} className="rounded-sm">
                            {report.title}
                          </Link>
                        </h2>
                        <p className="mt-2 line-clamp-2 text-[13px] leading-relaxed text-muted-foreground">{report.subtitle}</p>

                        {project && (
                          <p className="mt-3 flex min-w-0 items-center gap-1.5 text-[11.5px] text-muted-foreground">
                            <FolderKanban className="h-3.5 w-3.5 shrink-0" strokeWidth={1.8} />
                            <span className="shrink-0">Research project:</span>
                            <span className="truncate font-medium text-foreground/75">{project.title}</span>
                          </p>
                        )}

                        <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-border/70 pt-3.5 text-[11.5px] text-muted-foreground">
                          <span className="inline-flex items-center gap-1.5">
                            <CalendarDays className="h-3.5 w-3.5" strokeWidth={1.8} />
                            {formatDate(report.createdAt)}
                          </span>
                          <span>{report.readingTimeMinutes} min read</span>
                          <span>{formatNumber(report.wordCount)} words</span>
                          <span>{report.referenceIds.length} references</span>
                        </div>

                        <div className="mt-5 flex flex-wrap items-center gap-2">
                          <Button asChild size="sm" className="group/btn flex-1">
                            <Link to={`/reports/${report.id}`}>
                              Open report
                              <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover/btn:translate-x-0.5" />
                            </Link>
                          </Button>
                          {project && (
                            <Button asChild variant="outline" size="sm">
                              <Link to={`/research/${project.id}/results`}>Research overview</Link>
                            </Button>
                          )}
                        </div>
                      </div>
                    </motion.article>
                  );
                })}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
