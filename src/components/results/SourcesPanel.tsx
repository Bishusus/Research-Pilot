import { CalendarDays, ExternalLink, Globe2, ShieldCheck } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { cn, formatDate, formatNumber } from '@/lib/utils';
import type { Source } from '@/types';

interface SourcesPanelProps {
  sources: Source[];
  discovered: number;
  accepted: number;
  onViewSource: (source: Source, citationNumber: number) => void;
}

export function SourcesPanel({ sources, discovered, accepted, onViewSource }: SourcesPanelProps) {
  return (
    <aside className="surface-card overflow-hidden xl:sticky xl:top-6" aria-labelledby="sources-heading">
      <div className="border-b border-border px-5 py-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Globe2 className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
            <h2 id="sources-heading" className="text-[14px] font-semibold tracking-[-0.01em] text-foreground">
              Sources
            </h2>
          </div>
          <span className="rounded-full border border-border bg-secondary/50 px-2 py-0.5 text-[10.5px] font-medium tabular-nums text-muted-foreground">
            {sources.length} shown
          </span>
        </div>
        <p className="mt-1.5 text-[12px] leading-relaxed text-muted-foreground">
          Key sources behind these findings.{' '}
          <span className="text-foreground/75">
            {formatNumber(accepted)} of {formatNumber(discovered)} discovered sources were accepted.
          </span>
        </p>
      </div>

      {sources.length === 0 ? (
        <p className="px-5 py-8 text-center text-[13px] text-muted-foreground">No sources were attached to this project.</p>
      ) : (
        <div className="scrollbar-thin divide-y divide-border/80 xl:max-h-[calc(100vh-12.5rem)] xl:overflow-y-auto">
          {sources.map((source, index) => {
            const levelBars = Math.max(1, Math.round(source.relevance / 20));
            return (
              <article key={source.id} className="group p-4 transition-colors hover:bg-secondary/25">
                <div className="flex items-center justify-between gap-3">
                  <span className="flex min-w-0 items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md border border-border bg-secondary/60 text-[9.5px] font-semibold uppercase text-muted-foreground">
                      {source.domain.charAt(0)}
                    </span>
                    <span className="truncate">{source.domain}</span>
                  </span>
                  <span
                    className="flex shrink-0 items-center gap-1.5"
                    title={`Relevance score: ${source.relevance}%`}
                    aria-label={`Relevance ${source.relevance}%`}
                  >
                    <span className="text-[10.5px] font-medium tabular-nums text-muted-foreground">{source.relevance}%</span>
                    <span className="flex items-end gap-[2px]" aria-hidden="true">
                      {[0, 1, 2, 3, 4].map((level) => (
                        <span
                          key={level}
                          className={cn(
                            'w-[3px] rounded-full transition-colors',
                            level < levelBars ? 'bg-primary' : 'bg-border',
                            level === 0 && 'h-1.5',
                            level === 1 && 'h-2',
                            level === 2 && 'h-2.5',
                            level === 3 && 'h-3',
                            level === 4 && 'h-3.5',
                          )}
                        />
                      ))}
                    </span>
                  </span>
                </div>

                <button
                  type="button"
                  onClick={() => onViewSource(source, index + 1)}
                  className="mt-2 block text-left text-[13px] font-medium leading-snug tracking-[-0.005em] text-foreground transition-colors hover:text-primary"
                >
                  <span className="line-clamp-2">{source.title}</span>
                </button>
                <p className="mt-1.5 line-clamp-2 text-[11.5px] leading-relaxed text-muted-foreground">{source.snippet}</p>

                {source.verificationStatus && (
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <Badge
                      variant={
                        source.verificationStatus === 'verified'
                          ? 'success'
                          : source.verificationStatus === 'partially_verified'
                            ? 'warning'
                            : 'outline'
                      }
                    >
                      <ShieldCheck className="h-3 w-3" />
                      {source.verificationStatus === 'verified'
                        ? 'Verified page'
                        : source.verificationStatus === 'partially_verified'
                          ? 'Partially verified'
                          : 'Unverified'}
                    </Badge>
                    {source.verification?.verifiedPublisher && (
                      <span className="truncate text-[10.5px] text-muted-foreground">{source.verification.verifiedPublisher}</span>
                    )}
                  </div>
                )}

                <div className="mt-2.5 flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] tabular-nums text-muted-foreground">
                    <CalendarDays className="h-3 w-3" strokeWidth={1.8} />
                    {formatDate(source.publishedAt, { month: 'short', day: 'numeric', year: 'numeric' })}
                  </span>
                  <button
                    type="button"
                    onClick={() => onViewSource(source, index + 1)}
                    className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[11.5px] font-medium text-primary transition-colors hover:bg-accent"
                  >
                    View source
                    <ExternalLink className="h-3 w-3" />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <div className="flex items-start gap-2 border-t border-border bg-secondary/25 px-5 py-3">
        <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground" strokeWidth={1.8} />
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          Sources are auto-screened by relevance, recency, domain authority and content quality. Scores are screening signals, not verified ratings.
        </p>
      </div>
    </aside>
  );
}
