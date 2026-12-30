import { Link } from 'react-router-dom';
import { ArrowRight, ArrowUpRight, FolderSearch } from 'lucide-react';
import { ReportAvailability } from '@/components/common/ReportAvailability';
import { ReportTypeGlyph } from '@/components/common/ReportTypeGlyph';
import { StatusBadge } from '@/components/common/StatusBadge';
import { EmptyState } from '@/components/common/States';
import { Button } from '@/components/ui/button';
import { useResearch } from '@/context/ResearchContext';
import { DEPTH_LABELS, REPORT_TYPE_LABELS } from '@/lib/constants';
import { getProjectDestination } from '@/lib/navigation';
import { cn, formatDate, formatNumber } from '@/lib/utils';

export function RecentResearch() {
  const { projects } = useResearch();
  const recent = [...projects]
    .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())
    .slice(0, 5);

  return (
    <section aria-label="Recent research">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-[17px] font-semibold tracking-[-0.02em] text-foreground">Recent research</h2>
          <p className="mt-1 text-[13px] text-muted-foreground">Pick up where you left off or revisit completed work.</p>
        </div>
        <Button asChild variant="ghost" size="sm" className="text-muted-foreground">
          <Link to="/history">
            View all research
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </Button>
      </div>

      {recent.length === 0 ? (
        <EmptyState
          icon={FolderSearch}
          title="No research yet"
          description="Start with a question above. Your projects and reports will appear here."
        />
      ) : (
        <>
          <div className="surface-card hidden overflow-hidden md:block">
            <div className="grid grid-cols-[minmax(0,1fr)_118px_112px_132px_118px_44px] items-center gap-3 border-b border-border bg-secondary/30 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">
              <span>Research</span>
              <span>Created</span>
              <span>Sources</span>
              <span>Status</span>
              <span>Report</span>
              <span className="sr-only">Open</span>
            </div>
            <div className="divide-y divide-border/80">
              {recent.map((project) => {
                const destination = getProjectDestination(project);
                const sources = project.status === 'in_progress' ? project.metrics.sourcesDiscovered : project.metrics.sourcesAccepted;
                return (
                  <div
                    key={project.id}
                    className="group grid grid-cols-[minmax(0,1fr)_118px_112px_132px_118px_44px] items-center gap-3 px-5 py-3.5 transition-colors hover:bg-secondary/35"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary/50 text-muted-foreground transition-colors group-hover:border-primary/20 group-hover:bg-accent group-hover:text-accent-foreground">
                        <ReportTypeGlyph type={project.config.reportType} />
                      </span>
                      <div className="min-w-0">
                        <Link
                          to={destination}
                          className="block truncate text-[13.5px] font-semibold tracking-[-0.005em] text-foreground outline-none transition-colors hover:text-primary focus-visible:text-primary"
                        >
                          {project.title}
                        </Link>
                        <p className="mt-0.5 truncate text-[11.5px] text-muted-foreground">
                          {REPORT_TYPE_LABELS[project.config.reportType]} report
                          <span className="mx-1.5 text-border">·</span>
                          {DEPTH_LABELS[project.config.depth]}
                          {project.status === 'in_progress' && (
                            <>
                              <span className="mx-1.5 text-border">·</span>
                              <span className="text-info">{Math.round(project.progress)}% complete</span>
                            </>
                          )}
                        </p>
                      </div>
                    </div>
                    <span className="text-[12.5px] tabular-nums text-muted-foreground">
                      {formatDate(project.createdAt)}
                    </span>
                    <span className="text-[12.5px] tabular-nums text-muted-foreground">
                      <span className="font-medium text-foreground">{formatNumber(sources)}</span>{' '}
                      {project.status === 'in_progress' ? 'found' : 'accepted'}
                    </span>
                    <span>
                      <StatusBadge status={project.status} />
                    </span>
                    <span>
                      <ReportAvailability project={project} />
                    </span>
                    <Link
                      to={destination}
                      aria-label={`Open ${project.title}`}
                      className="flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-all hover:bg-card hover:text-foreground hover:shadow-soft group-hover:text-foreground"
                    >
                      <ArrowUpRight className="h-4 w-4" />
                    </Link>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="space-y-3 md:hidden">
            {recent.map((project) => {
              const destination = getProjectDestination(project);
              const sources = project.status === 'in_progress' ? project.metrics.sourcesDiscovered : project.metrics.sourcesAccepted;
              return (
                <Link
                  key={project.id}
                  to={destination}
                  className="surface-card block p-4 transition-colors hover:border-primary/35"
                >
                  <div className="flex items-start gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary/50 text-muted-foreground">
                      <ReportTypeGlyph type={project.config.reportType} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[14px] font-semibold leading-snug tracking-[-0.01em] text-foreground">{project.title}</p>
                      <p className="mt-1 text-[12px] text-muted-foreground">
                        {formatDate(project.createdAt)} · {REPORT_TYPE_LABELS[project.config.reportType]} report
                      </p>
                    </div>
                    <ArrowUpRight className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                  </div>
                  <div className="mt-3.5 flex flex-wrap items-center gap-2 border-t border-border/70 pt-3.5">
                    <StatusBadge status={project.status} />
                    <ReportAvailability project={project} />
                    <span className={cn('ml-auto text-[11.5px] tabular-nums text-muted-foreground')}>
                      {formatNumber(sources)} sources
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
