import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ArrowLeft,
  Check,
  ChevronDown,
  FileText,
  Info,
  ListChecks,
  Search,
  SlidersHorizontal,
  Sparkles,
  Telescope,
  Zap,
} from 'lucide-react';
import { BriefSummaryCard } from '@/components/research/BriefSummaryCard';
import { StepIndicator } from '@/components/research/StepIndicator';
import { ReportTypeGlyph } from '@/components/common/ReportTypeGlyph';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import {
  AUDIENCE_OPTIONS,
  DATE_RANGE_LABELS,
  DEFAULT_CONFIG,
  DEPTH_OPTIONS,
  LANGUAGE_OPTIONS,
  REPORT_TYPE_OPTIONS,
  SOURCE_TYPE_OPTIONS,
} from '@/lib/constants';
import { cn, clamp } from '@/lib/utils';
import { researchService } from '@/services/researchService';
import { USE_MOCKS } from '@/services/apiClient';
import type { DateRange, ReportType, ResearchConfig, ResearchDepth, SourceType } from '@/types';

const DEPTH_ICONS = { quick: Zap, standard: Search, comprehensive: Telescope } as const;

type ErrorKey = 'topic' | 'objectives' | 'sourceTypes' | 'languages';
type FormErrors = Partial<Record<ErrorKey, string>>;

export default function NewResearchPage() {
  const navigate = useNavigate();
  const { draft, preferences, setDraft, startPlanDraft } = useResearch();
  const { toast } = useToast();
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [errors, setErrors] = useState<FormErrors>({});
  const [summaryError, setSummaryError] = useState('');

  const initialConfig = useMemo<ResearchConfig>(() => {
    if (draft?.config) return draft.config;
    const defaultDepth = DEPTH_OPTIONS.find((option) => option.value === preferences.defaultDepth) ?? DEPTH_OPTIONS[1];
    return {
      ...DEFAULT_CONFIG,
      depth: preferences.defaultDepth,
      reportType: preferences.defaultReportType,
      targetAudience: preferences.defaultAudience,
      maxSources: defaultDepth.sources,
    };
  }, [draft, preferences]);

  const [config, setConfig] = useState<ResearchConfig>(initialConfig);

  const clearError = (key: ErrorKey) => {
    setErrors((current) => {
      if (!current[key]) return current;
      const next = { ...current };
      delete next[key];
      setSummaryError('');
      return next;
    });
  };

  const update = <K extends keyof ResearchConfig>(key: K, value: ResearchConfig[K]) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  const selectDepth = (depth: ResearchDepth) => {
    const meta = DEPTH_OPTIONS.find((option) => option.value === depth) ?? DEPTH_OPTIONS[1];
    setConfig((current) => ({ ...current, depth, maxSources: meta.sources }));
  };

  const toggleSourceType = (value: SourceType) => {
    clearError('sourceTypes');
    setConfig((current) => ({
      ...current,
      sourceTypes: current.sourceTypes.includes(value)
        ? current.sourceTypes.filter((item) => item !== value)
        : [...current.sourceTypes, value],
    }));
  };

  const toggleLanguage = (value: string) => {
    clearError('languages');
    setConfig((current) => ({
      ...current,
      languages: current.languages.includes(value)
        ? current.languages.filter((item) => item !== value)
        : [...current.languages, value],
    }));
  };

  const validate = () => {
    const next: FormErrors = {};
    if (config.topic.trim().length < 8) next.topic = 'Add a research topic of at least 8 characters.';
    if (config.objectives.trim().length < 15) next.objectives = 'Describe your research objectives in at least 15 characters.';
    if (config.sourceTypes.length === 0) next.sourceTypes = 'Select at least one source type.';
    if (config.languages.length === 0) next.languages = 'Select at least one language.';
    setErrors(next);
    const keys = Object.keys(next) as ErrorKey[];
    if (keys.length > 0) {
      setSummaryError('Please complete the highlighted fields before generating a plan.');
      if (keys[0] === 'sourceTypes' || keys[0] === 'languages') setAdvancedOpen(true);
      window.setTimeout(() => {
        document.getElementById(`field-${keys[0]}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 60);
      return false;
    }
    setSummaryError('');
    return true;
  };

  const handleGenerate = async () => {
    if (generating) return;
    if (!validate()) return;
    const cleanedConfig: ResearchConfig = {
      ...config,
      topic: config.topic.trim(),
      objectives: config.objectives.trim(),
      additionalInstructions: config.additionalInstructions.trim(),
    };
    setGenerating(true);
    try {
      if (USE_MOCKS) {
        const plan = await researchService.generateResearchPlan(cleanedConfig);
        setDraft({ config: cleanedConfig, plan });
      } else {
        // The backend generates and stores the plan, then pauses before any research starts.
        const project = await researchService.createResearch(cleanedConfig);
        startPlanDraft(project);
      }
      toast({
        title: 'Research plan ready',
        description: 'Review the questions and methodology before you start.',
        variant: 'success',
      });
      navigate('/research/plan');
    } catch (error) {
      toast({
        title: 'Could not generate the plan',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
      setGenerating(false);
    }
  };

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[300px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6"
        >
          <Button variant="ghost" size="sm" className="-ml-2.5 mb-3 text-muted-foreground" onClick={() => navigate('/')}>
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to dashboard
          </Button>
          <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
            <div className="max-w-2xl">
              <div className="mb-2.5 flex flex-wrap items-center gap-3">
                <p className="label-caps text-primary">New research</p>
                <StepIndicator current={1} />
              </div>
              <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
                Configure your research brief
              </h1>
              <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
                Give ResearchPilot a clear question, a purpose and the right boundaries. It will turn this brief into a
                research plan before any searching begins.
              </p>
            </div>
          </div>
        </motion.header>

        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_330px]">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
            className="space-y-5"
          >
            {/* Research brief */}
            <section className="surface-card p-5 sm:p-6" aria-labelledby="brief-heading">
              <div className="mb-5 flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                  <FileText className="h-4 w-4" strokeWidth={1.9} />
                </span>
                <div>
                  <h2 id="brief-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                    Research brief
                  </h2>
                  <p className="text-[12px] text-muted-foreground">The question and the decision behind it.</p>
                </div>
              </div>

              <div className="space-y-5">
                <div id="field-topic">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <Label htmlFor="topic" className="text-[13px]">
                      Research topic <span className="text-destructive">*</span>
                    </Label>
                    <span className="text-[11px] tabular-nums text-muted-foreground">{config.topic.length}/160</span>
                  </div>
                  <Textarea
                    id="topic"
                    value={config.topic}
                    maxLength={160}
                    rows={2}
                    onChange={(event) => {
                      update('topic', event.target.value);
                      clearError('topic');
                    }}
                    placeholder="e.g. How AI agents are changing enterprise software workflows"
                    className={cn('min-h-[74px] resize-none text-[14.5px]', errors.topic && 'border-destructive/60')}
                    aria-invalid={Boolean(errors.topic)}
                  />
                  {errors.topic && <p className="mt-1.5 text-[12px] font-medium text-destructive">{errors.topic}</p>}
                </div>

                <div id="field-objectives">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <Label htmlFor="objectives" className="text-[13px]">
                      Research objectives <span className="text-destructive">*</span>
                    </Label>
                    <span className="text-[11px] tabular-nums text-muted-foreground">{config.objectives.length}/600</span>
                  </div>
                  <Textarea
                    id="objectives"
                    value={config.objectives}
                    maxLength={600}
                    rows={4}
                    onChange={(event) => {
                      update('objectives', event.target.value);
                      clearError('objectives');
                    }}
                    placeholder="What do you need to understand, decide or recommend? Include the outcome you want from this research."
                    className={cn('min-h-[112px]', errors.objectives && 'border-destructive/60')}
                    aria-invalid={Boolean(errors.objectives)}
                  />
                  {errors.objectives ? (
                    <p className="mt-1.5 text-[12px] font-medium text-destructive">{errors.objectives}</p>
                  ) : (
                    <p className="mt-1.5 flex items-start gap-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      Specific objectives produce sharper research questions and a more useful final report.
                    </p>
                  )}
                </div>

                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="audience" className="mb-2 block text-[13px]">
                      Target audience
                    </Label>
                    <Select value={config.targetAudience} onValueChange={(value) => update('targetAudience', value)}>
                      <SelectTrigger id="audience">
                        <SelectValue placeholder="Select an audience" />
                      </SelectTrigger>
                      <SelectContent>
                        {AUDIENCE_OPTIONS.map((audience) => (
                          <SelectItem key={audience} value={audience}>
                            {audience}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label htmlFor="instructions" className="mb-2 block text-[13px]">
                      Additional instructions <span className="font-normal text-muted-foreground">Optional</span>
                    </Label>
                    <Input
                      id="instructions"
                      value={config.additionalInstructions}
                      onChange={(event) => update('additionalInstructions', event.target.value)}
                      placeholder="e.g. Prioritize 2025–2026 evidence"
                      maxLength={140}
                    />
                  </div>
                </div>
              </div>
            </section>

            {/* Research format */}
            <section className="surface-card p-5 sm:p-6" aria-labelledby="format-heading">
              <div className="mb-5 flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                  <SlidersHorizontal className="h-4 w-4" strokeWidth={1.9} />
                </span>
                <div>
                  <h2 id="format-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                    Research format
                  </h2>
                  <p className="text-[12px] text-muted-foreground">Set the depth of investigation and the style of the report.</p>
                </div>
              </div>

              <div role="group" aria-label="Research depth">
                <p className="mb-2.5 text-[13px] font-medium text-foreground">Research depth</p>
                <div className="grid gap-2.5 sm:grid-cols-3">
                  {DEPTH_OPTIONS.map((option) => {
                    const Icon = DEPTH_ICONS[option.value];
                    const selected = config.depth === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => selectDepth(option.value)}
                        className={cn(
                          'flex flex-col rounded-xl border p-3.5 text-left transition-all duration-150',
                          selected
                            ? 'border-primary/45 bg-accent/60 shadow-[0_0_0_2px_hsl(var(--primary)/0.07)]'
                            : 'border-border bg-background/40 hover:border-border hover:bg-secondary/40',
                        )}
                      >
                        <div className="flex w-full items-center justify-between">
                          <span
                            className={cn(
                              'flex h-8 w-8 items-center justify-center rounded-lg transition-colors',
                              selected ? 'bg-card text-primary shadow-soft' : 'bg-secondary text-muted-foreground',
                            )}
                          >
                            <Icon className="h-4 w-4" strokeWidth={1.9} />
                          </span>
                          <span
                            className={cn(
                              'flex h-[18px] w-[18px] items-center justify-center rounded-full border transition-colors',
                              selected ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card',
                            )}
                          >
                            {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                          </span>
                        </div>
                        <p className="mt-3 text-[13px] font-semibold text-foreground">{option.label}</p>
                        <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">{option.description}</p>
                        <p className="mt-2.5 text-[11px] font-medium tabular-nums text-muted-foreground/80">
                          {option.sources} sources · {option.duration}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="mt-6" role="group" aria-label="Report type">
                <p className="mb-2.5 text-[13px] font-medium text-foreground">Report type</p>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {REPORT_TYPE_OPTIONS.map((option) => {
                    const selected = config.reportType === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => update('reportType', option.value as ReportType)}
                        className={cn(
                          'flex items-center gap-3 rounded-xl border px-3.5 py-3 text-left transition-all duration-150',
                          selected
                            ? 'border-primary/45 bg-accent/60 shadow-[0_0_0_2px_hsl(var(--primary)/0.07)]'
                            : 'border-border bg-background/40 hover:border-border hover:bg-secondary/40',
                        )}
                      >
                        <span
                          className={cn(
                            'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors',
                            selected ? 'bg-card text-primary shadow-soft' : 'bg-secondary text-muted-foreground',
                          )}
                        >
                          <ReportTypeGlyph type={option.value} />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block text-[13px] font-semibold text-foreground">{option.label}</span>
                          <span className="mt-0.5 block text-[11.5px] leading-snug text-muted-foreground">{option.description}</span>
                        </span>
                        <span
                          className={cn(
                            'flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-full border transition-colors',
                            selected ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card',
                          )}
                        >
                          {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </section>

            {/* Advanced settings */}
            <section className="surface-card overflow-hidden" aria-labelledby="advanced-heading">
              <button
                type="button"
                onClick={() => setAdvancedOpen((open) => !open)}
                aria-expanded={advancedOpen}
                aria-controls="advanced-settings"
                className="flex w-full items-center justify-between gap-4 p-5 text-left transition-colors hover:bg-secondary/25 sm:p-6"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
                    <ListChecks className="h-4 w-4" strokeWidth={1.9} />
                  </span>
                  <div className="min-w-0">
                    <h2 id="advanced-heading" className="flex flex-wrap items-center gap-2 text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                      Advanced settings
                      <span className="rounded-full border border-border bg-secondary/60 px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
                        Optional
                      </span>
                    </h2>
                    <p className="mt-0.5 text-[12px] text-muted-foreground">
                      Control source count, preferred source types, date range and languages.
                    </p>
                  </div>
                </div>
                <ChevronDown
                  className={cn('h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200', advancedOpen && 'rotate-180')}
                />
              </button>

              <AnimatePresence initial={false}>
                {advancedOpen && (
                  <motion.div
                    id="advanced-settings"
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden"
                  >
                    <div className="space-y-6 border-t border-border px-5 py-5 sm:px-6 sm:py-6">
                      <div className="grid gap-6 sm:grid-cols-2">
                        <div>
                          <div className="mb-2 flex items-center justify-between gap-3">
                            <Label htmlFor="max-sources" className="text-[13px]">
                              Maximum number of sources
                            </Label>
                            <span className="rounded-md border border-border bg-secondary/60 px-2 py-0.5 text-[12px] font-semibold tabular-nums text-foreground">
                              {config.maxSources}
                            </span>
                          </div>
                          <input
                            id="max-sources"
                            type="range"
                            min={8}
                            max={60}
                            step={4}
                            value={clamp(config.maxSources, 8, 60)}
                            onChange={(event) => update('maxSources', Number(event.target.value))}
                            className="mt-2.5 h-1.5 w-full cursor-pointer appearance-none rounded-full bg-secondary"
                            style={{ accentColor: 'hsl(var(--primary))' }}
                          />
                          <div className="mt-2 flex justify-between text-[11px] tabular-nums text-muted-foreground">
                            <span>8 · focused</span>
                            <span>60 · exhaustive</span>
                          </div>
                        </div>

                        <div>
                          <Label htmlFor="date-range" className="mb-2 block text-[13px]">
                            Publication date range
                          </Label>
                          <Select value={config.dateRange} onValueChange={(value) => update('dateRange', value as DateRange)}>
                            <SelectTrigger id="date-range">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {(Object.keys(DATE_RANGE_LABELS) as DateRange[]).map((range) => (
                                <SelectItem key={range} value={range}>
                                  {DATE_RANGE_LABELS[range]}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                          <p className="mt-2 flex items-start gap-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                            Older sources can still be included when they are foundational.
                          </p>
                        </div>
                      </div>

                      <div id="field-sourceTypes">
                        <div className="mb-2.5 flex items-center justify-between gap-2">
                          <Label className="text-[13px]">Preferred source types</Label>
                          <span className="text-[11px] text-muted-foreground">{config.sourceTypes.length} selected</span>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          {SOURCE_TYPE_OPTIONS.map((option) => {
                            const selected = config.sourceTypes.includes(option.value);
                            return (
                              <button
                                key={option.value}
                                type="button"
                                aria-pressed={selected}
                                onClick={() => toggleSourceType(option.value)}
                                className={cn(
                                  'inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] font-medium transition-colors',
                                  selected
                                    ? 'border-primary/35 bg-accent text-accent-foreground'
                                    : 'border-border bg-card text-muted-foreground hover:border-border hover:bg-secondary/50 hover:text-foreground',
                                )}
                              >
                                {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                                {option.label}
                              </button>
                            );
                          })}
                        </div>
                        {errors.sourceTypes && <p className="mt-2 text-[12px] font-medium text-destructive">{errors.sourceTypes}</p>}
                      </div>

                      <div id="field-languages">
                        <div className="mb-2.5 flex items-center justify-between gap-2">
                          <Label className="text-[13px]">Preferred languages</Label>
                          <span className="text-[11px] text-muted-foreground">{config.languages.length} selected</span>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          {LANGUAGE_OPTIONS.map((language) => {
                            const selected = config.languages.includes(language);
                            return (
                              <button
                                key={language}
                                type="button"
                                aria-pressed={selected}
                                onClick={() => toggleLanguage(language)}
                                className={cn(
                                  'inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] font-medium transition-colors',
                                  selected
                                    ? 'border-primary/35 bg-accent text-accent-foreground'
                                    : 'border-border bg-card text-muted-foreground hover:border-border hover:bg-secondary/50 hover:text-foreground',
                                )}
                              >
                                {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                                {language}
                              </button>
                            );
                          })}
                        </div>
                        {errors.languages && <p className="mt-2 text-[12px] font-medium text-destructive">{errors.languages}</p>}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </section>

            <div className="flex items-center gap-2.5 rounded-xl border border-border bg-card/60 px-4 py-3 text-[12px] leading-relaxed text-muted-foreground">
              <Sparkles className="h-4 w-4 shrink-0 text-primary" />
              <span>Your brief stays editable. After you generate the plan, you can revise every question before research begins.</span>
            </div>

            <div className="flex items-center justify-between gap-3 pb-2 lg:hidden">
              <Button variant="outline" onClick={() => navigate('/')}>
                <ArrowLeft className="h-4 w-4" />
                Cancel
              </Button>
              <Button onClick={handleGenerate} disabled={generating}>
                {generating ? 'Building your plan…' : 'Generate Research Plan'}
              </Button>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.1 }}
            className="hidden lg:block"
          >
            <BriefSummaryCard config={config} loading={generating} errorMessage={summaryError} onGenerate={handleGenerate} />
          </motion.div>
        </div>

        {/* Mobile summary CTA */}
        <div className="mt-5 lg:hidden">
          <BriefSummaryCard config={config} loading={generating} errorMessage={summaryError} onGenerate={handleGenerate} />
        </div>
      </div>
    </div>
  );
}
