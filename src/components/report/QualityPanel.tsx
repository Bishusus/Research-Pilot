import { AlertCircle, CheckCircle2, ChevronDown, Gauge, Lightbulb } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { DimensionDetail, Report, ReportEvaluation } from '@/types';

const DIMENSION_ROWS: { key: keyof ReportEvaluation; detailKey: string; label: string }[] = [
  { key: 'relevanceScore', detailKey: 'topic_relevance', label: 'Topic relevance' },
  { key: 'coverageScore', detailKey: 'research_coverage', label: 'Research coverage' },
  { key: 'evidenceScore', detailKey: 'evidence_quality', label: 'Evidence quality' },
  { key: 'citationScore', detailKey: 'citation_accuracy', label: 'Citation accuracy' },
  { key: 'analyticalDepthScore', detailKey: 'analytical_depth', label: 'Analytical depth' },
  { key: 'statisticalReliabilityScore', detailKey: 'statistical_reliability', label: 'Statistical reliability' },
  { key: 'sourceQualityScore', detailKey: 'source_quality', label: 'Source quality' },
  { key: 'methodologicalTransparencyScore', detailKey: 'methodological_transparency', label: 'Methodological transparency' },
  { key: 'consistencyScore', detailKey: 'consistency', label: 'Consistency' },
  { key: 'completenessScore', detailKey: 'completeness', label: 'Completeness' },
  { key: 'writingQualityScore', detailKey: 'writing_quality', label: 'Writing quality' },
];

const SEVERITY_STYLES = {
  critical: 'border-destructive/30 bg-destructive/5 text-destructive',
  major: 'border-amber-500/30 bg-amber-500/5 text-amber-700 dark:text-amber-400',
  minor: 'border-border bg-secondary/40 text-muted-foreground',
} as const;

function barClass(value: number) {
  return value >= 75 ? 'bg-primary' : value >= 50 ? 'bg-amber-500' : 'bg-destructive';
}

function detailsFor(evaluation: ReportEvaluation, detailKey: string): DimensionDetail | undefined {
  return evaluation.dimensionDetails?.find((item) => item.key === detailKey);
}

export function QualityPanel({ report }: { report: Report }) {
  const evaluation = report.evaluation;
  if (!evaluation) return null;
  const score = Math.max(0, Math.min(100, Math.round(evaluation.overallScore)));
  const history = report.evaluationHistory?.length ? report.evaluationHistory : [evaluation];
  const findings = evaluation.findings ?? {};
  const critical = findings.critical?.length ? findings.critical : evaluation.criticalFailures;
  const major = findings.major ?? [];
  const minor = findings.minor ?? [];
  const strengths = evaluation.strengths ?? [];
  const weaknesses = evaluation.weaknesses?.length ? evaluation.weaknesses : evaluation.identifiedIssues;
  const priorities = evaluation.revisionPriority ?? [];
  const checks = evaluation.deterministicChecks as Record<string, unknown>;
  const dimensionsChecked = typeof checks?.reference_count === 'number' ? checks.reference_count : null;

  return (
    <section className="print-hidden mt-7 overflow-hidden rounded-xl border border-border bg-secondary/25" aria-labelledby="quality-heading">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-4 py-3.5 sm:px-5">
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
            <Gauge className="h-3.5 w-3.5" strokeWidth={1.9} />
          </span>
          <div>
            <h2 id="quality-heading" className="text-[13.5px] font-semibold tracking-[-0.01em] text-foreground">
              Report quality evaluation
            </h2>
            <p className="mt-0.5 text-[11.5px] leading-relaxed text-muted-foreground">
              Deterministic checks plus an LLM review. Scores are assessments, not proof of factual correctness.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant={evaluation.passed ? 'success' : 'warning'}>
            {evaluation.passed ? <CheckCircle2 className="h-3 w-3" /> : <AlertCircle className="h-3 w-3" />}
            {evaluation.passed ? 'Passed' : 'Issues documented'}
          </Badge>
          <Badge variant="secondary">Overall {score}/100</Badge>
          {dimensionsChecked !== null && (
            <Badge variant="outline">{dimensionsChecked} cited reference{dimensionsChecked === 1 ? '' : 's'} checked</Badge>
          )}
          <Badge variant="outline">
            {(report.revisionCount ?? 0) > 0
              ? `${report.revisionCount} revision${report.revisionCount === 1 ? '' : 's'}`
              : 'First draft accepted'}
          </Badge>
        </div>
      </div>

      <div className="grid gap-4 px-4 py-4 sm:px-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="space-y-2">
          {DIMENSION_ROWS.map(({ key, detailKey, label }) => {
            const value = Number(evaluation[key] ?? 0);
            const detail = detailsFor(evaluation, detailKey);
            return (
              <details key={key} className="group rounded-lg border border-transparent open:border-border open:bg-background/50">
                <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg px-1.5 py-1.5 [&::-webkit-details-marker]:hidden">
                  <span className="min-w-0 flex-1 text-[11.5px] text-muted-foreground">{label}</span>
                  <span className="w-[5.5rem] shrink-0">
                    <span className="block h-1.5 overflow-hidden rounded-full bg-secondary">
                      <span
                        className={`block h-full rounded-full ${barClass(value)}`}
                        style={{ width: `${Math.max(2, Math.min(100, value))}%` }}
                      />
                    </span>
                  </span>
                  <span className="w-8 shrink-0 text-right text-[11.5px] font-medium tabular-nums text-foreground">
                    {Math.round(value)}
                  </span>
                  <ChevronDown className="h-3 w-3 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
                </summary>
                <div className="space-y-1.5 px-2 pb-2.5 pt-0.5 text-[11.5px] leading-relaxed text-muted-foreground">
                  {detail?.explanation && <p className="text-foreground/80">{detail.explanation}</p>}
                  {detail?.problems && detail.problems.length > 0 && (
                    <div>
                      <p className="font-semibold text-foreground/70">Problems identified</p>
                      <ul className="mt-0.5 list-disc space-y-0.5 pl-4">
                        {detail.problems.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {detail?.examples && detail.examples.length > 0 && (
                    <div>
                      <p className="font-semibold text-foreground/70">Examples from the report</p>
                      <ul className="mt-0.5 list-disc space-y-0.5 pl-4">
                        {detail.examples.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {detail?.recommendations && detail.recommendations.length > 0 && (
                    <div>
                      <p className="font-semibold text-foreground/70">Recommended improvement</p>
                      <ul className="mt-0.5 list-disc space-y-0.5 pl-4">
                        {detail.recommendations.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {!detail && <p>No extra detail was recorded for this dimension.</p>}
                </div>
              </details>
            );
          })}
        </div>

        <div className="space-y-3.5">
          {strengths.length > 0 && (
            <div>
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-emerald-700 dark:text-emerald-400">
                <CheckCircle2 className="h-3 w-3" /> Strengths
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
                {strengths.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {(["critical", "major", "minor"] as const).map((severity) => {
            const items = severity === 'critical' ? critical : severity === 'major' ? major : minor;
            if (!items.length) return null;
            return (
              <div key={severity}>
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                  {severity} issues ({items.length})
                </p>
                <ul className="mt-1.5 space-y-1.5">
                  {items.map((item) => (
                    <li
                      key={`${severity}-${item}`}
                      className={`rounded-md border px-2.5 py-1.5 text-[12px] leading-relaxed ${SEVERITY_STYLES[severity]}`}
                    >
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}

          {priorities.length > 0 && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Revision priority
              </p>
              <ol className="mt-1.5 space-y-2">
                {priorities.slice(0, 6).map((action) => (
                  <li key={`${action.priority}-${action.issue}`} className="rounded-md border border-border bg-background/50 px-2.5 py-2 text-[12px] leading-relaxed">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold tabular-nums text-foreground">#{action.priority}</span>
                      <Badge variant="outline" className="capitalize">{action.severity}</Badge>
                      {action.affectedSections.map((section) => (
                        <span key={section} className="text-[10.5px] text-muted-foreground">{section}</span>
                      ))}
                    </div>
                    <p className="mt-1 text-muted-foreground">{action.issue}</p>
                    <p className="mt-0.5 text-foreground/80">{action.recommendedChange}</p>
                  </li>
                ))}
              </ol>
            </div>
          )}

          {weaknesses.length > 0 && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Weaknesses
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
                {weaknesses.slice(0, 8).map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {evaluation.improvementSuggestions.length > 0 && (
            <div>
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                <Lightbulb className="h-3 w-3" /> Improvement suggestions
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
                {evaluation.improvementSuggestions.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {history.length > 1 && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Revision history
              </p>
              <ul className="mt-1.5 space-y-1.5">
                {history.map((item) => (
                  <li key={`${item.attempt}-${item.createdAt ?? ''}`} className="flex items-center justify-between gap-2 rounded-md border border-border bg-background/40 px-2.5 py-1.5 text-[11.5px]">
                    <span className="text-muted-foreground">Attempt {item.attempt}</span>
                    <span className="text-muted-foreground">
                      {item.passed ? 'Passed' : 'Issues'} · {Math.round(item.overallScore)}/100
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
      <p className="border-t border-border px-4 py-2.5 text-[10.5px] leading-relaxed text-muted-foreground sm:px-5">
        {evaluation.disclaimer || 'Automated quality assessment; not proof of factual correctness.'}
      </p>
    </section>
  );
}
