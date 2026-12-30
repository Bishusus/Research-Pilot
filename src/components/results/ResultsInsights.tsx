import { BarChart3, HelpCircle, Lightbulb, Scale, ScanSearch, Telescope } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import type { ConfidenceLevel, ResearchQuestion, ResearchResult, Source } from '@/types';

interface ResultsInsightsProps {
  result: ResearchResult;
  sources: Source[];
  questions?: ResearchQuestion[];
  onViewSource: (source: Source, citationNumber: number) => void;
}

const CONFIDENCE_VARIANT: Record<ConfidenceLevel, 'success' | 'warning' | 'outline'> = {
  high: 'success',
  medium: 'warning',
  low: 'outline',
};

const COVERAGE_META: Record<string, { label: string; variant: 'success' | 'warning' | 'outline' | 'accent' }> = {
  fully_supported: { label: 'Fully supported', variant: 'success' },
  partially_supported: { label: 'Partially supported', variant: 'warning' },
  conflicting_evidence: { label: 'Conflicting evidence', variant: 'accent' },
  insufficient_evidence: { label: 'Insufficient evidence', variant: 'outline' },
};

export function ResultsInsights({ result, sources, questions, onViewSource }: ResultsInsightsProps) {
  const questionFindings = result.questionFindings ?? [];

  return (
    <>
      {questionFindings.length > 0 && (
        <section className="surface-card p-5 sm:p-6" aria-labelledby="question-findings-heading">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                <HelpCircle className="h-4 w-4" strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="question-findings-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                  Answers to research questions
                </h2>
                <p className="text-[12px] text-muted-foreground">What the screened evidence says about each approved question.</p>
              </div>
            </div>
            <Badge variant="secondary">{questionFindings.filter((item) => item.answered).length} answered</Badge>
          </div>

          <div className="mt-5 space-y-3">
            {questionFindings.map((finding, index) => {
              const question = questions?.find((item) => item.id === finding.questionId);
              return (
                <article key={finding.questionId} className="rounded-xl border border-border bg-background/45 p-4">
                  <div className="flex items-start gap-3">
                    <span className="mt-0.5 flex h-5 min-w-5 shrink-0 items-center justify-center rounded-md bg-accent px-1 text-[10px] font-semibold tabular-nums text-accent-foreground">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <h3 className="text-[13px] font-semibold leading-snug tracking-[-0.005em] text-foreground">
                          {question?.text ?? `Research question ${index + 1}`}
                        </h3>
                        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                          {(() => {
                            const coverageStatus = finding.coverageStatus ?? question?.coverageStatus ?? null;
                            const meta = coverageStatus ? COVERAGE_META[coverageStatus] : undefined;
                            return meta ? <Badge variant={meta.variant}>{meta.label}</Badge> : null;
                          })()}
                          {!finding.answered && <Badge variant="outline">Not answered</Badge>}
                          {finding.confidence && (
                            <Badge variant={CONFIDENCE_VARIANT[finding.confidence]} className="capitalize">
                              {finding.confidence} confidence
                            </Badge>
                          )}
                        </div>
                      </div>
                      <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">
                        {finding.findings?.trim()
                          ? finding.findings
                          : 'No answer was extracted for this question from the screened sources.'}
                      </p>
                      {finding.limitations && (
                        <p className="mt-2 text-[11.5px] leading-relaxed text-muted-foreground">
                          <span className="font-medium text-foreground/75">Limitations:</span> {finding.limitations}
                        </p>
                      )}
                      {finding.supportingSourceIds.length > 0 && (
                        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                          <span className="mr-0.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                            Supporting sources
                          </span>
                          {finding.supportingSourceIds.map((sourceId) => {
                            const sourceIndex = sources.findIndex((source) => source.id === sourceId);
                            if (sourceIndex < 0) return null;
                            return (
                              <button
                                key={sourceId}
                                type="button"
                                onClick={() => onViewSource(sources[sourceIndex], sourceIndex + 1)}
                                title={`View source: ${sources[sourceIndex].domain}`}
                                className="rounded border border-primary/25 bg-card px-1.5 py-0.5 text-[10.5px] font-semibold text-primary transition-colors hover:bg-accent"
                              >
                                [{sourceIndex + 1}]
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}

      {(result.findings?.length ?? 0) > 0 && (
        <section className="surface-card p-5 sm:p-6" aria-labelledby="findings-heading">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                <Telescope className="h-4 w-4" strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="findings-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                  Evidence-backed findings
                </h2>
                <p className="text-[12px] text-muted-foreground">Findings mapped to extracted evidence and supporting sources.</p>
              </div>
            </div>
            <Badge variant="secondary">{result.findings?.length} findings</Badge>
          </div>
          <div className="mt-5 space-y-3">
            {(result.findings ?? []).map((finding, index) => (
              <article key={finding.findingId} className="rounded-xl border border-border bg-background/45 p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-5 min-w-5 items-center justify-center rounded-md bg-accent px-1 text-[10px] font-semibold tabular-nums text-accent-foreground">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                    <h3 className="text-[13.5px] font-semibold leading-snug tracking-[-0.01em] text-foreground">{finding.title}</h3>
                  </div>
                  {finding.confidence && (
                    <Badge variant={CONFIDENCE_VARIANT[finding.confidence]} className="capitalize">
                      {finding.confidence} confidence
                    </Badge>
                  )}
                </div>
                <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">{finding.explanation}</p>
                {finding.limitations && (
                  <p className="mt-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                    <span className="font-medium text-foreground/75">Limitations:</span> {finding.limitations}
                  </p>
                )}
                {finding.sourceIds.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                    <span className="mr-0.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">Sources</span>
                    {finding.sourceIds.map((sourceId) => {
                      const sourceIndex = sources.findIndex((source) => source.id === sourceId);
                      if (sourceIndex < 0) return null;
                      return (
                        <button
                          key={sourceId}
                          type="button"
                          onClick={() => onViewSource(sources[sourceIndex], sourceIndex + 1)}
                          className="rounded border border-primary/25 bg-card px-1.5 py-0.5 text-[10.5px] font-semibold text-primary transition-colors hover:bg-accent"
                        >
                          [{sourceIndex + 1}] {sources[sourceIndex].domain}
                        </button>
                      );
                    })}
                  </div>
                )}
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="surface-card p-5 sm:p-6" aria-labelledby="discoveries-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
              <Telescope className="h-4 w-4" strokeWidth={1.9} />
            </span>
            <div>
              <h2 id="discoveries-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                Key discoveries
              </h2>
              <p className="text-[12px] text-muted-foreground">The strongest patterns across the evidence base.</p>
            </div>
          </div>
          <Badge variant="secondary">{result.keyDiscoveries.length} findings</Badge>
        </div>

        {result.keyDiscoveries.length === 0 ? (
          <p className="mt-5 text-sm text-muted-foreground">No key discoveries were recorded for this project.</p>
        ) : (
          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {result.keyDiscoveries.map((discovery, index) => (
              <article
                key={discovery.title}
                className="rounded-xl border border-border bg-background/45 p-4 transition-all duration-150 hover:border-primary/25 hover:bg-secondary/25"
              >
                                  <div className="flex items-center gap-2">
                  <span className="flex h-5 min-w-5 items-center justify-center rounded-md bg-accent px-1 text-[10px] font-semibold tabular-nums text-accent-foreground">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <span className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
                    Discovery {index + 1}
                  </span>
                  {discovery.confidence && (
                    <Badge variant={CONFIDENCE_VARIANT[discovery.confidence]} className="ml-auto capitalize">
                      {discovery.confidence}
                    </Badge>
                  )}
                </div>
                <h3 className="mt-2.5 text-[13.5px] font-semibold leading-snug tracking-[-0.01em] text-foreground">
                  {discovery.title}
                </h3>
                <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">{discovery.description}</p>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="surface-card p-5 sm:p-6" aria-labelledby="statistics-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
              <BarChart3 className="h-4 w-4" strokeWidth={1.9} />
            </span>
            <div>
              <h2 id="statistics-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                Important statistics
              </h2>
              <p className="text-[12px] text-muted-foreground">Quantitative anchors drawn from the reviewed sources.</p>
            </div>
          </div>
          <Badge variant="outline">Reviewed evidence</Badge>
        </div>

        {result.statistics.length === 0 ? (
          <p className="mt-5 text-sm text-muted-foreground">No headline statistics were extracted.</p>
        ) : (
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {result.statistics.map((stat) => (
              <div key={stat.label} className="rounded-xl border border-border bg-background/45 p-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-[24px] font-semibold leading-none tracking-[-0.035em] text-foreground tabular-nums [overflow-wrap:anywhere]">
                    {stat.value}
                  </p>
                  <span className="mt-0.5 h-2 w-2 shrink-0 rounded-full bg-primary/50" />
                </div>
                <p className="mt-2.5 text-[12.5px] font-semibold leading-snug text-foreground/90">{stat.label}</p>
                <p className="mt-1.5 text-[11.5px] leading-relaxed text-muted-foreground">{stat.description}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="surface-card p-5 sm:p-6" aria-labelledby="contradictions-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-warning-soft text-warning">
              <Scale className="h-4 w-4" strokeWidth={1.9} />
            </span>
            <div>
              <h2 id="contradictions-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                Contradictory findings
              </h2>
              <p className="text-[12px] text-muted-foreground">Where credible sources disagree, kept explicit rather than smoothed over.</p>
            </div>
          </div>
          <Badge variant="warning">{result.contradictions.length} tensions</Badge>
        </div>

        {result.contradictions.length === 0 ? (
          <p className="mt-5 text-[13px] text-muted-foreground">No material contradictions were identified across the sources.</p>
        ) : (
          <div className="mt-5 space-y-3">
            {result.contradictions.map((item) => (
              <article key={item.title} className="rounded-xl border border-warning/20 bg-warning-soft/35 p-4">
                <div className="flex items-start gap-3">
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-warning/10 text-warning">
                    <Scale className="h-3.5 w-3.5" strokeWidth={1.9} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <h3 className="text-[13px] font-semibold leading-snug tracking-[-0.005em] text-foreground">{item.title}</h3>
                    <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">{item.description}</p>
                    {item.sourceIds.length > 0 && (
                      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                        <span className="mr-0.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                          Sources
                        </span>
                        {item.sourceIds.map((sourceId) => {
                          const index = sources.findIndex((source) => source.id === sourceId);
                          if (index < 0) return null;
                          return (
                            <button
                              key={sourceId}
                              type="button"
                              onClick={() => onViewSource(sources[index], index + 1)}
                              title={`View source: ${sources[index].domain}`}
                              className="rounded border border-warning/25 bg-card px-1.5 py-0.5 text-[10.5px] font-semibold text-warning transition-colors hover:bg-warning/10"
                            >
                              [{index + 1}]
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="surface-card p-5 sm:p-6" aria-labelledby="gaps-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
              <ScanSearch className="h-4 w-4" strokeWidth={1.9} />
            </span>
            <div>
              <h2 id="gaps-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                Identified research gaps
              </h2>
              <p className="text-[12px] text-muted-foreground">What the current evidence does not yet answer.</p>
            </div>
          </div>
          <Badge variant="accent">{result.gaps.length} opportunities</Badge>
        </div>

        {result.gaps.length === 0 ? (
          <p className="mt-5 text-[13px] text-muted-foreground">No major evidence gaps were identified.</p>
        ) : (
          <div className="mt-5 space-y-3">
            {result.gaps.map((gap, index) => (
              <article key={gap.title} className="rounded-xl border border-border bg-background/45 p-4">
                <div className="flex items-center gap-2">
                  <span className="flex h-5 min-w-5 items-center justify-center rounded-md bg-secondary px-1 text-[10px] font-semibold tabular-nums text-muted-foreground">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <span className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">Evidence gap</span>
                </div>
                <h3 className="mt-2 text-[13px] font-semibold leading-snug tracking-[-0.005em] text-foreground">{gap.title}</h3>
                <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">{gap.description}</p>
                <div className={cn('mt-3 flex items-start gap-2 rounded-lg border border-primary/15 bg-accent/50 px-3 py-2.5')}>
                  <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" strokeWidth={1.9} />
                  <p className="text-[11.5px] leading-relaxed text-accent-foreground">
                    <span className="font-semibold">Research opportunity:</span> {gap.opportunity}
                  </p>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
