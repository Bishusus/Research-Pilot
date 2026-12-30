import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Check, Search, Sparkles, Telescope, Zap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ReportTypeGlyph } from '@/components/common/ReportTypeGlyph';
import { useResearch } from '@/context/ResearchContext';
import { DEPTH_LABELS, DEPTH_OPTIONS, REPORT_TYPE_OPTIONS } from '@/lib/constants';
import { cn } from '@/lib/utils';
import type { ReportType, ResearchDepth } from '@/types';

const DEPTH_ICONS = { quick: Zap, standard: Search, comprehensive: Telescope } as const;

const SUGGESTIONS = [
  'AI agents in enterprise software',
  'Small modular reactors for regional grids',
  'Consumer trust in embedded finance',
];

export function ResearchPromptCard() {
  const navigate = useNavigate();
  const { beginDraft, preferences } = useResearch();
  const [topic, setTopic] = useState('');
  const [depth, setDepth] = useState<ResearchDepth>(preferences.defaultDepth);
  const [reportType, setReportType] = useState<ReportType>(preferences.defaultReportType);
  const [error, setError] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const selectedDepth = DEPTH_OPTIONS.find((option) => option.value === depth) ?? DEPTH_OPTIONS[1];

  const handleStart = () => {
    const cleaned = topic.trim();
    if (cleaned.length < 8) {
      setError('Describe your research topic in at least 8 characters.');
      textareaRef.current?.focus();
      return;
    }
    setError('');
    beginDraft({
      topic: cleaned,
      objectives: '',
      depth,
      reportType,
      targetAudience: preferences.defaultAudience,
      additionalInstructions: '',
      maxSources: selectedDepth.sources,
      sourceTypes: ['academic', 'industry', 'news', 'expert'],
      dateRange: 'past_3_years',
      languages: ['English'],
    });
    navigate('/research/new');
  };

  return (
    <section className="surface-card relative overflow-hidden" aria-label="Start new research">
      <div className="relative grid gap-6 p-5 sm:p-6 lg:grid-cols-[minmax(0,1.12fr)_minmax(350px,0.88fr)] lg:gap-7 lg:p-7">
        <div className="flex min-w-0 flex-col">
          <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                <Sparkles className="h-3.5 w-3.5" />
              </span>
              <span className="text-[13px] font-semibold text-foreground">What should we investigate?</span>
            </div>
            <span className="hidden items-center gap-1.5 text-[11.5px] text-muted-foreground sm:inline-flex">
              Brief <span className="text-border">→</span> Plan <span className="text-border">→</span> Report
            </span>
          </div>

          <div
            className={cn(
              'rounded-xl border bg-background/70 shadow-[inset_0_1px_2px_rgba(24,24,27,0.03)] transition-all focus-within:border-ring/70 focus-within:bg-card focus-within:ring-2 focus-within:ring-ring/15',
              error ? 'border-destructive/60' : 'border-border',
            )}
          >
            <textarea
              ref={textareaRef}
              value={topic}
              onChange={(event) => {
                setTopic(event.target.value);
                if (error) setError('');
              }}
              onKeyDown={(event) => {
                if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
                  event.preventDefault();
                  handleStart();
                }
              }}
              rows={7}
              aria-label="Research topic"
              aria-invalid={Boolean(error)}
              placeholder="Explore a topic, investigate a question, or uncover new insights..."
              className="block min-h-[190px] w-full resize-none rounded-xl bg-transparent px-4 pb-3 pt-4 text-[15.5px] leading-relaxed text-foreground outline-none placeholder:text-muted-foreground/65 sm:min-h-[216px] sm:text-base"
            />
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 pb-3.5">
              <span className="text-[11.5px] text-muted-foreground">
                Tip: include a time frame, region or decision you need to make.
              </span>
              <kbd className="hidden rounded border border-border bg-card px-1.5 py-0.5 text-[10.5px] font-medium text-muted-foreground sm:inline-block">
                ⌘ / Ctrl + ↵
              </kbd>
            </div>
          </div>

          {error && (
            <p className="mt-2 text-[12.5px] font-medium text-destructive" role="alert">
              {error}
            </p>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="mr-0.5 text-[11.5px] font-medium text-muted-foreground">Try a topic</span>
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => {
                  setTopic(suggestion);
                  setError('');
                  textareaRef.current?.focus();
                }}
                className="rounded-full border border-border bg-card px-3 py-1 text-[11.5px] font-medium text-muted-foreground shadow-[0_1px_1px_rgba(24,24,27,0.03)] transition-all hover:border-primary/35 hover:text-foreground"
              >
                {suggestion}
              </button>
            ))}
          </div>

          <div className="mt-5 hidden items-center gap-5 border-t border-border/70 pt-4 text-[11.5px] text-muted-foreground lg:flex">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-success" />
              Multi-source search
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-primary" />
              Inline citations
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-warning" />
              Contradiction checks
            </span>
          </div>
        </div>

        <div className="flex min-w-0 flex-col rounded-xl border border-border bg-secondary/35 p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="label-caps shrink-0">Research depth</p>
            <span className="min-w-0 truncate text-right text-[11px] font-medium tabular-nums text-muted-foreground">
              {selectedDepth.sources} sources · {selectedDepth.duration}
            </span>
          </div>

          <div className="mt-2.5 space-y-2" role="group" aria-label="Research depth">
            {DEPTH_OPTIONS.map((option) => {
              const Icon = DEPTH_ICONS[option.value];
              const selected = depth === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setDepth(option.value)}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-all duration-150',
                    selected
                      ? 'border-primary/40 bg-card shadow-[0_1px_2px_rgba(24,24,27,0.05),0_0_0_2px_hsl(var(--primary)/0.08)]'
                      : 'border-border/70 bg-background/35 hover:border-border hover:bg-card/70',
                  )}
                >
                  <span
                    className={cn(
                      'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors',
                      selected ? 'bg-accent text-accent-foreground' : 'bg-secondary text-muted-foreground',
                    )}
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.9} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={cn('block text-[13px] font-semibold leading-tight', selected ? 'text-foreground' : 'text-foreground/85')}>
                      {option.label}
                    </span>
                    <span className="mt-1 block truncate text-[11.5px] leading-tight text-muted-foreground">
                      {option.description}
                    </span>
                  </span>
                  <span
                    className={cn(
                      'flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-full border transition-all',
                      selected ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card',
                    )}
                  >
                    {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="mt-4 flex items-center justify-between gap-2">
            <p className="label-caps shrink-0">Report type</p>
            <span
              className="min-w-0 truncate text-right text-[11px] text-muted-foreground"
              title={REPORT_TYPE_OPTIONS.find((option) => option.value === reportType)?.description}
            >
              {REPORT_TYPE_OPTIONS.find((option) => option.value === reportType)?.description}
            </span>
          </div>
          <div className="mt-2.5 grid grid-cols-2 gap-2" role="group" aria-label="Report type">
            {REPORT_TYPE_OPTIONS.map((option) => {
              const selected = reportType === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setReportType(option.value)}
                  className={cn(
                    'flex min-w-0 items-center gap-2 rounded-lg border px-3 py-2 text-[12.5px] font-medium transition-all duration-150',
                    selected
                      ? 'border-primary/40 bg-card text-foreground shadow-[0_1px_2px_rgba(24,24,27,0.05),0_0_0_2px_hsl(var(--primary)/0.08)]'
                      : 'border-border/70 bg-background/35 text-muted-foreground hover:border-border hover:bg-card/70 hover:text-foreground',
                  )}
                >
                  <ReportTypeGlyph type={option.value} className={cn('h-[15px] w-[15px] shrink-0', selected ? 'text-primary' : 'text-muted-foreground')} />
                  <span className="truncate">{option.label}</span>
                </button>
              );
            })}
          </div>

          <div className="mt-5 flex flex-1 flex-col justify-end">
            <Button size="lg" className="group w-full" onClick={handleStart}>
              Start Research
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </Button>
            <p className="mt-2.5 text-center text-[11.5px] leading-relaxed text-muted-foreground">
              You will review and edit the AI-generated plan before research starts.
            </p>
          </div>
        </div>
      </div>

      <span className="sr-only">Selected settings: {DEPTH_LABELS[depth]}, {reportType} report</span>
    </section>
  );
}
