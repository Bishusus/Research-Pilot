import { ArrowUpRight, CalendarDays, CheckCircle2, Globe, ShieldCheck, UserRound } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { SOURCE_TYPE_LABELS } from '@/lib/constants';
import { formatDate } from '@/lib/utils';
import type { Source, SourceCriteria } from '@/types';

const SOURCE_CLASS_LABELS: Record<string, string> = {
  academic_research: 'Academic research',
  institutional_publication: 'Institutional publication',
  industry_report: 'Industry report',
  news_article: 'News article',
  opinion_piece: 'Opinion piece or personal blog',
  other: 'Other source',
};

const CRITERIA_ROWS: { key: keyof SourceCriteria; label: string }[] = [
  { key: 'relevance', label: 'Relevance' },
  { key: 'recency', label: 'Recency' },
  { key: 'methodologicalTransparency', label: 'Methodological transparency' },
  { key: 'authorityExpertise', label: 'Authority & expertise' },
  { key: 'independence', label: 'Independence' },
  { key: 'evidenceQuality', label: 'Evidence quality' },
  { key: 'conflictOfInterest', label: 'Conflicts of interest' },
];

function verifiedLabel(value: string | null | undefined): string {
  return value && value.trim() ? value : 'Not available';
}

interface SourceDialogProps {
  source: Source | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  citationNumber?: number;
}

export function SourceDialog({ source, open, onOpenChange, citationNumber }: SourceDialogProps) {
  if (!source) return null;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            {citationNumber !== undefined && <Badge variant="accent">Citation {citationNumber}</Badge>}
            <Badge variant="secondary">{SOURCE_TYPE_LABELS[source.type]}</Badge>
            {source.sourceClass && (
              <Badge variant="outline">{SOURCE_CLASS_LABELS[source.sourceClass] ?? source.sourceClass}</Badge>
            )}
            {source.accepted && (
              <Badge variant="success">
                <CheckCircle2 className="h-3 w-3" />
                Accepted source
              </Badge>
            )}
          </div>
          <DialogTitle className="pr-8 text-[19px] leading-snug">{source.title}</DialogTitle>
          <DialogDescription className="flex flex-wrap items-center gap-x-3 gap-y-1 pt-1">
            <span className="inline-flex items-center gap-1.5">
              <UserRound className="h-3.5 w-3.5" />
              {source.author ?? source.domain}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CalendarDays className="h-3.5 w-3.5" />
              {formatDate(source.publishedAt, { month: 'long', day: 'numeric', year: 'numeric' })}
            </span>
          </DialogDescription>
        </DialogHeader>

        <div className="rounded-lg border border-border bg-secondary/40 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">Key excerpt</p>
          <p className="mt-2 text-sm leading-relaxed text-foreground/90">“{source.snippet}”</p>
        </div>

        {!source.accepted && source.rejectionReasons && source.rejectionReasons.length > 0 && (
          <div className="rounded-lg border border-border p-4">
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
              Why this source was not accepted
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-muted-foreground">
              {source.rejectionReasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
        )}

        {source.verification && (
          <div className="rounded-lg border border-border p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
                <ShieldCheck className="h-3.5 w-3.5" /> Source verification
              </p>
              <Badge
                variant={
                  source.verification.status === 'verified'
                    ? 'success'
                    : source.verification.status === 'partially_verified'
                      ? 'warning'
                      : 'outline'
                }
              >
                {source.verification.status === 'verified'
                  ? 'Verified page content'
                  : source.verification.status === 'partially_verified'
                    ? 'Partially verified'
                    : 'Unverified'}
              </Badge>
            </div>
            <dl className="mt-3 grid gap-2 text-[12px] sm:grid-cols-2">
              <div>
                <dt className="text-muted-foreground">Accessible</dt>
                <dd className="font-medium text-foreground">{source.verification.accessible ? 'Yes' : 'No'}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Readable content</dt>
                <dd className="font-medium text-foreground">
                  {source.verification.contentAvailable ? 'Yes' : 'No verified page content'}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Verified title</dt>
                <dd className="font-medium text-foreground">{verifiedLabel(source.verification.verifiedTitle)}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Author / organization</dt>
                <dd className="font-medium text-foreground">
                  {verifiedLabel(source.verification.verifiedAuthor ?? source.verification.verifiedPublisher)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Publication date</dt>
                <dd className="font-medium text-foreground">
                  {source.verification.verifiedPublishedAt
                    ? formatDate(source.verification.verifiedPublishedAt, { month: 'long', day: 'numeric', year: 'numeric' })
                    : 'Not available'}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Relevant to question</dt>
                <dd className="font-medium text-foreground">{source.verification.relevantToQuestion ? 'Yes' : 'Not established'}</dd>
              </div>
            </dl>
            {source.verification.notes.length > 0 && (
              <ul className="mt-3 list-disc space-y-1 pl-4 text-[11.5px] leading-relaxed text-muted-foreground">
                {source.verification.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            )}
            {source.verification.promptInjectionFlags.length > 0 && (
              <p className="mt-2 text-[11.5px] leading-relaxed text-warning">
                Instruction-like text was detected in this page and treated only as untrusted research material.
              </p>
            )}
          </div>
        )}

        {source.evaluationCriteria && (
          <div className="rounded-lg border border-border p-4">
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
              Screening criteria (assessments, not verified ratings)
            </p>
            <div className="mt-3 space-y-2.5">
              {CRITERIA_ROWS.map(({ key, label }) => {
                const item = source.evaluationCriteria?.[key];
                if (!item) return null;
                return (
                  <div key={key}>
                    <div className="flex items-center justify-between gap-2 text-[11.5px]">
                      <span className="font-medium text-foreground">{label}</span>
                      <span className="tabular-nums text-muted-foreground">{Math.round(item.score)}/100</span>
                    </div>
                    <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-secondary">
                      <div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(2, Math.min(100, item.score))}%` }} />
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{item.basis}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-lg border border-border p-3.5">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
              <Globe className="h-3.5 w-3.5" /> Website
            </p>
            <p className="mt-1.5 text-sm font-medium text-foreground">{source.domain}</p>
          </div>
          <div className="rounded-lg border border-border p-3.5">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5" /> Relevance score
            </p>
            <div className="mt-2 flex items-center gap-2.5">
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-secondary">
                <div className="h-full rounded-full bg-primary" style={{ width: `${source.relevance}%` }} />
              </div>
              <span className="text-sm font-semibold tabular-nums text-foreground">{source.relevance}%</span>
            </div>
          </div>
        </div>

        <p className="flex items-start gap-1.5 text-[11px] leading-relaxed text-muted-foreground">
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.8} />
          Automated screening only. Relevance, acceptance and credibility signals are not independently verified ratings.
        </p>

        <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button asChild>
            <a href={source.url} target="_blank" rel="noreferrer noopener">
              Open original source
              <ArrowUpRight className="h-4 w-4" />
            </a>
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
