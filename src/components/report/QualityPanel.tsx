import { AlertCircle, CheckCircle2, Gauge, Lightbulb } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { Report } from '@/types';

const DIMENSIONS: { key: keyof NonNullable<Report['evaluation']>; label: string }[] = [
  { key: 'relevanceScore', label: 'Topic relevance' },
  { key: 'coverageScore', label: 'Research coverage' },
  { key: 'evidenceScore', label: 'Evidence quality' },
  { key: 'citationScore', label: 'Citation accuracy' },
  { key: 'analyticalDepthScore', label: 'Analytical depth' },
  { key: 'consistencyScore', label: 'Consistency' },
  { key: 'writingQualityScore', label: 'Writing quality' },
  { key: 'statisticalReliabilityScore', label: 'Statistical reliability' },
  { key: 'completenessScore', label: 'Completeness' },
  { key: 'sourceQualityScore', label: 'Source quality' },
  { key: 'methodologicalTransparencyScore', label: 'Methodological transparency' },
];

export function QualityPanel({ report }: { report: Report }) {
  const evaluation = report.evaluation;
  if (!evaluation) return null;
  const score = Math.max(0, Math.min(100, Math.round(evaluation.overallScore)));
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
              Automated checks and an LLM review. Scores are assessments, not proof of factual correctness.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant={evaluation.passed ? 'success' : 'warning'}>
            {evaluation.passed ? <CheckCircle2 className="h-3 w-3" /> : <AlertCircle className="h-3 w-3" />}
            {evaluation.passed ? 'Passed' : 'Issues documented'}
          </Badge>
          <Badge variant="secondary">Overall {score}/100</Badge>
          <Badge variant="outline">
            {(report.revisionCount ?? 0) > 0
              ? `${report.revisionCount} revision${report.revisionCount === 1 ? '' : 's'}`
              : 'First draft accepted'}
          </Badge>
        </div>
      </div>

      <div className="grid gap-4 px-4 py-4 sm:px-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          {DIMENSIONS.map(({ key, label }) => {
            const value = Number(evaluation[key] ?? 0);
            return (
              <div key={key}>
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="text-muted-foreground">{label}</span>
                  <span className="font-medium tabular-nums text-foreground">{Math.round(value)}</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-secondary">
                  <div
                    className={value >= 75 ? 'h-full rounded-full bg-primary' : value >= 50 ? 'h-full rounded-full bg-amber-500' : 'h-full rounded-full bg-destructive'}
                    style={{ width: `${Math.max(2, Math.min(100, value))}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        <div className="space-y-3">
          {evaluation.criticalFailures.length > 0 && (
            <div>
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-destructive">
                <AlertCircle className="h-3 w-3" /> Critical failures
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
                {evaluation.criticalFailures.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}
          {evaluation.identifiedIssues.length > 0 && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Identified issues
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
                {evaluation.identifiedIssues.map((item) => (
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
          {evaluation.identifiedIssues.length === 0 && evaluation.improvementSuggestions.length === 0 && (
            <p className="text-[12px] leading-relaxed text-muted-foreground">
              No critical issues were found. Citation ranges, structure and numerical traceability passed programmatic checks.
            </p>
          )}
        </div>
      </div>
      <p className="border-t border-border px-4 py-2.5 text-[10.5px] leading-relaxed text-muted-foreground sm:px-5">
        {evaluation.disclaimer || 'Automated quality assessment; not proof of factual correctness.'}
      </p>
    </section>
  );
}
