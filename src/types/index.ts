export type Theme = 'light' | 'dark' | 'system';

export type ResearchDepth = 'quick' | 'standard' | 'comprehensive';

export type ReportType = 'general' | 'academic' | 'technical' | 'business';

export type ProjectStatus = 'in_progress' | 'awaiting_review' | 'completed' | 'cancelled' | 'failed';

export type ConfidenceLevel = 'high' | 'medium' | 'low';

export type StageStatus = 'pending' | 'in_progress' | 'completed' | 'failed';

export type SourceType = 'academic' | 'industry' | 'news' | 'government' | 'expert' | 'other';

export type DateRange = 'any' | 'past_year' | 'past_3_years' | 'past_5_years';

export type ActivityType = 'search' | 'source' | 'question' | 'evidence' | 'analysis' | 'system';

export interface ResearchConfig {
  topic: string;
  objectives: string;
  depth: ResearchDepth;
  reportType: ReportType;
  targetAudience: string;
  additionalInstructions: string;
  maxSources: number;
  sourceTypes: SourceType[];
  dateRange: DateRange;
  languages: string[];
}

export interface CriterionAssessment {
  score: number;
  basis: string;
  basisType: string;
}

export interface SourceCriteria {
  relevance: CriterionAssessment;
  recency: CriterionAssessment;
  methodologicalTransparency: CriterionAssessment;
  authorityExpertise: CriterionAssessment;
  independence: CriterionAssessment;
  evidenceQuality: CriterionAssessment;
  conflictOfInterest: CriterionAssessment;
}

export interface SourceVerification {
  status: 'pending' | 'verified' | 'partially_verified' | 'unverified';
  accessible: boolean;
  contentAvailable: boolean;
  finalUrl?: string | null;
  verifiedTitle?: string | null;
  verifiedAuthor?: string | null;
  verifiedPublisher?: string | null;
  verifiedPublishedAt?: string | null;
  sourceCategory: string;
  relevantToQuestion: boolean;
  supportsResearch: boolean;
  extractionStatus: string;
  promptInjectionFlags: string[];
  notes: string[];
}

export interface Source {
  id: string;
  title: string;
  url: string;
  domain: string;
  publishedAt: string | null;
  author?: string;
  snippet: string;
  relevance: number;
  type: SourceType;
  accepted: boolean;
  verificationStatus?: string;
  verification?: SourceVerification | null;
  evaluationCriteria?: Partial<SourceCriteria> | null;
  sourceClass?: string | null;
  rejectionReasons?: string[];
}

export type CoverageStatus = 'fully_supported' | 'partially_supported' | 'insufficient_evidence' | 'conflicting_evidence';

export type EvidenceStrength = 'strong' | 'moderate' | 'weak' | 'conflicting' | 'insufficient';

export interface EvidenceIndependence {
  evidenceItems?: number;
  uniqueSources?: number;
  uniqueDomains?: number;
  independentPublishers?: number;
}

export interface ResearchCoverage {
  questionId: string;
  status: CoverageStatus;
  supportingEvidenceIds: string[];
  contradictoryEvidenceIds: string[];
  sourceIds: string[];
  missingInformation: string[];
  sufficient: boolean;
  additionalSearches: number;
  evidenceStrength?: EvidenceStrength;
  independence?: EvidenceIndependence;
}

export interface ResearchQuestion {
  id: string;
  text: string;
  rationale: string;
  status: 'pending' | 'investigating' | 'answered';
  confidence?: ConfidenceLevel | null;
  coverageStatus?: CoverageStatus | null;
  coverage?: ResearchCoverage | null;
}

export interface ResearchArea {
  title: string;
  description: string;
}

export interface ResearchPlan {
  id: string;
  config: ResearchConfig;
  objectiveSummary: string;
  questions: ResearchQuestion[];
  methodology: string[];
  researchAreas: ResearchArea[];
  estimatedDuration: string;
  estimatedSources: number;
  createdAt: string;
}

export interface ActivityItem {
  id: string;
  type: ActivityType;
  title: string;
  detail: string;
  timestamp: string;
}

export interface WorkflowStage {
  id: string;
  title: string;
  description: string;
}

export interface ResearchMetrics {
  sourcesDiscovered: number;
  sourcesAccepted: number;
  questionsTotal: number;
  questionsAnswered: number;
  evidenceCollected: number;
  hoursSaved: number;
  durationSeconds: number;
}

export interface KeyDiscovery {
  title: string;
  description: string;
  sourceIds?: string[];
  evidenceIds?: string[];
  limitations?: string;
  confidence?: ConfidenceLevel;
}

export interface StatisticHighlight {
  label: string;
  value: string;
  description: string;
  sourceIds?: string[];
  evidenceIds?: string[];
  verified?: boolean;
}

export interface Contradiction {
  title: string;
  description: string;
  sourceIds: string[];
  evidenceIds?: string[];
  differences?: string;
  confidence?: ConfidenceLevel;
}

export interface QuestionFinding {
  questionId: string;
  findings: string;
  answered: boolean;
  supportingSourceIds: string[];
  evidenceIds?: string[];
  coverageStatus?: CoverageStatus | null;
  limitations?: string;
  confidence?: ConfidenceLevel;
}

export interface EvidenceItem {
  evidenceId: string;
  researchId: string;
  sourceId: string;
  researchQuestionId?: string | null;
  claim: string;
  supportingText: string;
  evidenceType: 'statistical' | 'qualitative' | 'comparative' | 'historical' | 'expert_opinion' | 'research_conclusion';
  numericalValue?: string | null;
  unit?: string | null;
  populationOrSample?: string | null;
  sampleSize?: string | null;
  comparisonGroup?: string | null;
  methodology?: string | null;
  sourceLocation?: string | null;
  publicationDate?: string | null;
  limitations: string;
  confidence: ConfidenceLevel;
  verified: boolean;
}

export interface ResearchFinding {
  findingId: string;
  title: string;
  explanation: string;
  evidenceIds: string[];
  sourceIds: string[];
  questionIds?: string[];
  confidence: ConfidenceLevel;
  limitations: string;
}

export interface ResearchClaim {
  claimId: string;
  claimText: string;
  evidenceIds: string[];
  sourceIds: string[];
  confidence: ConfidenceLevel;
  verificationStatus: 'verified' | 'unverified' | 'unsupported' | 'inference';
  questionId?: string | null;
  limitations?: string;
}

export interface ResearchGap {
  title: string;
  description: string;
  opportunity: string;
}

export interface ResearchResult {
  executiveSummary: string;
  keyDiscoveries: KeyDiscovery[];
  statistics: StatisticHighlight[];
  contradictions: Contradiction[];
  gaps: ResearchGap[];
  questionFindings?: QuestionFinding[];
  coverage?: ResearchCoverage[];
  findings?: ResearchFinding[];
  claims?: ResearchClaim[];
}

export interface ResearchProject {
  id: string;
  title: string;
  config: ResearchConfig;
  plan: ResearchPlan;
  status: ProjectStatus;
  /** Fine-grained backend workflow state (e.g. researching, awaiting_findings_approval). */
  workflowStatus?: string;
  currentStage?: string | null;
  progress: number;
  createdAt: string;
  updatedAt: string;
  completedAt?: string | null;
  durationSeconds?: number;
  questions: ResearchQuestion[];
  sources: Source[];
  metrics: ResearchMetrics;
  result?: ResearchResult | null;
  reportId?: string | null;
  findingsApproved?: boolean;
  activities?: ActivityItem[];
  error?: string | null;
  followUpNotes?: { note: string; createdAt: string }[];
}

export interface StageState {
  id: string;
  title: string;
  description: string;
  status: StageStatus;
}

/** Payload emitted by the backend SSE progress stream. */
export interface LiveEventPayload {
  researchId: string;
  eventType: string;
  stage: string;
  stageTitle: string;
  stageIndex: number;
  stageStatus: StageStatus;
  progress: number;
  status: ProjectStatus;
  workflowStatus: string;
  currentStageTitle: string;
  findingsApproved: boolean;
  sourcesDiscovered: number;
  sourcesAccepted: number;
  questionsCompleted: number;
  questionsTotal: number;
  evidenceCollected: number;
  elapsedSeconds: number;
  stageStates: StageState[];
  activity?: ActivityItem | null;
  activities?: ActivityItem[];
  error?: string | null;
  lastEventId?: number | null;
}

export interface ReportSection {
  id: string;
  title: string;
  content: string[];
  bullets?: string[];
}

export interface DimensionDetail {
  key: string;
  label: string;
  score: number;
  explanation: string;
  problems: string[];
  examples: string[];
  recommendations: string[];
  source: string;
}

export interface EvaluationAction {
  priority: number;
  severity: 'critical' | 'major' | 'minor';
  issue: string;
  recommendedChange: string;
  affectedSections: string[];
}

export interface ReportEvaluation {
  evaluationId?: string | null;
  overallScore: number;
  relevanceScore: number;
  coverageScore: number;
  evidenceScore: number;
  citationScore: number;
  analyticalDepthScore: number;
  consistencyScore: number;
  writingQualityScore: number;
  statisticalReliabilityScore: number;
  completenessScore: number;
  sourceQualityScore?: number;
  methodologicalTransparencyScore?: number;
  identifiedIssues: string[];
  improvementSuggestions: string[];
  criticalFailures: string[];
  strengths?: string[];
  weaknesses?: string[];
  findings?: { critical?: string[]; major?: string[]; minor?: string[] };
  dimensionDetails?: DimensionDetail[];
  revisionPriority?: EvaluationAction[];
  deterministicChecks: Record<string, unknown>;
  passed: boolean;
  attempt: number;
  evaluator: string;
  disclaimer: string;
  createdAt?: string | null;
}

export interface ReferenceSummary {
  discovered: number;
  verified: number;
  partiallyVerified?: number;
  accepted: number;
  withEvidence: number;
  usedInFindings: number;
  citedInReport: number;
  unused: number;
  unusedReferences?: { id: string; title: string; url: string; number?: number | null; reason: string }[];
  duplicates: number;
  duplicateGroups?: { duplicateId: string; duplicateTitle: string; keptId: string; matchedBy: string }[];
  invalid: number;
  excluded: number;
}

export interface Report {
  id: string;
  projectId: string;
  title: string;
  subtitle: string;
  createdAt: string;
  updatedAt: string;
  saved: boolean;
  sections: ReportSection[];
  referenceIds: string[];
  wordCount: number;
  readingTimeMinutes: number;
  version: number;
  evaluation?: ReportEvaluation | null;
  evaluationHistory?: ReportEvaluation[];
  referenceSummary?: ReferenceSummary | null;
  revisionCount?: number;
}

export interface UserProfile {
  name: string;
  email: string;
  role: string;
  organization: string;
}

export interface UserPreferences {
  defaultDepth: ResearchDepth;
  defaultReportType: ReportType;
  defaultAudience: string;
  autoSaveReports: boolean;
  emailOnComplete: boolean;
  weeklyDigest: boolean;
  productUpdates: boolean;
}

export interface DraftResearch {
  config: ResearchConfig;
  plan: ResearchPlan | null;
  /** Set in API mode so the planning page can approve the saved backend project. */
  projectId?: string;
}

export interface HistoryFilters {
  query: string;
  dateRange: 'all' | '7d' | '30d' | '90d';
  reportType: ReportType | 'all';
  status: ProjectStatus | 'all';
  sort: 'newest' | 'oldest' | 'sources' | 'title';
}
