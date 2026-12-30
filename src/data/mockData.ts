import { DEFAULT_CONFIG, EMPTY_METRICS } from '@/lib/constants';
import { buildReportFromProject, buildResearchOutcome, buildResearchPlan, generateSources, type ReportKnowledge } from '@/services/mockEngine';
import type { Report, ResearchConfig, ResearchMetrics, ResearchProject, ResearchResult, Source } from '@/types';
import { AI_AGENTS_KNOWLEDGE, AI_AGENTS_RESULT } from '@/data/flagship';
import { B2B_PRICING_RESULT, EMBEDDED_FINANCE_RESULT, REMOTE_WORK_RESULT, SMR_RESULT } from '@/data/results';
import { AI_AGENT_SOURCES, B2B_PRICING_SOURCES, EMBEDDED_FINANCE_SOURCES, REMOTE_WORK_SOURCES, SMR_SOURCES } from '@/data/sources';

function makeConfig(partial: Partial<ResearchConfig> & Pick<ResearchConfig, 'topic' | 'objectives'>): ResearchConfig {
  return { ...DEFAULT_CONFIG, ...partial };
}

function createBaseProject(id: string, title: string, config: ResearchConfig, createdAt: string, progress = 0): ResearchProject {
  const plan = buildResearchPlan(config);
  plan.id = `plan-${id}`;
  plan.createdAt = createdAt;
  return {
    id,
    title,
    config,
    plan,
    status: 'in_progress',
    progress,
    createdAt,
    updatedAt: createdAt,
    questions: plan.questions,
    sources: [],
    metrics: { ...EMPTY_METRICS, questionsTotal: plan.questions.length },
  };
}

interface CompletedInput {
  id: string;
  title: string;
  config: ResearchConfig;
  createdAt: string;
  completedAt: string;
  metrics: Partial<ResearchMetrics>;
  sources: Source[];
  result: ResearchResult;
  report: { id: string; saved: boolean; knowledge?: ReportKnowledge };
}

function createCompleted(input: CompletedInput): { project: ResearchProject; report: Report } {
  const base = createBaseProject(input.id, input.title, input.config, input.createdAt, 100);
  const completed = buildResearchOutcome(base, {
    sources: input.sources,
    metrics: input.metrics,
    result: input.result,
    completedAt: input.completedAt,
  });
  const report = buildReportFromProject(completed, {
    id: input.report.id,
    saved: input.report.saved,
    createdAt: input.completedAt,
    knowledge: input.report.knowledge,
  });
  completed.reportId = report.id;
  return { project: completed, report };
}

const aiConfig = makeConfig({
  topic: 'The state of AI agents in enterprise software',
  objectives:
    'Assess how autonomous AI agents are being adopted in enterprise workflows, where they create measurable value, and what governance models are needed to scale them safely.',
  depth: 'comprehensive',
  reportType: 'technical',
  targetAudience: 'Product and strategy teams',
  additionalInstructions:
    'Prioritize evidence from 2025–2026, vendor-neutral deployments and quantified business outcomes. Flag disagreements between vendor research and independent studies.',
  maxSources: 40,
  sourceTypes: ['academic', 'industry', 'news', 'expert'],
  dateRange: 'past_year',
});

const smrConfig = makeConfig({
  topic: 'Viability of small modular reactors for regional power grids',
  objectives:
    'Evaluate whether small modular reactors can provide reliable, affordable low-carbon baseload power for regional grids by the early 2030s.',
  depth: 'comprehensive',
  reportType: 'academic',
  targetAudience: 'Academic researchers',
  additionalInstructions:
    'Separate modeled costs from observed construction costs. Give equal weight to independent assessments and industry projections.',
  maxSources: 36,
  sourceTypes: ['academic', 'government', 'industry', 'news'],
  dateRange: 'past_3_years',
});

const embeddedConfig = makeConfig({
  topic: 'Consumer trust in embedded finance',
  objectives:
    'Understand how consumers perceive trust, transparency and recourse when financial products are distributed inside non-financial apps.',
  depth: 'standard',
  reportType: 'business',
  targetAudience: 'Executive leadership',
  additionalInstructions: 'Focus on consumer outcomes, disclosure design and complaint trends across lending, payments and insurance.',
  maxSources: 26,
  sourceTypes: ['industry', 'government', 'academic', 'expert'],
  dateRange: 'past_3_years',
});

const remoteConfig = makeConfig({
  topic: 'The future of remote work in life sciences',
  objectives:
    'Determine which operating models best combine flexibility with collaboration, quality and career development in life sciences organizations.',
  depth: 'standard',
  reportType: 'general',
  targetAudience: 'Product and strategy teams',
  additionalInstructions: 'Give special attention to lab-linked roles, regulatory documentation and early-career development.',
  maxSources: 24,
  sourceTypes: ['academic', 'industry', 'government', 'news'],
  dateRange: 'past_3_years',
});

const b2bConfig = makeConfig({
  topic: 'B2B pricing strategies during an economic downturn',
  objectives:
    'Identify pricing and discounting practices that protect margin and cash flow without damaging long-term customer relationships.',
  depth: 'quick',
  reportType: 'business',
  targetAudience: 'Executive leadership',
  additionalInstructions: 'Emphasize quantified outcomes and reversible pricing tactics.',
  maxSources: 16,
  sourceTypes: ['industry', 'news', 'expert'],
  dateRange: 'past_3_years',
});

const quantumConfig = makeConfig({
  topic: 'Quantum-safe cryptography migration roadmap',
  objectives:
    'Map a practical migration path for a mid-sized software company moving to post-quantum cryptography across products, vendors and internal systems.',
  depth: 'standard',
  reportType: 'technical',
  targetAudience: 'Technical practitioners',
  additionalInstructions: 'Prioritize standards guidance, inventory methods and migration sequencing.',
  maxSources: 28,
  sourceTypes: ['academic', 'industry', 'government', 'expert'],
  dateRange: 'past_3_years',
});

const telehealthConfig = makeConfig({
  topic: 'Direct-to-consumer telehealth economics',
  objectives:
    'Examine unit economics, retention and regulatory constraints for subscription-based telehealth providers.',
  depth: 'quick',
  reportType: 'business',
  targetAudience: 'Investors and analysts',
  additionalInstructions: 'Focus on 2024–2026 evidence and avoid speculative forecasts.',
  maxSources: 14,
  sourceTypes: ['industry', 'news', 'government'],
  dateRange: 'past_year',
});

const aiCompleted = createCompleted({
  id: 'proj-ai-agents',
  title: 'The State of AI Agents in Enterprise Software',
  config: aiConfig,
  createdAt: '2026-12-22T14:20:00.000Z',
  completedAt: '2026-12-22T14:39:00.000Z',
  metrics: {
    sourcesDiscovered: 42,
    sourcesAccepted: 31,
    questionsTotal: 6,
    questionsAnswered: 6,
    evidenceCollected: 87,
    hoursSaved: 14.5,
    durationSeconds: 1127,
  },
  sources: AI_AGENT_SOURCES,
  result: AI_AGENTS_RESULT,
  report: { id: 'report-ai-agents', saved: true, knowledge: AI_AGENTS_KNOWLEDGE },
});

const smrCompleted = createCompleted({
  id: 'proj-smr',
  title: 'Small Modular Reactors: Viability for Regional Power Grids',
  config: smrConfig,
  createdAt: '2026-12-18T09:05:00.000Z',
  completedAt: '2026-12-18T09:22:00.000Z',
  metrics: {
    sourcesDiscovered: 36,
    sourcesAccepted: 27,
    questionsTotal: 6,
    questionsAnswered: 6,
    evidenceCollected: 74,
    hoursSaved: 11.5,
    durationSeconds: 986,
  },
  sources: SMR_SOURCES,
  result: SMR_RESULT,
  report: { id: 'report-smr', saved: true },
});

const embeddedCompleted = createCompleted({
  id: 'proj-embedded-finance',
  title: 'Consumer Trust in Embedded Finance',
  config: embeddedConfig,
  createdAt: '2026-12-11T10:40:00.000Z',
  completedAt: '2026-12-11T10:52:00.000Z',
  metrics: {
    sourcesDiscovered: 26,
    sourcesAccepted: 19,
    questionsTotal: 5,
    questionsAnswered: 5,
    evidenceCollected: 52,
    hoursSaved: 8.2,
    durationSeconds: 623,
  },
  sources: EMBEDDED_FINANCE_SOURCES,
  result: EMBEDDED_FINANCE_RESULT,
  report: { id: 'report-embedded-finance', saved: false },
});

const remoteCompleted = createCompleted({
  id: 'proj-remote-work',
  title: 'The Future of Remote Work in Life Sciences',
  config: remoteConfig,
  createdAt: '2026-12-05T13:15:00.000Z',
  completedAt: '2026-12-05T13:26:00.000Z',
  metrics: {
    sourcesDiscovered: 22,
    sourcesAccepted: 17,
    questionsTotal: 5,
    questionsAnswered: 5,
    evidenceCollected: 41,
    hoursSaved: 6.6,
    durationSeconds: 571,
  },
  sources: REMOTE_WORK_SOURCES,
  result: REMOTE_WORK_RESULT,
  report: { id: 'report-remote-work', saved: false },
});

const b2bCompleted = createCompleted({
  id: 'proj-b2b-pricing',
  title: 'B2B Pricing Strategies in an Economic Downturn',
  config: b2bConfig,
  createdAt: '2026-11-28T16:02:00.000Z',
  completedAt: '2026-11-28T16:08:00.000Z',
  metrics: {
    sourcesDiscovered: 14,
    sourcesAccepted: 11,
    questionsTotal: 4,
    questionsAnswered: 4,
    evidenceCollected: 26,
    hoursSaved: 4.2,
    durationSeconds: 334,
  },
  sources: B2B_PRICING_SOURCES,
  result: B2B_PRICING_RESULT,
  report: { id: 'report-b2b-pricing', saved: true },
});

function createInProgress(): { quantum: ResearchProject; telehealth: ResearchProject } {
  const quantumStart = new Date(Date.now() - 46 * 60_000).toISOString();
  const quantum = createBaseProject('proj-quantum-crypto', 'Quantum-Safe Cryptography Migration Roadmap', quantumConfig, quantumStart, 46);
  quantum.updatedAt = quantumStart;
  quantum.sources = generateSources(quantumConfig.topic, 6, quantumConfig, 4);
  quantum.metrics = {
    ...quantum.metrics,
    sourcesDiscovered: 19,
    sourcesAccepted: 13,
    questionsAnswered: 2,
    evidenceCollected: 22,
  };
  quantum.questions = quantum.questions.map((question, index) => ({
    ...question,
    status: index < 2 ? 'answered' : index === 2 ? 'investigating' : 'pending',
  }));
  quantum.plan = { ...quantum.plan, questions: quantum.questions };

  const telehealth = createBaseProject(
    'proj-telehealth',
    'Direct-to-Consumer Telehealth Economics',
    telehealthConfig,
    '2026-11-20T11:30:00.000Z',
    24,
  );
  telehealth.status = 'cancelled';
  telehealth.updatedAt = '2026-11-20T11:34:00.000Z';
  telehealth.sources = generateSources(telehealthConfig.topic, 3, telehealthConfig, 2);
  telehealth.metrics = {
    ...telehealth.metrics,
    sourcesDiscovered: 7,
    sourcesAccepted: 4,
    questionsAnswered: 1,
    evidenceCollected: 5,
  };
  telehealth.questions = telehealth.questions.map((question, index) => ({
    ...question,
    status: index === 0 ? 'answered' : index === 1 ? 'investigating' : 'pending',
  }));

  return { quantum, telehealth };
}

const inProgress = createInProgress();

export const MOCK_PROJECTS: ResearchProject[] = [
  inProgress.quantum,
  aiCompleted.project,
  smrCompleted.project,
  embeddedCompleted.project,
  remoteCompleted.project,
  b2bCompleted.project,
  inProgress.telehealth,
];

export const MOCK_REPORTS: Report[] = [
  aiCompleted.report,
  smrCompleted.report,
  b2bCompleted.report,
  embeddedCompleted.report,
  remoteCompleted.report,
];
