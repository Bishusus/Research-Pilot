import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowUpRight, CalendarDays, FileCheck2, History, Plus, Search, SearchX, X } from 'lucide-react';
import { ReportAvailability } from '@/components/common/ReportAvailability';
import { ReportTypeGlyph } from '@/components/common/ReportTypeGlyph';
import { EmptyState } from '@/components/common/States';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useResearch } from '@/context/ResearchContext';
import { DEPTH_LABELS, REPORT_TYPE_LABELS, REPORT_TYPE_OPTIONS } from '@/lib/constants';
import { getProjectDestination } from '@/lib/navigation';
import { formatDate, formatRelativeDate } from '@/lib/utils';
import type { HistoryFilters, ProjectStatus, ReportType } from '@/types';

const DATE_OPTIONS: { value: HistoryFilters['dateRange']; label: string; days: number | null }[] = [
  { value: 'all', label: 'All dates', days: null },
  { value: '7d', label: 'Last 7 days', days: 7 },
  { value: '30d', label: 'Last 30 days', days: 30 },
  { value: '90d', label: 'Last 90 days', days: 90 },
];

const STATUS_OPTIONS: { value: ProjectStatus | 'all'; label: string }[] = [
  { value: 'all', label: 'All statuses' },
  { value: 'completed', label: 'Completed' },
  { value: 'awaiting_review', label: 'Awaiting Review' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'cancelled', label: 'Cancelled' },
  { value: 'failed', label: 'Failed' },
];

const SORT_OPTIONS: { value: HistoryFilters['sort']; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'sources', label: 'Most sources' },
  { value: 'title', label: 'Title A–Z' },
];

export default function HistoryPage() {
  const navigate = useNavigate();
  const { projects, beginDraft } = useResearch();
  const [query, setQuery] = useState('');
  const [dateFilter, setDateFilter] = useState<HistoryFilters['dateRange']>('all');
  const [reportType, setReportType] = useState<ReportType | 'all'>('all');
  const [status, setStatus] = useState<ProjectStatus | 'all'>('all');
  const [sort, setSort] = useState<HistoryFilters['sort']>('newest');

  const hasActiveFilters = query.trim() !== '' || dateFilter !== 'all' || reportType !== 'all' || status !== 'all' || sort !== 'newest';

  const resetFilters = () => {
    setQuery('');
    setDateFilter('all');
    setReportType('all');
    setStatus('all');
    setSort('newest');
  };

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const days = DATE_OPTIONS.find((option) => option.value === dateFilter)?.days ?? null;
    const cutoff = days ? Date.now() - days * 86_400_000 : null;

    const list = projects.filter((project) => {
      if (needle) {
        const haystack = [
          project.title,
          project.config.topic,
          project.config.objectives,
          project.config.targetAudience,
          REPORT_TYPE_LABELS[project.config.reportType],
        ]
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      if (cutoff !== null && new Date(project.createdAt).getTime() < cutoff) return false;
      if (reportType !== 'all' && project.config.reportType !== reportType) return false;
      if (status !== 'all' && project.status !== status) return false;
      return true;
    });

    return [...list].sort((a, b) => {
      switch (sort) {
        case 'oldest':
          return new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime();
        case 'sources':
          return b.metrics.sourcesDiscovered - a.metrics.sourcesDiscovered;
        case 'title':
          return a.title.localeCompare(b.title);
        default:
          return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
      }
    });
  }, [projects, query, dateFilter, reportType, status, sort]);

  const startNewResearch = () => {
    beginDraft();
    navigate('/research/new');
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
              Research History
            </h1>
            <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
              Search, filter and reopen every research project in your workspace.
            </p>
          </div>
          <Button className="w-fit" onClick={startNewResearch}>
            <Plus className="h-4 w-4" />
            New Research
          </Button>
        </motion.header>

        <motion.section
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.05 }}
          className="surface-card p-4 sm:p-5"
          aria-label="Search and filter research"
        >
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground/75" />
            <Input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search by title, topic, objective or audience…"
              aria-label="Search research projects"
              className="h-11 pl-9 pr-10 text-[13.5px]"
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

          <div className="mt-3 grid grid-cols-2 gap-2.5 lg:grid-cols-4 xl:flex xl:items-center">
            <Select value={dateFilter} onValueChange={(value) => setDateFilter(value as HistoryFilters['dateRange'])}>
              <SelectTrigger aria-label="Filter by date" className="h-9 text-[12.5px] xl:w-[140px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DATE_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={reportType} onValueChange={(value) => setReportType(value as ReportType | 'all')}>
              <SelectTrigger aria-label="Filter by report type" className="h-9 text-[12.5px] xl:w-[148px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All report types</SelectItem>
                {REPORT_TYPE_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={status} onValueChange={(value) => setStatus(value as ProjectStatus | 'all')}>
              <SelectTrigger aria-label="Filter by status" className="h-9 text-[12.5px] xl:w-[140px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {STATUS_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={sort} onValueChange={(value) => setSort(value as HistoryFilters['sort'])}>
              <SelectTrigger aria-label="Sort research projects" className="h-9 text-[12.5px] xl:w-[142px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {SORT_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            {hasActiveFilters && (
              <Button variant="ghost" size="sm" onClick={resetFilters} className="col-span-2 h-9 justify-center text-muted-foreground lg:col-span-4 xl:ml-auto xl:col-span-1">
                <X className="h-3.5 w-3.5" />
                Reset filters
              </Button>
            )}
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-3 text-[11.5px] text-muted-foreground">
            <span>
              Showing <span className="font-semibold text-foreground">{filtered.length}</span> of {projects.length}{' '}
              {projects.length === 1 ? 'project' : 'projects'}
            </span>
            <span>Sorted by {SORT_OPTIONS.find((option) => option.value === sort)?.label.toLowerCase()}</span>
          </div>
        </motion.section>

        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.1 }}
          className="mt-5"
        >
          {filtered.length === 0 ? (
            projects.length === 0 ? (
              <EmptyState
                icon={History}
                title="No research projects yet"
                description="Start with a question on the dashboard. Every project, source and report will be kept here."
                action={
                  <Button onClick={startNewResearch}>
                    <Plus className="h-4 w-4" />
                    Start new research
                  </Button>
                }
              />
            ) : (
              <EmptyState
                icon={SearchX}
                title="No projects match these filters"
                description="Try a different keyword, date range, report type or status. You can also reset all filters."
                action={
                  <Button variant="outline" onClick={resetFilters}>
                    <X className="h-4 w-4" />
                    Clear filters
                  </Button>
                }
              />
            )
          ) : (
            <>
              {/* Desktop table */}
              <div className="surface-card hidden overflow-hidden md:block">
                <div className="grid grid-cols-[minmax(0,1fr)_112px_106px_128px_118px_86px] items-center gap-3 border-b border-border bg-secondary/30 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">
                  <span>Research</span>
                  <span>Created</span>
                  <span>Sources</span>
                  <span>Status</span>
                  <span>Report</span>
                  <span className="sr-only">Action</span>
                </div>
                <div className="divide-y divide-border/80">
                  {filtered.map((project) => {
                    const destination = getProjectDestination(project);
                    const sourceCount =
                      project.status === 'completed' ? project.metrics.sourcesAccepted : project.metrics.sourcesDiscovered;
                    return (
                      <div
                        key={project.id}
                        className="group grid grid-cols-[minmax(0,1fr)_112px_106px_128px_118px_86px] items-center gap-3 px-5 py-4 transition-colors hover:bg-secondary/35"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary/50 text-muted-foreground transition-colors group-hover:border-primary/20 group-hover:bg-accent group-hover:text-accent-foreground">
                            <ReportTypeGlyph type={project.config.reportType} />
                          </span>
                          <div className="min-w-0">
                            <Link
                              to={destination}
                              className="block truncate text-[13.5px] font-semibold tracking-[-0.005em] text-foreground transition-colors hover:text-primary"
                            >
                              {project.title}
                            </Link>
                            <p className="mt-0.5 truncate text-[11.5px] text-muted-foreground">
                              {REPORT_TYPE_LABELS[project.config.reportType]} report
                              <span className="mx-1.5 text-border">·</span>
                              {DEPTH_LABELS[project.config.depth]}
                              <span className="mx-1.5 text-border">·</span>
                              {formatRelativeDate(project.createdAt)}
                            </p>
                          </div>
                        </div>
                        <span className="text-[12.5px] tabular-nums text-muted-foreground">{formatDate(project.createdAt)}</span>
                        <span className="text-[12.5px] text-muted-foreground">
                          <span className="font-medium tabular-nums text-foreground">{sourceCount}</span>{' '}
                          <span className="text-[11px]">{project.status === 'completed' ? 'accepted' : 'found'}</span>
                        </span>
                        <span>
                          <StatusBadge status={project.status} />
                        </span>
                        <span>
                          {project.reportId ? (
                            <Link to={`/reports/${project.reportId}`} className="inline-flex" title="Open final report">
                              <Badge variant="success" className="transition-colors hover:bg-success/15">
                                <FileCheck2 className="h-3 w-3" />
                                Available
                              </Badge>
                            </Link>
                          ) : (
                            <ReportAvailability project={project} />
                          )}
                        </span>
                        <Button asChild variant="outline" size="sm" className="h-8 px-2.5">
                          <Link to={destination} aria-label={`Open ${project.title}`}>
                            Open
                            <ArrowUpRight className="h-3 w-3" />
                          </Link>
                        </Button>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Mobile cards */}
              <div className="space-y-3 md:hidden">
                {filtered.map((project) => {
                  const destination = getProjectDestination(project);
                  const sourceCount =
                    project.status === 'completed' ? project.metrics.sourcesAccepted : project.metrics.sourcesDiscovered;
                  return (
                    <div key={project.id} className="surface-card p-4">
                      <div className="flex items-start gap-3">
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary/50 text-muted-foreground">
                          <ReportTypeGlyph type={project.config.reportType} />
                        </span>
                        <div className="min-w-0 flex-1">
                          <Link
                            to={destination}
                            className="text-[14px] font-semibold leading-snug tracking-[-0.01em] text-foreground transition-colors hover:text-primary"
                          >
                            {project.title}
                          </Link>
                          <p className="mt-1 text-[11.5px] text-muted-foreground">
                            {REPORT_TYPE_LABELS[project.config.reportType]} report · {DEPTH_LABELS[project.config.depth]}
                          </p>
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <StatusBadge status={project.status} />
                        {project.reportId ? (
                          <Link to={`/reports/${project.reportId}`}>
                            <Badge variant="success">
                              <FileCheck2 className="h-3 w-3" />
                              Available
                            </Badge>
                          </Link>
                        ) : (
                          <ReportAvailability project={project} />
                        )}
                      </div>
                      <div className="mt-3 flex items-center justify-between gap-3 border-t border-border/70 pt-3">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-muted-foreground">
                          <span className="inline-flex items-center gap-1.5">
                            <CalendarDays className="h-3 w-3" strokeWidth={1.8} />
                            {formatDate(project.createdAt)}
                          </span>
                          <span className="tabular-nums">{sourceCount} sources</span>
                        </div>
                        <Button asChild variant="outline" size="sm" className="h-8 px-2.5">
                          <Link to={destination}>
                            Open
                            <ArrowUpRight className="h-3 w-3" />
                          </Link>
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </motion.div>
      </div>
    </div>
  );
}
