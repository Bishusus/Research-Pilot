import type { Source, SourceType } from '@/types';

function src(
  id: string,
  title: string,
  domain: string,
  publishedAt: string,
  author: string,
  snippet: string,
  relevance: number,
  type: SourceType,
  accepted = true,
): Source {
  return { id, title, url: `https://${domain}`, domain, publishedAt, author, snippet, relevance, type, accepted };
}

export const AI_AGENT_SOURCES: Source[] = [
  src('ai-s1', 'The agentic enterprise: Rebuilding workflows around AI agents', 'mckinsey.com', '2026-11-18', 'McKinsey Global Institute', 'A cross-industry study of how enterprises move AI agents from isolated pilots into core service, finance and supply-chain workflows.', 98, 'industry'),
  src('ai-s2', 'Measuring ROI in early enterprise agent deployments', 'hbr.org', '2026-10-04', 'Harvard Business Review', 'Field evidence from 64 deployments shows workflow redesign is a stronger predictor of returns than model choice.', 96, 'industry'),
  src('ai-s3', 'Agentic AI adoption index 2026', 'gartner.com', '2026-09-22', 'Gartner Research', 'Survey of 1,200 technology and business leaders on agent budgets, production timelines and scaling barriers.', 94, 'industry'),
  src('ai-s4', 'A taxonomy of autonomy: Reliability boundaries for enterprise agents', 'arxiv.org', '2026-08-15', 'arXiv preprint', 'Empirical evaluation of task length, reversibility and error cost as predictors of safe autonomy levels.', 92, 'academic'),
  src('ai-s5', 'Trust, control and accountability in agentic systems', 'sloanreview.mit.edu', '2026-07-09', 'MIT Sloan Management Review', 'Interviews with 38 operators reveal how identity, audit trails and escalation design shape adoption.', 91, 'expert'),
  src('ai-s6', "The CIO's guide to agent orchestration", 'forrester.com', '2026-06-27', 'Forrester Research', 'A maturity model for coordinating multiple agents, shared tools and human approval points.', 89, 'industry'),
  src('ai-s7', 'Enterprises move from copilots to agents', 'ft.com', '2026-10-21', 'Financial Times', 'Procurement data shows a shift toward agents that execute actions rather than only suggest content.', 87, 'news'),
  src('ai-s8', 'AI agents and the future of knowledge work', 'brookings.edu', '2026-05-12', 'Brookings Institution', 'Analysis of role change, oversight work and the distribution of gains from agentic automation.', 85, 'expert'),
  src('ai-s9', 'AI Index Report 2026: Enterprise adoption', 'hai.stanford.edu', '2026-04-08', 'Stanford HAI', 'Longitudinal indicators on enterprise AI investment, deployment and measured productivity effects.', 88, 'academic'),
  src('ai-s10', 'Operationalizing guardrails for autonomous software', 'ieee.org', '2026-03-19', 'IEEE', 'Engineering patterns for permissions, evaluation and rollback in production agent systems.', 83, 'expert'),
];

export const SMR_SOURCES: Source[] = [
  src('smr-s1', 'Advanced small modular reactors: Technology and cost status', 'energy.gov', '2026-02-11', 'U.S. Department of Energy', 'Program overview of licensed SMR designs, federal support and expected deployment milestones.', 96, 'government'),
  src('smr-s2', 'Nuclear power and secure energy transitions', 'iea.org', '2025-11-06', 'International Energy Agency', 'Scenario analysis of nuclear capacity, investment and grid value under decarbonization pathways.', 91, 'industry'),
  src('smr-s3', 'Economics of small modular reactors under fleet deployment', 'nature.com', '2026-05-20', 'Nature Energy', 'Bottom-up cost model showing how learning rates and order-book continuity drive SMR economics.', 95, 'academic'),
  src('smr-s4', 'First-of-a-kind SMR projects move toward construction', 'world-nuclear-news.org', '2026-08-19', 'World Nuclear News', 'Construction and licensing updates from leading SMR projects in North America and Europe.', 86, 'news'),
  src('smr-s5', 'The future of nuclear energy: SMR cost drivers and delivery risk', 'mit.edu', '2025-09-12', 'MIT Energy Initiative', 'Independent assessment of capital costs, schedule risk and supply-chain constraints for modular reactors.', 94, 'academic'),
  src('smr-s6', 'Grid integration and operations of modular reactors', 'ieee.org', '2026-04-02', 'IEEE Power & Energy', 'Dispatch modeling of SMRs in regional grids with high shares of wind and solar generation.', 87, 'expert'),
  src('smr-s7', 'Projected costs of generating electricity', 'oecd-nea.org', '2025-12-09', 'OECD Nuclear Energy Agency', 'Harmonized levelized-cost estimates for nuclear, renewables and storage across member countries.', 92, 'government'),
  src('smr-s8', 'Utilities weigh SMR orders as costs climb', 'ft.com', '2026-07-14', 'Financial Times', 'Utility executives describe cautious ordering strategies amid inflation, rate uncertainty and long lead times.', 84, 'news'),
];

export const EMBEDDED_FINANCE_SOURCES: Source[] = [
  src('efin-s1', 'Embedded finance: Trust at the point of need', 'finextra.com', '2026-09-10', 'Finextra Research', 'Survey of 2,400 consumers on how they assign trust and accountability in embedded finance journeys.', 94, 'industry'),
  src('efin-s2', 'The economics of embedded finance partnerships', 'mckinsey.com', '2026-06-18', 'McKinsey & Company', 'Partnership models, revenue sharing and customer outcomes across lending, payments and insurance.', 92, 'industry'),
  src('efin-s3', 'Consumer protection in embedded financial products', 'consumerfinance.gov', '2026-03-05', 'Consumer Financial Protection Bureau', 'Supervisory observations on disclosure, consent and complaint handling in bank-partner programs.', 90, 'government'),
  src('efin-s4', 'Designing transparent checkout experiences', 'hbr.org', '2026-01-22', 'Harvard Business Review', 'Behavioral evidence on fee visibility, consent design and trust in digital financial moments.', 87, 'industry'),
  src('efin-s5', 'Complaints rise as embedded lending scales', 'reuters.com', '2026-08-02', 'Reuters', 'Regulatory filings show dispute volumes growing faster than embedded loan originations in several markets.', 84, 'news'),
  src('efin-s6', 'Who owns the customer in embedded finance?', 'jdpower.com', '2025-11-14', 'J.D. Power', 'Consumer perception study on host brands versus licensed providers in credit and insurance.', 85, 'expert'),
  src('efin-s7', 'Inclusive embedded finance: Opportunities and risks', 'brookings.edu', '2025-10-08', 'Brookings Institution', 'Analysis of access gains and consumer risks for lower-income households using embedded products.', 82, 'expert'),
];

export const REMOTE_WORK_SOURCES: Source[] = [
  src('remote-s1', 'Hybrid work in life sciences: Evidence from clinical operations', 'nature.com', '2026-04-16', 'Nature Biotechnology', 'Study of trial administration speed and data quality across remote and hybrid operating models.', 93, 'academic'),
  src('remote-s2', 'Making flexibility fair in specialized workforces', 'hbr.org', '2026-02-27', 'Harvard Business Review', 'Evidence on retention, perceived fairness and role-based flexibility policies.', 90, 'industry'),
  src('remote-s3', 'The life sciences talent playbook for 2026', 'deloitte.com', '2026-07-08', 'Deloitte', 'Industry survey on hybrid expectations, attrition and manager capability in pharma and biotech.', 88, 'industry'),
  src('remote-s4', 'Remote work and career progression in STEM', 'nih.gov', '2025-12-03', 'National Institutes of Health', 'Longitudinal analysis of promotion and mentoring outcomes for remote scientific staff.', 86, 'government'),
  src('remote-s5', 'Lab leaders rethink the on-site week', 'statnews.com', '2026-09-01', 'STAT News', 'How research organizations are redesigning on-site time for mentoring, experiments and training.', 82, 'news'),
  src('remote-s6', 'Quality culture across distributed teams', 'ispe.org', '2026-05-14', 'ISPE', 'Practitioner guidance on documentation discipline and quality culture in hybrid regulated environments.', 84, 'expert'),
];

export const B2B_PRICING_SOURCES: Source[] = [
  src('b2b-s1', 'Pricing through the downturn: What history shows', 'hbr.org', '2026-10-12', 'Harvard Business Review', 'Cross-industry evidence on price cuts, volume response and margin recovery after recessions.', 95, 'industry'),
  src('b2b-s2', 'Discount governance that protects margin', 'mckinsey.com', '2026-08-26', 'McKinsey & Company', 'Analysis of approval thresholds, trade-off rules and margin leakage in B2B sales.', 93, 'industry'),
  src('b2b-s3', 'Value-based pricing in uncertain markets', 'bain.com', '2026-06-09', 'Bain & Company', 'How measurable value metrics and multi-year agreements defend price during procurement pressure.', 90, 'industry'),
  src('b2b-s4', 'Buyers trade price for flexibility', 'ft.com', '2026-09-17', 'Financial Times', 'Survey evidence on payment terms, staged billing and contract length in B2B negotiations.', 84, 'news'),
  src('b2b-s5', 'The 2026 B2B buying report', 'gartner.com', '2026-03-21', 'Gartner Research', 'Procurement priorities, risk perception and price sensitivity among business buyers.', 88, 'industry'),
];
