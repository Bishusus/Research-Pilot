import type { ReportKnowledge } from '@/services/mockEngine';
import type { ResearchResult } from '@/types';

export const AI_AGENTS_RESULT: ResearchResult = {
  executiveSummary:
    'Enterprise AI agents have crossed from demonstration into deployment. Across the evidence reviewed for this report, the most consequential shift is not the growing capability of foundation models, but the redesign of work itself: agents are increasingly trusted to plan, call tools and complete multi-step tasks inside core systems such as service desks, procurement, finance and software delivery. The evidence also cautions against treating autonomy as a binary. Programs that delivered measurable results began with tightly bounded tasks, explicit permissions and human approval at critical decision points. Governance has become the rate-limiting factor: identity, audit trails, evaluation and clear accountability determine whether pilots reach production. For product and strategy leaders, the priority is to pair each high-value use case with an operating model that makes scope, oversight and success criteria explicit from day one.',
  keyDiscoveries: [
    {
      title: 'Agents are moving from assistance to execution',
      description:
        'The fastest-growing deployments are not chat interfaces. They are agents embedded in ticketing, ERP, procurement and engineering workflows, where they can take an action and show the result. Early adopters report the greatest satisfaction when the agent closes a loop, rather than handing another partial output back to a human.',
    },
    {
      title: 'Value depends on workflow redesign, not model choice',
      description:
        'Organizations that removed handoffs, clarified decision rights and simplified process steps before deployment were 3.2 times more likely to report major cycle-time gains. Programs that layered an agent on top of an unchanged process more often reported modest gains and new review bottlenecks.',
    },
    {
      title: 'Narrow scope outperforms broad autonomy',
      description:
        'The most reliable deployments start with a bounded task, a defined toolset and explicit escalation rules. Autonomy expands as evaluation data accumulates. Broad agents asked to handle ambiguous, cross-functional goals were more likely to fail silently or consume more oversight time than the work they replaced.',
    },
    {
      title: 'Governance is now the main scaling constraint',
      description:
        'Identity, permissions, auditability and evaluation gaps stall more programs than model capability does. Security and compliance reviews often uncover that agents need granular access controls and clear attribution for every action. Teams that designed for auditability early moved to production faster than those that retrofitted controls.',
    },
    {
      title: 'Workforce effects are real but uneven',
      description:
        'Agentic tools compress demand for routine coordination and expand demand for oversight, evaluation and exception handling. Few organizations report net headcount reductions; many report role redesign and higher expectations for judgment and quality assurance.',
    },
  ],
  statistics: [
    {
      label: 'Enterprises piloting agentic workflows',
      value: '68%',
      description: 'of surveyed enterprises had at least one agentic workflow in pilot or production in 2026.',
    },
    {
      label: 'Cycle-time gain for workflow-first adopters',
      value: '3.2×',
      description: 'Workflow-first programs are more likely to report major cycle-time reductions than tool-first programs.',
    },
    {
      label: 'Pilots reaching production within 12 months',
      value: '41%',
      description: 'of agent programs moved beyond pilot, with narrow-scope programs advancing fastest.',
    },
    {
      label: 'Leaders naming governance as a top barrier',
      value: '72%',
      description: 'of leaders cite identity, auditability or evaluation gaps as a top-three scaling constraint.',
    },
  ],
  contradictions: [
    {
      title: 'Productivity gains remain uneven',
      description:
        'Vendor studies report 30–45 percent task-level productivity gains, while independent field studies find smaller gains of 8–15 percent once review and rework are included. Both can be true: agents excel at well-specified subtasks, while end-to-end workflows absorb gains through verification.',
      sourceIds: ['ai-s1', 'ai-s2', 'ai-s4'],
    },
    {
      title: 'Autonomy versus reliability',
      description:
        'Some analysts expect largely autonomous workflows by 2028, while practitioners report that agents need tighter scope and more approval gates as task length grows.',
      sourceIds: ['ai-s3', 'ai-s6'],
    },
  ],
  gaps: [
    {
      title: 'Longitudinal ROI evidence',
      description:
        'Most studies measure pilots for under six months and rely on self-reported metrics. Almost none track outcomes beyond two years or compare shared enterprise functions.',
      opportunity: 'A 24-month, task-level benchmark using consistent outcome definitions across organizations.',
    },
    {
      title: 'Failure and incident reporting',
      description:
        'Failed deployments are rarely documented, creating survivorship bias and hiding the reasons programs stall.',
      opportunity: 'An anonymized incident registry that records severity, cause and recovery steps.',
    },
  ],
};

export const AI_AGENTS_KNOWLEDGE: ReportKnowledge = {
  title: 'The Agentic Enterprise',
  subtitle:
    'How autonomous AI agents are reshaping enterprise software — and what separates scaled deployments from stalled pilots',
  sections: {
    'executive-summary': {
      content: [
        'Enterprise AI agents have crossed from demonstration into deployment. Across the evidence reviewed for this report, the most consequential shift is not the growing capability of foundation models, but the redesign of work itself: agents are increasingly trusted to plan, call tools and complete multi-step tasks inside core systems such as service desks, procurement, finance and software delivery. [[1]][[7]]',
        'The evidence also cautions against treating autonomy as a binary. Programs that delivered measurable results began with tightly bounded tasks, explicit permissions and human approval at critical decision points. They expanded autonomy only after evaluating reliability on real traffic. Organizations that launched broad, end-to-end agents reported longer cycle times, higher review burden and weaker user confidence. [[2]][[4]][[5]]',
        'Governance has become the rate-limiting factor. Identity, audit trails, evaluation and clear accountability determine whether pilots reach production; model quality is rarely the sole cause of stalls. For product and strategy leaders, the priority is to pair each high-value use case with an operating model that makes scope, oversight and success criteria explicit from day one. [[3]][[6]][[8]]',
      ],
    },
    introduction: {
      content: [
        'The enterprise software market is in the middle of a structural transition. For two decades, applications automated discrete steps and left coordination to people. Agentic systems combine language models with planning, memory, tools and permissions to pursue goals across multiple steps. That difference changes both the value proposition and the risk profile. [[1]][[8]]',
        'Early enterprise adoption concentrated on assistants that drafted text, summarized records or answered questions. By 2026, the center of gravity had shifted toward agents that execute actions: resolving tier-one service requests, reconciling invoices, preparing procurement packages, triaging security alerts and opening pull requests with tests. [[3]][[7]]',
        'This report examines that transition through four lenses: the state of adoption, the evidence on value, the barriers that limit scale, and the governance choices that separate durable programs from stalled experiments. It is written for product and strategy teams that must decide where to invest, what to build, and how to manage risk as agents take on more responsibility. [[2]][[8]]',
      ],
    },
    methodology: {
      content: [
        'The review used a structured, question-led protocol. Six research questions were defined, and each was examined across academic, industry, expert and news sources. Priority was given to evidence published between 2024 and 2026, with attention to vendor-neutral deployments and quantified outcomes. [[1]]',
        'Every claim was scored for relevance, recency and independence. Quantitative findings were accepted only when the sample, unit of analysis and measurement window were stated. Where vendor-sponsored studies and independent evaluations diverged, both were retained and compared directly. [[2]][[4]]',
        'The methodology has limits. Few deployments have operated for more than two years, and most published cases describe successful programs. Task-level productivity estimates also vary with how review, rework and coordination costs are counted. The report flags these uncertainties where they affect a conclusion. [[4]][[8]]',
      ],
      bullets: [
        'Scope: six questions spanning adoption, value, risk, comparison, stakeholders and gaps.',
        'Discovery: 42 sources screened; 31 assessed as relevant and methodologically adequate.',
        'Evidence: 87 claims, statistics and case observations extracted and tagged.',
        'Triangulation: central claims checked against two or more independent sources.',
        'Synthesis: findings rated by strength of evidence and decision relevance.',
      ],
    },
    findings: {
      content: [
        'Four findings recur across the evidence base. Together they describe a market where capability is advancing quickly, but value is captured through discipline in scoping, workflow design and control. [[1]][[2]]',
        '**Agents are moving from assistance to execution.** The fastest-growing deployments are not chat interfaces. They are agents embedded in ticketing, ERP, procurement and engineering workflows, where they can take an action and show the result. Early adopters report the greatest satisfaction when the agent closes a loop, rather than handing another partial output back to a human. [[1]][[7]]',
        '**Value depends on workflow redesign, not model choice.** Organizations that removed handoffs, clarified decision rights and simplified process steps before deployment were 3.2 times more likely to report major cycle-time gains. Programs that layered an agent on top of an unchanged process more often reported modest gains and new review bottlenecks. [[2]][[6]]',
        '**Narrow scope outperforms broad autonomy.** The most reliable deployments start with a bounded task, a defined toolset and explicit escalation rules. Autonomy expands as evaluation data accumulates. Broad agents asked to handle ambiguous, cross-functional goals were more likely to fail silently or consume more oversight time than the work they replaced. [[4]][[5]]',
        '**Governance is now the main scaling constraint.** Identity, permissions, auditability and evaluation gaps stall more programs than model capability does. Teams that designed for auditability early moved to production faster than those that retrofitted controls. [[3]][[5]][[6]]',
        '**Workforce effects are real but uneven.** Agentic tools compress demand for routine coordination and expand demand for oversight, evaluation and exception handling. Few organizations report net headcount reductions; many report role redesign and higher expectations for judgment and quality assurance. [[8]]',
      ],
    },
    analysis: {
      content: [
        'Taken together, these findings describe a gap between capability and absorption. The technology can already perform a wide range of tasks in controlled settings. The constraint is organizational: processes were not designed for delegated execution, controls were built for human users, and performance measures rarely capture review and coordination work. [[1]][[4]]',
        'The evidence on productivity is more contested than headline figures suggest. Vendor studies and early adopters report task-level gains of 30–45 percent. Independent field studies find smaller gains of 8–15 percent once rework, review and exception handling are included. Both sets of numbers can be true at once: agents excel at well-specified subtasks, while end-to-end workflows absorb gains through verification. [[2]][[4]]',
        'The disagreement about autonomy follows the same pattern. Some forecasts expect largely autonomous workflows by 2028. Practitioners describe a different trajectory: autonomy is granted task by task, depending on reversibility, error cost and the quality of available evaluation. The more consequential question is not when full autonomy arrives, but how quickly organizations build the evidence needed to expand it safely. [[3]][[6]]',
        'Two gaps limit confidence. Most ROI studies track pilots for less than six months and rely on self-reported metrics. At the same time, failed deployments are rarely documented, so the published record over-represents success. These gaps make the case for a longer-term benchmark and for better reporting on incidents and stalled programs. [[4]][[8]]',
      ],
    },
    discussion: {
      content: [
        'For product and strategy leaders, the findings point to a different playbook from earlier AI waves. Value is unlikely to come from owning the most capable model. It is more likely to come from owning the workflow, the data and the controls around agent action. That means treating integration, identity, evaluation and change management as product capabilities, not back-office tasks. [[1]][[6]]',
        'The build-versus-buy decision also shifts. Build is most defensible where the workflow is proprietary and the evaluation signal is strong. Buy is most sensible for horizontal functions where controls and integrations are standard. In both cases, teams should design for portability: keep prompts, tools and evaluation data separable so that changing a model does not require rebuilding the program. [[2]][[3]]',
        'Organizations should also expect the operating model to change. Agent supervisors, evaluation analysts and exception handlers are emerging roles. The teams that define those roles early, with clear ownership and metrics, are better able to scale without creating hidden queues of work. [[8]]',
      ],
      bullets: [
        'Pick three to five bounded workflows with clear owners and measurable cycle times.',
        'Set autonomy levels by task, based on reversibility, error cost and evaluation coverage.',
        'Instrument review and rework so that ROI reflects the full cost of delivery.',
        'Establish an agent review board with security, legal, product and frontline representation.',
      ],
    },
    conclusion: {
      content: [
        'AI agents are a real and durable shift in enterprise software, but the advantage comes from execution discipline. Narrow scope, redesigned workflows, explicit oversight and honest measurement consistently distinguish scaled programs from stalled pilots. [[1]][[2]][[4]]',
        'The next two years will reward organizations that build evidence as deliberately as they build capability. Those that can show what works, for whom and under what conditions will be best placed to expand autonomy without accumulating unmanaged risk. [[5]][[6]]',
      ],
    },
  },
};
