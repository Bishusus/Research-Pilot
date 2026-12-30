import type {
  DateRange,
  ProjectStatus,
  ReportType,
  ResearchConfig,
  ResearchDepth,
  ResearchMetrics,
  SourceType,
  WorkflowStage,
} from '@/types';

export const DEPTH_OPTIONS: {
  value: ResearchDepth;
  label: string;
  description: string;
  sources: number;
  duration: string;
}[] = [
  {
    value: 'quick',
    label: 'Quick Overview',
    description: 'A focused scan for fast orientation.',
    sources: 12,
    duration: '3–5 min',
  },
  {
    value: 'standard',
    label: 'Standard Research',
    description: 'Balanced depth with cross-checked sources.',
    sources: 24,
    duration: '8–12 min',
  },
  {
    value: 'comprehensive',
    label: 'Comprehensive Research',
    description: 'Deep analysis, contradictions and gaps.',
    sources: 40,
    duration: '15–25 min',
  },
];

export const REPORT_TYPE_OPTIONS: {
  value: ReportType;
  label: string;
  description: string;
}[] = [
  { value: 'general', label: 'General', description: 'Clear, accessible briefing' },
  { value: 'academic', label: 'Academic', description: 'Rigorous, citation-led review' },
  { value: 'technical', label: 'Technical', description: 'Architecture and evidence deep-dive' },
  { value: 'business', label: 'Business', description: 'Market and decision framing' },
];

export const SOURCE_TYPE_OPTIONS: { value: SourceType; label: string }[] = [
  { value: 'academic', label: 'Academic papers' },
  { value: 'industry', label: 'Industry reports' },
  { value: 'news', label: 'News & media' },
  { value: 'government', label: 'Government & policy' },
  { value: 'expert', label: 'Expert analysis' },
  { value: 'other', label: 'Other sources' },
];

export const DATE_RANGE_LABELS: Record<DateRange, string> = {
  any: 'Any time',
  past_year: 'Past 12 months',
  past_3_years: 'Past 3 years',
  past_5_years: 'Past 5 years',
};

export const LANGUAGE_OPTIONS = ['English', 'Spanish', 'French', 'German', 'Hindi', 'Chinese', 'Japanese', 'Arabic'];

export const AUDIENCE_OPTIONS = [
  'Executive leadership',
  'Product and strategy teams',
  'Technical practitioners',
  'Academic researchers',
  'General audience',
  'Investors and analysts',
];

export const STATUS_META: Record<
  ProjectStatus,
  { label: string; tone: 'success' | 'info' | 'muted' | 'danger' }
> = {
  in_progress: { label: 'In Progress', tone: 'info' },
  awaiting_review: { label: 'Awaiting Review', tone: 'info' },
  completed: { label: 'Completed', tone: 'success' },
  cancelled: { label: 'Cancelled', tone: 'muted' },
  failed: { label: 'Failed', tone: 'danger' },
};

export const DEPTH_LABELS: Record<ResearchDepth, string> = {
  quick: 'Quick Overview',
  standard: 'Standard Research',
  comprehensive: 'Comprehensive Research',
};

export const REPORT_TYPE_LABELS: Record<ReportType, string> = {
  general: 'General',
  academic: 'Academic',
  technical: 'Technical',
  business: 'Business',
};

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  academic: 'Academic',
  industry: 'Industry',
  news: 'News',
  government: 'Government',
  expert: 'Expert',
  other: 'Other',
};

export const WORKFLOW_STAGES: WorkflowStage[] = [
  {
    id: 'requirements',
    title: 'Understanding Research Requirements',
    description: 'Parsing your brief, audience and constraints.',
  },
  {
    id: 'questions',
    title: 'Generating Research Questions',
    description: 'Turning the brief into answerable sub-questions.',
  },
  {
    id: 'searching',
    title: 'Searching Web Sources',
    description: 'Running targeted queries across trusted sources.',
  },
  {
    id: 'collecting',
    title: 'Collecting Evidence',
    description: 'Extracting claims, figures and supporting context.',
  },
  {
    id: 'evaluating',
    title: 'Evaluating Sources',
    description: 'Scoring credibility, recency and relevance.',
  },
  {
    id: 'analyzing',
    title: 'Analyzing Findings',
    description: 'Comparing evidence and surfacing patterns.',
  },
  {
    id: 'synthesizing',
    title: 'Synthesizing Research',
    description: 'Building a coherent, balanced narrative.',
  },
  {
    id: 'report',
    title: 'Generating Report',
    description: 'Structuring sections and linking citations.',
  },
];

export const DEFAULT_CONFIG: ResearchConfig = {
  topic: '',
  objectives: '',
  depth: 'standard',
  reportType: 'general',
  targetAudience: 'Executive leadership',
  additionalInstructions: '',
  maxSources: 24,
  sourceTypes: ['academic', 'industry', 'news'],
  dateRange: 'past_3_years',
  languages: ['English'],
};

export const EMPTY_METRICS: ResearchMetrics = {
  sourcesDiscovered: 0,
  sourcesAccepted: 0,
  questionsTotal: 0,
  questionsAnswered: 0,
  evidenceCollected: 0,
  hoursSaved: 0,
  durationSeconds: 0,
};

export const SOURCE_TARGET_BY_DEPTH: Record<ResearchDepth, number> = {
  quick: 12,
  standard: 24,
  comprehensive: 40,
};

export const APP_STORAGE_KEYS = {
  workspace: 'researchpilot:workspace:v1',
  theme: 'researchpilot:theme',
  sidebar: 'researchpilot:sidebar',
  onboarding: 'researchpilot:onboarding',
} as const;
