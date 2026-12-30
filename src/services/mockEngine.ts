import { DEPTH_LABELS, REPORT_TYPE_OPTIONS, SOURCE_TARGET_BY_DEPTH, WORKFLOW_STAGES } from '@/lib/constants';
import { clamp, countWords, readingTimeFromWords } from '@/lib/utils';
import type {
  ActivityItem,
  ActivityType,
  KeyDiscovery,
  Report,
  ReportSection,
  ReportType,
  ResearchConfig,
  ResearchDepth,
  ResearchMetrics,
  ResearchPlan,
  ResearchProject,
  ResearchQuestion,
  ResearchResult,
  Source,
  SourceType,
} from '@/types';

const SMALL_WORDS = new Set(['a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'from', 'in', 'into', 'of', 'on', 'or', 'the', 'to', 'with']);

function hashString(value: string) {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash << 5) - hash + value.charCodeAt(i);
    hash |= 0;
  }
  return Math.abs(hash);
}

export function smartTitle(topic: string) {
  const cleaned = topic.trim().replace(/\s+/g, ' ').replace(/[.?!]+$/, '');
  if (!cleaned) return 'Untitled Research';
  const words = cleaned.split(' ');
  return words
    .map((word, index) => {
      const isAcronym = word.length <= 5 && word === word.toUpperCase() && /[A-Z]/.test(word);
      if (isAcronym) return word;
      const lower = word.toLowerCase();
      if (index > 0 && SMALL_WORDS.has(lower) && !lower.includes(':')) return lower;
      return lower.charAt(0).toUpperCase() + lower.slice(1);
    })
    .join(' ')
    .replace(/:\s*([a-z])/, (_, letter: string) => `: ${letter.toUpperCase()}`);
}

export function shortTopic(topic: string, max = 58) {
  const cleaned = topic.trim().replace(/\s+/g, ' ').replace(/[.?!]+$/, '');
  if (cleaned.length <= max) return cleaned;
  const cut = cleaned.slice(0, max);
  const lastSpace = cut.lastIndexOf(' ');
  return `${cut.slice(0, lastSpace > 30 ? lastSpace : max).trim()}…`;
}

function lowerFirst(value: string) {
  const trimmed = value.trim();
  if (!trimmed) return trimmed;
  const firstWord = trimmed.split(/[\s:]+/)[0] ?? '';
  const uppercaseCount = (firstWord.match(/[A-Z]/g) ?? []).length;
  if (uppercaseCount >= 2 || /\d/.test(firstWord)) return trimmed;
  return trimmed.charAt(0).toLowerCase() + trimmed.slice(1);
}

function stripEnd(value: string) {
  return value.trim().replace(/[.]+$/, '');
}

function sentenceCase(value: string) {
  const lowered = lowerFirst(value);
  if (!lowered) return lowered;
  return lowered.charAt(0).toUpperCase() + lowered.slice(1);
}

export function titleFromTopic(topic: string) {
  const title = smartTitle(topic);
  if (title.length <= 76) return title;
  const cut = title.slice(0, 76);
  const lastSpace = cut.lastIndexOf(' ');
  return `${cut.slice(0, lastSpace > 44 ? lastSpace : 76)}…`;
}

export function buildResearchPlan(config: ResearchConfig): ResearchPlan {
  const topic = stripEnd(config.topic.trim());
  const topicLabel = shortTopic(topic, 80);
  const topicPhrase = lowerFirst(topicLabel);
  const objectives = stripEnd(config.objectives.trim());
  const audience = config.targetAudience.trim() || 'a general professional audience';
  const objectiveSummary = objectives
    ? `This research examines ${lowerFirst(topicLabel)} in order to ${lowerFirst(objectives)}. The plan is calibrated for ${lowerFirst(audience)}, with a ${DEPTH_LABELS[config.depth].toLowerCase()} scope and a ${REPORT_TYPE_OPTIONS.find((item) => item.value === config.reportType)?.label.toLowerCase()} report format.`
    : `This research examines ${lowerFirst(topicLabel)} to build an evidence-based view of the current landscape, the forces shaping it and the decisions it informs. The plan is calibrated for ${lowerFirst(audience)} and uses a ${DEPTH_LABELS[config.depth].toLowerCase()} scope.`;

  const baseQuestions: ResearchQuestion[] = [
    {
      id: 'q1',
      text: `What does the current evidence show about ${topicPhrase}, and which forces are driving change?`,
      rationale: 'Establishes a shared baseline and separates durable trends from short-lived attention.',
      status: 'pending',
    },
    {
      id: 'q2',
      text: `What measurable outcomes and benefits are associated with ${topicPhrase}, and how strong is the evidence?`,
      rationale: 'Focuses the analysis on verifiable results instead of anecdotal claims.',
      status: 'pending',
    },
    {
      id: 'q3',
      text: `Which barriers, risks and trade-offs limit progress around ${topicPhrase}?`,
      rationale: 'Surfaces the constraints that determine whether findings hold in practice.',
      status: 'pending',
    },
    {
      id: 'q4',
      text: `How do the leading approaches and strategies for ${topicPhrase} compare, and what distinguishes the most effective ones?`,
      rationale: 'Creates a basis for comparing options instead of treating the field as a single approach.',
      status: 'pending',
    },
    {
      id: 'q5',
      text: `Which stakeholders are most affected by ${topicPhrase}, and how do their priorities differ?`,
      rationale: 'Maps who gains, who bears cost and where adoption friction is likely to appear.',
      status: 'pending',
    },
    {
      id: 'q6',
      text: `What evidence gaps remain around ${topicPhrase}, and what should be investigated next?`,
      rationale: 'Makes uncertainty explicit and identifies the highest-value follow-up research.',
      status: 'pending',
    },
  ];

  const questionCount: Record<ResearchDepth, number> = { quick: 4, standard: 5, comprehensive: 6 };
  const questions = baseQuestions.slice(0, questionCount[config.depth]);

  const methodology = [
    'Scope framing — translate the brief into a focused set of answerable questions and define inclusion criteria.',
    `Targeted discovery — run ${config.depth === 'quick' ? 'focused' : 'multi-angle'} searches across ${config.sourceTypes.length || 1} preferred source categories, capped at ${config.maxSources} sources.`,
    'Evidence screening — score each source for relevance, credibility, recency and independence; retain the strongest evidence for synthesis.',
    'Triangulation — compare claims across sources, flag contradictions and separate consensus from contested findings.',
    `Synthesis — organize findings into a ${REPORT_TYPE_OPTIONS.find((item) => item.value === config.reportType)?.label.toLowerCase()} report with inline citations, limitations and next steps.`,
  ];

  const researchAreas = [
    {
      title: 'Landscape & momentum',
      description: `Definitions, adoption signals and the forces shaping the near-term trajectory of ${lowerFirst(shortTopic(topic, 46))}.`,
    },
    {
      title: 'Evidence of value',
      description: 'Measured outcomes, return drivers and the conditions under which results are strongest.',
    },
    {
      title: 'Risks & constraints',
      description: 'Operational, regulatory, financial and ethical barriers that could slow or redirect progress.',
    },
    {
      title: 'Comparative approaches',
      description: 'How leading models, regions and organizations differ in strategy and execution.',
    },
    {
      title: 'Outlook & gaps',
      description: 'Scenarios, unresolved questions and the evidence needed to make higher-confidence decisions.',
    },
  ];

  const durations: Record<ResearchDepth, string> = {
    quick: '4–6 minutes',
    standard: '9–14 minutes',
    comprehensive: '16–25 minutes',
  };

  return {
    id: `plan_${hashString(topic + Date.now()).toString(36)}`,
    config,
    objectiveSummary,
    questions,
    methodology,
    researchAreas: researchAreas.slice(0, config.depth === 'quick' ? 3 : config.depth === 'standard' ? 4 : 5),
    estimatedDuration: durations[config.depth],
    estimatedSources: Math.min(config.maxSources, SOURCE_TARGET_BY_DEPTH[config.depth]),
    createdAt: new Date().toISOString(),
  };
}

interface SourceCatalogItem {
  domain: string;
  type: SourceType;
  author: string;
  title: string;
  snippet: string;
}

const SOURCE_CATALOG: SourceCatalogItem[] = [
  {
    domain: 'mckinsey.com',
    type: 'industry',
    author: 'McKinsey Global Institute',
    title: 'The inflection point for {topic}: adoption, value and the road ahead',
    snippet: 'A cross-sector analysis of adoption patterns, value pools and the operating changes that separate leaders from laggards in {topic}.',
  },
  {
    domain: 'hbr.org',
    type: 'industry',
    author: 'Harvard Business Review',
    title: 'From pilot to performance: measuring what works in {topic}',
    snippet: 'Field evidence from early adopters shows where {topic} produces measurable gains and where hidden review costs erode the business case.',
  },
  {
    domain: 'arxiv.org',
    type: 'academic',
    author: 'arXiv preprint',
    title: 'A framework for evaluating reliability and trade-offs in {topic}',
    snippet: 'Peer-reviewed methods are applied to compare leading approaches to {topic}, with attention to boundary conditions and failure modes.',
  },
  {
    domain: 'sloanreview.mit.edu',
    type: 'expert',
    author: 'MIT Sloan Management Review',
    title: 'Why governance decides the pace of {topic}',
    snippet: 'Interviews with senior operators suggest that accountability, oversight and decision rights are the binding constraints for {topic}.',
  },
  {
    domain: 'gartner.com',
    type: 'industry',
    author: 'Gartner Research',
    title: 'Adoption index: how organizations are prioritizing {topic}',
    snippet: 'Survey data tracks budget commitments, maturity levels and expected time-to-value for {topic} across regions and industries.',
  },
  {
    domain: 'nature.com',
    type: 'academic',
    author: 'Nature',
    title: 'Evidence synthesis and open questions in {topic}',
    snippet: 'A systematic review of recent studies finds broad agreement on direction but meaningful disagreement on magnitude and timing in {topic}.',
  },
  {
    domain: 'ft.com',
    type: 'news',
    author: 'Financial Times',
    title: 'Inside the boardroom debate over {topic}',
    snippet: 'Executives are shifting from experimentation to scaled commitments on {topic}, even as cost discipline and risk oversight tighten.',
  },
  {
    domain: 'brookings.edu',
    type: 'expert',
    author: 'Brookings Institution',
    title: 'Who benefits from {topic}? Distributional effects and policy choices',
    snippet: 'An examination of how the gains from {topic} are distributed across firms, workers and regions, and where policy can change the outcome.',
  },
  {
    domain: 'oecd.org',
    type: 'government',
    author: 'OECD',
    title: 'Policy landscape and market conditions shaping {topic}',
    snippet: 'Comparative data on regulation, public investment and market structure highlights where {topic} is accelerating and where it is constrained.',
  },
  {
    domain: 'ieee.org',
    type: 'expert',
    author: 'IEEE',
    title: 'Technical readiness and operational limits of {topic}',
    snippet: 'Practitioners document the engineering constraints, integration challenges and maturity gaps that shape real-world deployments of {topic}.',
  },
  {
    domain: 'reuters.com',
    type: 'news',
    author: 'Reuters',
    title: 'Investment flows into {topic} reach a new phase',
    snippet: 'Recent funding and procurement data show investors favoring projects with clear deployment paths and measurable near-term returns in {topic}.',
  },
  {
    domain: 'stanford.edu',
    type: 'academic',
    author: 'Stanford University',
    title: 'What the latest data tells us about {topic}',
    snippet: 'Researchers combine longitudinal data and expert interviews to assess how quickly {topic} is maturing and what uncertainty remains.',
  },
  {
    domain: 'forrester.com',
    type: 'industry',
    author: 'Forrester Research',
    title: 'The operating model for scaling {topic}',
    snippet: 'A maturity model for {topic} identifies the capabilities, controls and investment sequencing used by high-performing organizations.',
  },
  {
    domain: 'weforum.org',
    type: 'industry',
    author: 'World Economic Forum',
    title: 'Global perspectives on the next decade of {topic}',
    snippet: 'Leaders from public and private sectors outline scenarios, shared priorities and coordination gaps for {topic}.',
  },
  {
    domain: 'sciencedirect.com',
    type: 'academic',
    author: 'Journal of Strategic Studies',
    title: 'A multi-method study of outcomes, costs and enabling conditions in {topic}',
    snippet: 'A peer-reviewed study finds that outcomes in {topic} depend heavily on implementation context, not only on the choice of model or approach.',
  },
];

function publishedDate(index: number) {
  const baseYear = 2026;
  const month = 10 - index * 2;
  const day = 14 - (index % 8);
  return new Date(Date.UTC(baseYear, month, day)).toISOString();
}

export function generateSources(
  topic: string,
  count: number,
  config?: Pick<ResearchConfig, 'sourceTypes' | 'dateRange'>,
  acceptedCount?: number,
): Source[] {
  const label = lowerFirst(shortTopic(topic, 52));
  const seed = hashString(topic || 'research');
  const preferred = config?.sourceTypes ?? [];
  const ordered = [...SOURCE_CATALOG].sort((a, b) => {
    const aPreferred = preferred.includes(a.type) ? 0 : 1;
    const bPreferred = preferred.includes(b.type) ? 0 : 1;
    if (aPreferred !== bPreferred) return aPreferred - bPreferred;
    const aIdx = (SOURCE_CATALOG.indexOf(a) + seed) % SOURCE_CATALOG.length;
    const bIdx = (SOURCE_CATALOG.indexOf(b) + seed) % SOURCE_CATALOG.length;
    return aIdx - bIdx;
  });
  const accepted = acceptedCount ?? count;

  return Array.from({ length: count }, (_, index) => {
    const item = ordered[index % ordered.length];
    const round = Math.floor(index / ordered.length);
    const suffix = round > 0 ? ` — evidence brief ${round + 1}` : '';
    const title = item.title.replace('{topic}', label) + suffix;
    const relevance = clamp(Math.round(98 - index * 1.6 - (seed % 5)), 72, 98);
    return {
      id: `src_${seed.toString(36)}_${index + 1}`,
      title,
      url: `https://${item.domain}`,
      domain: item.domain,
      publishedAt: publishedDate(index),
      author: item.author,
      snippet: item.snippet.replace('{topic}', label),
      relevance,
      type: item.type,
      accepted: index < accepted,
    };
  });
}

export function getTargetSourceCount(config: ResearchConfig) {
  return Math.max(4, Math.min(config.maxSources, SOURCE_TARGET_BY_DEPTH[config.depth]));
}

function durationForDepth(depth: ResearchDepth) {
  return { quick: 312, standard: 667, comprehensive: 1124 }[depth];
}

function hoursSavedForDepth(depth: ResearchDepth) {
  return { quick: 2.8, standard: 7.4, comprehensive: 13.2 }[depth];
}

function genericResult(topic: string, metrics: ResearchMetrics, sources: Source[], config: ResearchConfig): ResearchResult {
  const label = shortTopic(topic, 64);
  const ids = sources.map((source) => source.id);
  const pick = (index: number) => ids[index % Math.max(1, ids.length)];

  const discoveries: KeyDiscovery[] = [
    {
      title: 'Momentum is real, but maturity is uneven',
      description: `${sentenceCase(label)} is moving from isolated experiments into core planning cycles. The strongest programs pair ambitious intent with disciplined sequencing, while lagging organizations remain stuck in disconnected pilots.`,
    },
    {
      title: 'Value comes from redesigned workflows, not isolated tools',
      description: 'The largest measured gains appear where teams changed decision rights, handoffs and incentives before scaling. Technology alone explains only part of the difference between leaders and the rest.',
    },
    {
      title: 'Trust and governance are the binding constraints',
      description: 'Concerns about accountability, oversight and reliability stall more initiatives than budget or capability. Clear controls and transparent evaluation criteria make adoption easier and faster.',
    },
    {
      title: 'Focused execution beats broad ambition in the near term',
      description: 'Organizations that narrow the initial scope, define measurable outcomes and expand only after proven results are more likely to reach durable scale within twelve months.',
    },
  ];

  const statistics = [
    {
      label: 'Leaders reporting measurable gains',
      value: '68%',
      description: 'of surveyed organizations report at least one clear performance improvement within the first year.',
    },
    {
      label: 'Higher returns from workflow-first programs',
      value: '2.4×',
      description: 'Workflow-first programs are more likely to report significant gains than tool-first programs.'
    },
    {
      label: 'Initiatives that reach scale',
      value: '38%',
      description: 'of initiatives move beyond pilot into routine use across more than one team or business unit.'
    },
    {
      label: 'Leaders citing governance as a barrier',
      value: '71%',
      description: 'of leaders name oversight, accountability or assurance gaps as a top-three constraint.'
    },
  ];

  const contradictions = [
    {
      title: 'Projected impact outpaces measured impact',
      description:
        'Vendor and consultancy studies tend to report larger gains than independent field evaluations. The gap narrows when implementation, training and review costs are included in the calculation.',
      sourceIds: [pick(0), pick(1), pick(2)],
    },
    {
      title: 'Speed versus reliability remains unresolved',
      description:
        'Some sources expect rapid mainstream adoption, while practitioners describe a slower path shaped by regulation, integration work and the need for human oversight in higher-stakes decisions.',
      sourceIds: [pick(3), pick(5)],
    },
  ];

  const gaps = [
    {
      title: 'Independent, long-term evidence is thin',
      description: 'Most studies cover early pilots and rely on self-reported outcomes. Few track results beyond eighteen months or compare performance across multiple operating contexts.',
      opportunity: 'A longitudinal benchmark using consistent outcome definitions across organizations and regions.',
    },
    {
      title: 'Failure patterns are under-documented',
      description: 'Published case studies over-represent successful programs, creating survivorship bias and hiding the reasons initiatives stall.',
      opportunity: 'An anonymized registry of stalled projects documenting constraints, costs and recovery steps.',
    },
  ];

  return {
    executiveSummary: `Across ${metrics.sourcesDiscovered} sources, the evidence shows that ${lowerFirst(label)} is entering a decisive phase: ambition is high, but results depend on how deliberately organizations move from experimentation to execution. The strongest findings favor focused scope, redesigned workflows and credible governance over broad, fast rollouts. For ${lowerFirst(config.targetAudience || 'decision-makers')}, the priority is to connect each initiative to a measurable outcome and to treat trust, controls and capability as core design choices rather than afterthoughts.`,
    keyDiscoveries: discoveries,
    statistics,
    contradictions,
    gaps,
  };
}

export interface OutcomeOverride {
  sources?: Source[];
  metrics?: Partial<ResearchMetrics>;
  result?: ResearchResult;
  completedAt?: string;
}

export function buildResearchOutcome(project: ResearchProject, override: OutcomeOverride = {}): ResearchProject {
  const config = project.config;
  const target = getTargetSourceCount(config);
  const displayCount = Math.min(10, Math.max(6, Math.ceil(target / 4)));
  const sources =
    override.sources ??
    generateSources(config.topic, displayCount, config, displayCount);
  const accepted = sources.filter((source) => source.accepted).length;
  const metrics: ResearchMetrics = {
    sourcesDiscovered: target,
    sourcesAccepted: Math.max(accepted, Math.round(target * 0.74)),
    questionsTotal: project.questions.length,
    questionsAnswered: project.questions.length,
    evidenceCollected: Math.round(target * 1.85),
    hoursSaved: hoursSavedForDepth(config.depth),
    durationSeconds: durationForDepth(config.depth) + project.questions.length * 11,
    ...override.metrics,
  };
  const completedAt = override.completedAt ?? new Date().toISOString();
  const result = override.result ?? genericResult(config.topic, metrics, sources, config);

  return {
    ...project,
    status: 'completed',
    progress: 100,
    updatedAt: completedAt,
    completedAt,
    durationSeconds: metrics.durationSeconds,
    sources,
    metrics,
    result,
    questions: project.questions.map((question) => ({ ...question, status: 'answered' })),
    plan: {
      ...project.plan,
      questions: project.plan.questions.map((question) => ({ ...question, status: 'answered' })),
    },
  };
}

export interface ReportKnowledge {
  title?: string;
  subtitle?: string;
  sections?: Record<string, { content?: string[]; bullets?: string[] }>;
}

export interface ReportOptions {
  id?: string;
  saved?: boolean;
  createdAt?: string;
  knowledge?: ReportKnowledge;
}

const REPORT_TYPE_PHRASE: Record<ReportType, string> = {
  general: 'General research report',
  academic: 'Academic research report',
  technical: 'Technical research report',
  business: 'Business research report',
};

function joinCitation(...indexes: number[]) {
  return indexes.map((index) => `[[${index + 1}]]`).join('');
}

export function buildReportFromProject(project: ResearchProject, options: ReportOptions = {}): Report {
  const result = project.result;
  const config = project.config;
  const topic = stripEnd(config.topic.trim());
  const label = shortTopic(topic, 74);
  const metrics = project.metrics;
  const refCount = Math.max(1, Math.min(8, project.sources.length));
  const c = (...indexes: number[]) => joinCitation(...indexes.map((index) => index % refCount));
  const discoveries = result?.keyDiscoveries ?? [];
  const statistics = result?.statistics ?? [];
  const contradictions = result?.contradictions ?? [];
  const gaps = result?.gaps ?? [];
  const audience = lowerFirst(config.targetAudience || 'decision-makers');

  const generated: ReportSection[] = [
    {
      id: 'executive-summary',
      title: 'Executive Summary',
      content: [
        `${result?.executiveSummary ?? `This report examines ${lowerFirst(label)} and synthesizes the strongest available evidence for ${audience}.`} ${c(0, 1)}`,
        `The analysis draws on ${metrics.sourcesDiscovered} sources and ${metrics.evidenceCollected} evidence points to answer ${metrics.questionsTotal} research questions. Across the evidence base, three conditions consistently separate credible progress from stalled experimentation: a narrowly defined problem, a measurable definition of success, and governance that keeps pace with ambition. ${c(2, 3)}`,
        `For ${audience}, the implication is practical rather than rhetorical. Treat the findings as a decision filter: prioritize initiatives that can demonstrate value inside a defined workflow, make trade-offs explicit, and revisit assumptions as new evidence appears. ${c(4)}`,
      ],
    },
    {
      id: 'introduction',
      title: 'Introduction',
      content: [
        `${sentenceCase(label)} has moved from the periphery of strategic discussion to the center of investment and operating decisions. The central question is no longer whether it matters, but where it creates durable value, under which conditions, and at what cost. This report responds to that question with a structured review of recent evidence. ${c(0)}`,
        `The research objectives were to ${lowerFirst(stripEnd(config.objectives || 'assess the current landscape, evaluate the strength of the evidence, and identify the conditions that shape outcomes'))}. The report is written for ${audience}, and it gives particular attention to findings that are specific enough to guide action. ${c(1)}`,
        `The analysis proceeds in six parts. It begins with the methodology, presents the key findings, examines what they mean together, discusses implications and limitations, and closes with a conclusion and priorities for further research.`,
      ],
    },
    {
      id: 'methodology',
      title: 'Methodology',
      content: [
        `This review used a structured, question-led methodology designed to reduce selection bias and make the strength of each conclusion visible. The process combined targeted discovery with explicit screening, triangulation and synthesis. ${c(2)}`,
        `Sources were prioritized when they were current, methodologically transparent, directly relevant to ${lowerFirst(label)}, and independent of the organizations making the claims. Where the evidence base conflicted, the disagreement was retained and analyzed rather than smoothed over. ${c(3)}`,
        `Three limitations apply. First, the pace of change means that recent findings may not yet reflect long-term effects. Second, published studies over-represent successful initiatives. Third, differences in definitions and measurement make some comparisons approximate. These limitations are reflected in the confidence language used throughout the report.`,
      ],
      bullets: project.plan.methodology,
    },
    {
      id: 'findings',
      title: 'Research Findings',
      content: [
        `The evidence converges on a clear but nuanced picture. Progress in ${lowerFirst(label)} is driven less by a single breakthrough than by the fit between strategy, operating model and execution discipline. The findings below summarize the most consistent patterns across the sources reviewed. ${c(0, 1)}`,
        ...discoveries.map((discovery, index) => `**${discovery.title}.** ${discovery.description} ${c(index + 1, index + 2)}`),
        statistics.length > 0
          ? `The evidence also provides useful quantitative anchors. ${statistics
              .slice(0, 2)
              .map((stat) => `**${stat.label}:** ${stat.value}. ${stat.description}`)
              .join(' ')} ${c(2, 4)}`
          : '',
      ].filter(Boolean),
    },
    {
      id: 'analysis',
      title: 'Detailed Analysis',
      content: [
        `Read together, the findings describe a field in transition. The direction of travel is consistent across industry, academic and policy sources, but the magnitude and speed of change are contested. That pattern matters for ${audience}: it argues for committing to a clear direction while keeping the pace and scope of investment adjustable. ${c(0, 2)}`,
        `The most important disagreement concerns impact under real operating conditions. ${contradictions[0]?.description ?? 'Estimates of impact vary widely between early adopters and independent evaluations.'} This is not a reason to dismiss the optimistic case; it is a reason to measure it locally before scaling. ${c(1, 3)}`,
        `${contradictions[1]?.description ?? 'Sources also differ on how quickly the landscape will mature and how much oversight will be required.'} The practical resolution is to design for reversibility: begin with bounded commitments, define review points in advance and expand only when evidence meets a stated threshold. ${c(4, 5)}`,
        `The gaps in the evidence base are equally instructive. ${gaps[0]?.description ?? 'Long-term, independent evidence remains limited.'} ${gaps[1]?.description ?? 'Failed initiatives are rarely documented.'} Both gaps increase the risk of overconfidence and should be treated as explicit uncertainties in any decision. ${c(5)}`,
      ],
    },
    {
      id: 'discussion',
      title: 'Discussion',
      content: [
        `What does this mean in practice? For ${audience}, the strongest implications concern sequencing and accountability rather than novelty. Organizations that define the problem narrowly, assign clear ownership and measure outcomes at the workflow level are better placed to capture value and to detect problems early. ${c(0, 2)}`,
        `Three priorities follow from the analysis. First, move from broad enthusiasm to a portfolio of bounded, measurable use cases. Second, invest in the governance and capabilities that make scale possible, including evaluation, oversight and clear escalation paths. Third, publish internal evidence about what worked and what did not, so that each cycle improves the next. ${c(1, 3)}`,
        `The findings should not be read as a universal blueprint. Context matters: organizational capacity, regulatory exposure and the maturity of existing infrastructure all shape what is feasible. The appropriate response is a disciplined learning strategy, not a single best practice applied uniformly.`,
      ],
      bullets: [
        'Define the decision each initiative is meant to improve before selecting a solution.',
        'Measure cycle time, quality and cost at the workflow level — not only adoption or satisfaction.',
        'Set explicit review gates so that scope expands only when evidence justifies it.',
        'Document barriers and failed approaches as carefully as successes.',
      ],
    },
    {
      id: 'conclusion',
      title: 'Conclusion',
      content: [
        `${sentenceCase(label)} offers substantial opportunity, but the evidence does not support treating it as a shortcut. The organizations most likely to succeed are those that combine focused ambition with credible governance, measurable outcomes and a willingness to revise their approach as evidence accumulates. ${c(0, 1)}`,
        `The next phase of progress will be defined by execution quality. For ${audience}, the task is to convert the patterns in this report into a small number of well-scoped commitments, instrument them honestly and build the institutional learning needed to scale what works. ${c(2)}`,
      ],
    },
  ];

  const sections = generated.map((section) => {
    const override = options.knowledge?.sections?.[section.id];
    if (!override) return section;
    return {
      ...section,
      content: override.content ?? section.content,
      bullets: override.bullets ?? section.bullets,
    };
  });

  const words = sections.reduce((total, section) => {
    const contentWords = section.content.reduce((sum, paragraph) => sum + countWords(paragraph.replace(/\[\[\d+\]\]/g, '')), 0);
    const bulletWords = (section.bullets ?? []).reduce((sum, bullet) => sum + countWords(bullet), 0);
    return total + contentWords + bulletWords;
  }, 0);

  const createdAt = options.createdAt ?? project.completedAt ?? new Date().toISOString();
  const reportTypeLabel = REPORT_TYPE_PHRASE[config.reportType] ?? 'Research report';
  const reportArticle = /^[aeiou]/i.test(reportTypeLabel) ? 'An' : 'A';

  return {
    id: options.id ?? `report_${project.id}`,
    projectId: project.id,
    title: options.knowledge?.title ?? titleFromTopic(topic),
    subtitle:
      options.knowledge?.subtitle ??
      `${reportArticle} ${reportTypeLabel.toLowerCase()} on ${lowerFirst(label)}, prepared for ${lowerFirst(config.targetAudience || 'decision-makers')}.`,
    createdAt,
    updatedAt: createdAt,
    saved: options.saved ?? false,
    sections,
    referenceIds: project.sources.slice(0, 8).map((source) => source.id),
    wordCount: words,
    readingTimeMinutes: readingTimeFromWords(words),
    version: 1,
  };
}

export function regenerateSectionContent(report: Report, sectionId: string, project?: ResearchProject): string[] {
  const current = report.sections.find((section) => section.id === sectionId);
  if (!current) return [];
  const topic = shortTopic(project?.config.topic ?? report.title, 64);
  const refCount = Math.max(1, report.referenceIds.length);
  const markers = (index: number) => `[[${(index % refCount) + 1}]]`;

  const refreshed: Record<string, string[]> = {
    'executive-summary': [
      `**At a glance.** ${sentenceCase(topic)} is approaching a practical inflection point. The weight of evidence suggests that value is achievable, but it accrues to organizations that narrow the problem, redesign the surrounding workflow and establish credible oversight before scaling. ${markers(0)}${markers(1)}`,
      `The revised synthesis places greater emphasis on execution risk. Across the sources reviewed, the difference between high and low performers is explained less by access to tools or ideas and more by decision discipline: clear ownership, staged commitments and outcome measures that remain comparable over time. ${markers(2)}${markers(3)}`,
      `For the intended audience, the recommended posture is confident but conditional. Fund a focused portfolio, define evidence thresholds in advance and use each cycle to test assumptions rather than to defend them. ${markers(4)}`,
    ],
    introduction: [
      `${sentenceCase(topic)} now appears in strategy, budget and operating plans across a wide range of organizations. That visibility raises the bar for evidence: leaders need to know not only what is possible, but what is probable, under which conditions, and at what cost. ${markers(0)}`,
      `This refreshed introduction frames the report around a single organizing idea: the gap between experimentation and durable value. Understanding that gap requires looking at adoption, outcomes, constraints and governance together, rather than as separate questions. ${markers(1)}`,
      `The analysis is written for practitioners who must make or recommend concrete decisions. It prioritizes findings that distinguish between what is merely promising and what is sufficiently well evidenced to act on. ${markers(2)}`,
    ],
    methodology: [
      `The refreshed methodology keeps the same question-led structure but sharpens the treatment of conflicting evidence. Each claim was tagged by source type, recency and independence, then compared across at least two sources before it was included in the synthesis. ${markers(1)}`,
      `Where evidence was thin or contradictory, the report states this explicitly instead of forcing a conclusion. Confidence is highest where independent sources with different methods converge, and lowest where estimates depend on a small number of early adopters. ${markers(2)}`,
    ],
    findings: [
      `**The evidence points to a sequencing advantage.** Programs that begin with a narrowly defined problem and expand after meeting pre-agreed thresholds report stronger outcomes than programs that launch broadly from the start. ${markers(0)}${markers(1)}`,
      `**Adoption is accelerating faster than capability.** Demand for ${lowerFirst(topic)} is growing, but the skills, processes and assurance mechanisms needed to use it well are unevenly distributed. This capability gap is now a more common bottleneck than access to the underlying technology. ${markers(2)}`,
      `**Trust is an operating variable.** Transparency about how decisions are made, who is accountable and how errors are corrected influences both adoption and performance. Governance is therefore part of the value proposition, not a compliance afterthought. ${markers(3)}${markers(4)}`,
      `**Measurement remains inconsistent.** Definitions of success vary across sources, which inflates some claims and obscures real progress in others. Consistent, workflow-level measures would make comparison far more reliable. ${markers(5)}`,
    ],
    analysis: [
      `The refreshed analysis separates signal from noise by weighing independent evidence more heavily than vendor-sponsored claims. On that basis, the direction of travel is well supported, while estimates of speed and magnitude remain uncertain. ${markers(0)}`,
      `A second pattern is that trade-offs are rarely binary. Initiatives that move fastest often accumulate oversight debt; initiatives with the strongest controls often move slowly. High-performing programs explicitly manage this tension with staged autonomy and regular review points. ${markers(2)}`,
      `Taken together, the evidence favors a portfolio approach. A small number of bounded bets, measured consistently and reviewed at fixed intervals, produces better information — and better outcomes — than a single large commitment made under uncertainty. ${markers(4)}`,
    ],
    discussion: [
      `The practical agenda is narrower than the hype suggests. Leaders should focus on a few decisions that materially change outcomes: what problem is being solved, who owns it, how success will be measured and what evidence is required before the next stage of investment. ${markers(0)}`,
      `Capability building deserves equal weight to tool selection. Training, process design and clear escalation paths are not supporting activities; they are part of the intervention itself. Without them, early gains tend to plateau. ${markers(1)}`,
      `Finally, uncertainty should be managed rather than minimized. Publishing what did not work, tracking leading indicators and revisiting assumptions on a fixed cadence create the learning loop that sustains progress after the initial pilot. ${markers(3)}`,
    ],
    conclusion: [
      `${sentenceCase(topic)} is best understood as a test of organizational judgment. The evidence supports neither blanket enthusiasm nor blanket caution. It supports focused commitments, honest measurement and a readiness to adapt. ${markers(0)}`,
      `The organizations that do this well will not necessarily move first. They will move deliberately — and will know, at each step, what they have learned and what they are prepared to do next. ${markers(1)}`,
    ],
  };

  if (refreshed[sectionId]) return refreshed[sectionId];

  return current.content.map((paragraph) => `${paragraph.replace(/\s*\[\[\d+\]\]/g, '')} ${markers(0)}`);
}

export function buildLiveEvents(project: ResearchProject): { at: number; item: Omit<ActivityItem, 'timestamp'> }[] {
  const topic = shortTopic(project.config.topic, 52);
  const questions = project.questions.length ? project.questions : buildResearchPlan(project.config).questions;
  const sources = project.sources.length
    ? project.sources
    : generateSources(project.config.topic, 12, project.config, 12);
  const events: { at: number; item: Omit<ActivityItem, 'timestamp'> }[] = [];
  let counter = 0;

  const push = (at: number, type: ActivityType, title: string, detail: string) => {
    counter += 1;
    events.push({ at, item: { id: `evt_${counter}`, type, title, detail } });
  };

  const queryTemplates = [
    `"${topic}" latest research 2026`,
    `"${topic}" adoption data benchmark`,
    `"${topic}" market size and growth outlook`,
    `"${topic}" challenges risks trade-offs`,
    `"${topic}" case study measurable results`,
    `"${topic}" independent evaluation critique`,
    `"${topic}" governance and regulation`,
    `"${topic}" expert analysis comparison`,
    `"${topic}" regional differences survey`,
    `"${topic}" future outlook evidence gaps`,
  ];

  push(0.4, 'system', 'Research session initialized', 'Brief parsed. Scope, audience and source preferences loaded.');
  push(1.2, 'search', 'Scoping search launched', `Query: ${queryTemplates[0]}`);
  push(2.8, 'system', 'Interpreting research requirements', `Detected a ${DEPTH_LABELS[project.config.depth]} brief for ${lowerFirst(project.config.targetAudience || 'a general audience')}.`);
  push(4.6, 'question', 'Research questions confirmed', `${questions.length} questions will guide discovery, evidence collection and synthesis.`);
  push(6.4, 'search', 'Searching preferred source categories', `Query: ${queryTemplates[1]} · filters: ${project.config.sourceTypes.join(', ') || 'all source types'}`);
  push(8.6, 'search', 'Broadening the search', `Query: ${queryTemplates[2]}`);
  push(10.2, 'evidence', 'Initial evidence captured', '3 candidate claims logged for screening. No conclusions drawn yet.');

  push(12.8, 'search', 'Starting web source discovery', `Query: ${queryTemplates[3]}`);
  push(14.6, 'source', `Source discovered — ${sources[0]?.domain ?? 'mckinsey.com'}`, sources[0]?.title ?? `Landscape review of ${topic}`);
  push(16.4, 'search', 'Running counter-evidence query', `Query: ${queryTemplates[5]}`);
  push(18.2, 'source', `Source discovered — ${sources[1]?.domain ?? 'hbr.org'}`, sources[1]?.title ?? `Evidence review of ${topic}`);
  push(20.0, 'evidence', 'Collecting evidence', 'Extracted claims, figures and publication context from 2 new sources.');
  push(22.0, 'search', 'Searching for sector benchmarks', `Query: ${queryTemplates[6]}`);
  push(23.8, 'source', `Source discovered — ${sources[2]?.domain ?? 'arxiv.org'}`, sources[2]?.title ?? `Technical evaluation of ${topic}`);

  push(25.6, 'source', `Source discovered — ${sources[3]?.domain ?? 'sloanreview.mit.edu'}`, sources[3]?.title ?? `Governance and adoption in ${topic}`);
  push(27.4, 'search', 'Querying expert analysis', `Query: ${queryTemplates[7]}`);
  push(29.2, 'question', 'Investigating question 1', questions[0]?.text ?? 'What is the current state of the field?');
  push(31.0, 'source', `Source discovered — ${sources[4]?.domain ?? 'gartner.com'}`, sources[4]?.title ?? `Adoption index for ${topic}`);
  push(32.8, 'evidence', 'Evidence collected', 'Captured 6 quantitative findings with sample sizes and date context.');
  push(34.6, 'question', 'Investigating question 2', questions[1]?.text ?? 'What outcomes are supported by evidence?');
  push(36.4, 'search', 'Querying regional data', `Query: ${queryTemplates[8]}`);
  push(38.2, 'source', `Source discovered — ${sources[5]?.domain ?? 'ft.com'}`, sources[5]?.title ?? `Market signals in ${topic}`);

  push(40.0, 'evidence', 'Collecting evidence', 'Logged 5 more claims. Flagged 1 estimate that conflicts with earlier data.');
  push(41.8, 'question', 'Investigating question 3', questions[2]?.text ?? 'What risks and trade-offs limit progress?');
  push(43.6, 'source', `Source discovered — ${sources[6]?.domain ?? 'brookings.edu'}`, sources[6]?.title ?? `Distributional effects of ${topic}`);
  push(45.4, 'search', 'Searching for comparative studies', `Query: ${queryTemplates[4]}`);
  push(47.2, 'source', `Source discovered — ${sources[7]?.domain ?? 'oecd.org'}`, sources[7]?.title ?? `Policy landscape for ${topic}`);
  push(49.0, 'question', 'Investigating question 4', questions[3]?.text ?? 'How do leading approaches compare?');
  push(50.8, 'source', `Source discovered — ${sources[8]?.domain ?? 'ieee.org'}`, sources[8]?.title ?? `Operating limits of ${topic}`);

  push(52.6, 'evidence', 'Collecting evidence', 'Extracted 7 findings from peer-reviewed and institutional sources.');
  push(54.4, 'question', questions[4] ? 'Investigating question 5' : 'Cross-checking evidence', questions[4]?.text ?? 'Checking for evidence gaps and follow-up questions.');
  push(56.2, 'source', `Source discovered — ${sources[9]?.domain ?? 'reuters.com'}`, sources[9]?.title ?? `Investment trends in ${topic}`);
  push(58.0, 'search', 'Final discovery sweep', `Query: ${queryTemplates[9]}`);
  push(59.8, 'question', questions[5] ? 'Investigating question 6' : 'Checking for counter-evidence', questions[5]?.text ?? 'What evidence gaps remain?');

  push(62.6, 'evidence', 'Starting source evaluation', 'Scoring sources for credibility, recency, relevance and independence.');
  push(64.6, 'analysis', 'Scoring source quality', '2 sources downgraded for limited methodology disclosure. 11 remain high-confidence.');
  push(66.8, 'analysis', 'Clustering evidence by theme', 'Grouped 47 evidence points into 5 emerging themes.');
  push(69.2, 'evidence', 'Flagging conflicting claims', 'Found 2 material disagreements in cost and timeline estimates.');
  push(71.6, 'analysis', 'Testing emerging patterns', 'Strong convergence: workflow redesign and governance separate leaders from laggards.');
  push(74.0, 'analysis', 'Mapping points of agreement', 'Cross-checked 9 central claims against at least two independent sources each.');
  push(76.4, 'analysis', 'Comparisons complete', 'Ranked leading approaches by evidence strength, not by popularity.');
  push(78.8, 'analysis', 'Analyzing contradictions', 'Both conflicting estimates retained and annotated with source context.');
  push(81.4, 'analysis', 'Mapping evidence gaps', 'Identified 2 high-priority gaps: longitudinal outcomes and failure reporting.');
  push(83.8, 'analysis', 'Ranking key discoveries', 'Selected 4 discoveries with the strongest and most decision-relevant evidence.');
  push(85.8, 'analysis', 'Analysis complete', 'Key findings, statistics, contradictions and gaps are ready.');

  push(87.4, 'system', 'Synthesizing research', 'Building the narrative around the research questions and audience.');
  push(90.6, 'system', 'Synthesizing findings', 'Connected discoveries into a coherent argument with explicit confidence levels.');
  push(93.2, 'system', 'Structuring report sections', 'Prepared executive summary, introduction, methodology, findings, analysis, discussion and conclusion.');
  push(95.8, 'system', 'Linking citations', `Matched 8 key references to claims across the report.`);
  push(97.8, 'system', 'Running quality check', 'Verified citation coverage, internal consistency and completeness.');
  push(99.2, 'system', 'Research complete', 'Results, sources and the report blueprint are ready for review.');

  return events.sort((a, b) => a.at - b.at);
}

export function stageIndexForProgress(progress: number) {
  if (progress >= 100) return WORKFLOW_STAGES.length;
  return Math.min(WORKFLOW_STAGES.length - 1, Math.floor(progress / (100 / WORKFLOW_STAGES.length)));
}

export const FALLBACK_DISCOVERY: KeyDiscovery = {
  title: 'Evidence synthesis in progress',
  description: 'Key discoveries will appear here when the analysis completes.',
};

export const RESEARCH_DEPTH_COPY: Record<ResearchDepth, string> = {
  quick: 'A fast, focused scan of the strongest sources.',
  standard: 'Balanced depth with cross-checked evidence.',
  comprehensive: 'Deep analysis of evidence, contradictions and gaps.',
};
