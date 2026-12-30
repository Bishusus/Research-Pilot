import { AlertTriangle, CheckCircle2, FileSearch, HelpCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { CoverageStatus, EvidenceItem, ResearchCoverage, ResearchQuestion, Source } from '@/types';

interface EvidencePanelProps {
  evidence: EvidenceItem[];
  coverage: ResearchCoverage[];
  questions: ResearchQuestion[];
  sources: Source[];
  onViewSource: (source: Source, citationNumber: number) => void;
}

const COVERAGE_META: Record<CoverageStatus, { label: string; variant: 'success' | 'warning' | 'outline' | 'accent' }> = {
  fully_supported: { label: 'Fully supported', variant: 'success' },
  partially_supported: { label: 'Partially supported', variant: 'warning' },
  conflicting_evidence: { label: 'Conflicting evidence', variant: 'accent' },
  insufficient_evidence: { label: 'Insufficient evidence', variant: 'outline' },
};

const STRENGTH_META: Record<string, { label: string; variant: 'success' | 'warning' | 'outline' | 'accent' }> = {
  strong: { label: 'Strong evidence', variant: 'success' },
  moderate: { label: 'Moderate evidence', variant: 'accent' },
  weak: { label: 'Weak evidence', variant: 'outline' },
  conflicting: { label: 'Conflicting evidence', variant: 'warning' },
  insufficient: { label: 'Insufficient evidence', variant: 'outline' },
};

const EVIDENCE_TYPE_LABELS: Record<EvidenceItem['evidenceType'], string> = {
  statistical: 'Statistical',
  qualitative: 'Qualitative',
  comparative: 'Comparative',
  historical: 'Historical',
  expert_opinion: 'Expert opinion',
  research_conclusion: 'Research conclusion',
};

export function CoverageSummary({ coverage, questions }: { coverage: ResearchCoverage[]; questions: ResearchQuestion[] }) {
  if (coverage.length === 0) return null;
  const byId = new Map(coverage.map((row) => [row.questionId, row]));
  return (
    <section className="surface-card p-5 sm:p-6" aria-labelledby="coverage-heading">
      <div className="flex items-center gap-2.5">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
          <FileSearch className="h-4 w-4" strokeWidth={1.9} />
        </span>
        <div>
          <h2 id="coverage-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
            Research question coverage
          </h2>
          <p className="text-[12px] text-muted-foreground">How much verified evidence supports each approved question.</p>
        </div>
      </div>
      <div className="mt-4 space-y-2.5">
        {questions.map((question, index) => {
          const row = byId.get(question.id);
          const status = row?.status ?? question.coverageStatus;
          if (!status) return null;
          const meta = COVERAGE_META[status];
          return (
            <div key={question.id} className="rounded-xl border border-border bg-background/45 p-3.5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="text-[12.5px] font-medium leading-snug text-foreground">
                  {index + 1}. {question.text}
                </p>
                <Badge variant={meta.variant} className="shrink-0">
                  {meta.label}
                </Badge>
              </div>
              {row && row.missingInformation.length > 0 && (
                <p className="mt-2 flex items-start gap-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                  <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                  {row.missingInformation.join(' ')}
                </p>
              )}
              {row?.evidenceStrength && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <Badge variant={STRENGTH_META[row.evidenceStrength]?.variant ?? 'outline'}>
                    {STRENGTH_META[row.evidenceStrength]?.label ?? row.evidenceStrength}
                  </Badge>
                  {row.independence && (
                    <span className="text-[11px] text-muted-foreground">
                      {row.independence.uniqueSources ?? 0} unique source(s) from{' '}
                      {row.independence.uniqueDomains ?? 0} publisher(s) · {row.independence.evidenceItems ?? 0} item(s)
                    </span>
                  )}
                </div>
              )}
              {row && row.additionalSearches > 0 && (
                <p className="mt-1.5 text-[11px] text-muted-foreground">
                  Additional searches performed: {row.additionalSearches}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function EvidencePanel({ evidence, coverage, questions, sources, onViewSource }: EvidencePanelProps) {
  if (evidence.length === 0 && coverage.length === 0) return null;
  const questionById = new Map(questions.map((question) => [question.id, question.text]));
  const sourceNumber = new Map(sources.map((source, index) => [source.id, index + 1]));
  return (
    <>
      <CoverageSummary coverage={coverage} questions={questions} />
      {evidence.length > 0 && (
        <section className="surface-card p-5 sm:p-6" aria-labelledby="evidence-heading">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                <CheckCircle2 className="h-4 w-4" strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="evidence-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                  Extracted evidence
                </h2>
                <p className="text-[12px] text-muted-foreground">
                  Claims with verbatim passages, linked to their question and source.
                </p>
              </div>
            </div>
            <Badge variant="secondary">{evidence.length} grounded items</Badge>
          </div>
          <div className="scrollbar-thin mt-4 max-h-[32rem] space-y-3 overflow-y-auto pr-1">
            {evidence.map((item) => {
              const sourceIndex = sources.findIndex((source) => source.id === item.sourceId);
              const number = sourceNumber.get(item.sourceId);
              const source = sourceIndex >= 0 ? sources[sourceIndex] : undefined;
              return (
                <article key={item.evidenceId} className="rounded-xl border border-border bg-background/45 p-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={item.evidenceType === 'statistical' ? 'accent' : 'secondary'}>
                      {EVIDENCE_TYPE_LABELS[item.evidenceType] ?? item.evidenceType}
                    </Badge>
                    <Badge variant={item.confidence === 'high' ? 'success' : item.confidence === 'low' ? 'outline' : 'warning'} className="capitalize">
                      {item.confidence} confidence
                    </Badge>
                    {item.researchQuestionId && (
                      <span className="text-[10.5px] text-muted-foreground">
                        {questionById.get(item.researchQuestionId)?.slice(0, 90) ?? 'Linked research question'}
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-[13px] font-medium leading-snug text-foreground">{item.claim}</p>
                  <blockquote className="mt-2 border-l-2 border-primary/30 pl-3 text-[11.5px] leading-relaxed text-muted-foreground">
                    “{item.supportingText}”
                  </blockquote>
                  {item.evidenceType === 'statistical' && (
                    <p className="mt-2 text-[11px] text-muted-foreground">
                      Value: {item.numericalValue ?? 'not stated'} {item.unit ?? ''} · Population/sample:{' '}
                      {item.populationOrSample ?? 'not stated'}
                    </p>
                  )}
                  {(item.sampleSize || item.comparisonGroup || item.methodology || item.sourceLocation) && (
                    <dl className="mt-2 grid gap-x-4 gap-y-1 text-[11px] text-muted-foreground sm:grid-cols-2">
                      {item.sampleSize && (
                        <div>
                          <dt className="inline font-medium text-foreground/80">Sample size: </dt>
                          <dd className="inline">{item.sampleSize}</dd>
                        </div>
                      )}
                      {item.comparisonGroup && (
                        <div>
                          <dt className="inline font-medium text-foreground/80">Comparison group: </dt>
                          <dd className="inline">{item.comparisonGroup}</dd>
                        </div>
                      )}
                      {item.methodology && (
                        <div className="sm:col-span-2">
                          <dt className="inline font-medium text-foreground/80">Methodology: </dt>
                          <dd className="inline">{item.methodology}</dd>
                        </div>
                      )}
                      {item.sourceLocation && (
                        <div>
                          <dt className="inline font-medium text-foreground/80">Location: </dt>
                          <dd className="inline">{item.sourceLocation}</dd>
                        </div>
                      )}
                    </dl>
                  )}
                  {item.limitations && (
                    <p className="mt-1.5 flex items-start gap-1.5 text-[11px] leading-relaxed text-muted-foreground">
                      <HelpCircle className="mt-0.5 h-3 w-3 shrink-0" />
                      {item.limitations}
                    </p>
                  )}
                  {source && number !== undefined && (
                    <button
                      type="button"
                      onClick={() => onViewSource(source, number)}
                      className="mt-2.5 rounded border border-primary/25 bg-card px-1.5 py-0.5 text-[10.5px] font-semibold text-primary transition-colors hover:bg-accent"
                    >
                      Source [{number}] · {source.domain}
                    </button>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      )}
    </>
  );
}

export { COVERAGE_META };
