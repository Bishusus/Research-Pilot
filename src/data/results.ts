import type { ResearchResult } from '@/types';

export const SMR_RESULT: ResearchResult = {
  executiveSummary:
    'Small modular reactors are technically credible and increasingly relevant to regional grids that need firm, low-carbon capacity. The evidence does not yet support claims of widespread cost competitiveness. First-of-a-kind projects face capital-cost premiums, lengthy licensing and an immature supply chain. Costs are projected to fall materially only after several repeat builds, while grid value is strongest where SMRs replace retiring coal plants or serve industrial clusters with high firm-power needs.',
  keyDiscoveries: [
    {
      title: 'Cost competitiveness depends on repeat builds',
      description:
        'Independent estimates place first-of-a-kind costs well above large reactors and most renewables-plus-storage portfolios. Learning curves only become convincing when modeled across five or more standardized units.',
    },
    {
      title: 'Licensing and regulation set the critical path',
      description:
        'Design certification and site approval commonly add three to five years before construction. Early regulator engagement and standardized designs reduce schedule risk more than construction innovation alone.',
    },
    {
      title: 'Grid fit is strongest in coal retirement and industrial clusters',
      description:
        'Modules in the 60–300 MW range can replace retiring thermal capacity, supply district heat or provide firm power to energy-intensive industry, where siting and transmission advantages offset higher generation costs.',
    },
    {
      title: 'Supply-chain readiness lags reactor design maturity',
      description:
        'Pressure vessels, steam generators and specialized forgings face long lead times and few qualified suppliers, creating bottleneck risk for any rapid fleet build-out.',
    },
  ],
  statistics: [
    {
      label: 'First-of-a-kind overnight capital cost',
      value: '$6,800–$9,200/kW',
      description: 'Independent 2026 estimates place overnight capital cost in this range, with wide variation by design and region.',
    },
    {
      label: 'Potential cost reduction by the fifth unit',
      value: '35%',
      description: 'Repeat builds could lower levelized costs by roughly a third, but only with standardized design and stable order books.',
    },
    {
      label: 'Earliest plausible regional operation',
      value: '2030–2033',
      description: 'Most projects outside China and Russia are unlikely to reach commercial operation before the early 2030s.',
    },
    {
      label: 'Announced projects without a final investment decision',
      value: '61%',
      description: 'Most announced capacity remains unfinanced, reflecting cost, demand and regulatory uncertainty.',
    },
  ],
  contradictions: [
    {
      title: 'Cost estimates diverge sharply',
      description:
        'Industry studies project levelized costs of $60–$80 per MWh at fleet scale, while independent assessments estimate $100–$140 per MWh for early units. The difference depends heavily on assumed construction experience and financing costs.',
      sourceIds: ['smr-s3', 'smr-s1', 'smr-s7'],
    },
    {
      title: 'Timelines assume regulatory convergence',
      description:
        'Vendors point to 2030 deployments, but regulators warn that design certification and site reviews are still on the critical path in most markets.',
      sourceIds: ['smr-s4', 'smr-s6'],
    },
  ],
  gaps: [
    {
      title: 'Real construction cost data are scarce',
      description:
        'Most cost estimates are modeled rather than observed. Almost all completed projects are in state-backed markets with limited comparability.',
      opportunity: 'Publish standardized cost and schedule data for every first-of-a-kind project.',
    },
    {
      title: 'High-renewable grid integration is understudied',
      description:
        'Few studies model how SMRs operate alongside very high shares of wind and solar, or how flexible operation affects economics.',
      opportunity: 'Regional dispatch modeling with transparent assumptions and open data.',
    },
  ],
};

export const EMBEDDED_FINANCE_RESULT: ResearchResult = {
  executiveSummary:
    'Embedded finance has moved into everyday consumer journeys, from checkout lending to insurance attached to travel bookings. Trust, however, does not transfer automatically from the host brand to the financial product. Consumers judge embedded offerings on clarity of terms, control over data and the ease of resolving problems. Partners that make the financial provider visible, explain costs before commitment and offer human support resolve more disputes and retain more customers, while opaque partnerships face higher complaint and churn risk.',
  keyDiscoveries: [
    {
      title: 'Trust follows the brand that owns the moment of need',
      description:
        'Consumers often attribute the financial experience to the host platform, even when a licensed partner delivers the product. A single confusing step can damage trust in both brands.',
    },
    {
      title: 'Transparency at checkout outperforms disclosure after purchase',
      description:
        'Showing total cost, fees and cancellation terms before commitment reduces complaints more than detailed post-purchase disclosures.',
    },
    {
      title: 'Recourse is a decisive trust driver',
      description:
        'Access to human support and a clear path to resolution matter more than lowest price when something goes wrong, especially for credit and insurance products.',
    },
    {
      title: 'Data comfort depends on visible value exchange',
      description:
        'Consumers accept data use when the benefit is immediate and the control is explicit. Bundled consent reduces trust and increases regulatory exposure.',
    },
  ],
  statistics: [
    {
      label: 'Consumers who check provider identity before purchase',
      value: '44%',
      description: 'Only a minority look beyond the host brand before committing to an embedded financial product.',
    },
    {
      label: 'Higher trust where costs are shown upfront',
      value: '29%',
      description: 'Offering a clear, itemized total cost before checkout is associated with higher trust scores.',
    },
    {
      label: 'Users who prefer human help for disputes',
      value: '63%',
      description: 'Most consumers want a direct route to a person when an embedded finance issue goes wrong.',
    },
    {
      label: 'Complaints linked to unclear terms or recourse',
      value: '52%',
      description: 'More than half of surveyed complaints concern confusion about fees, responsibility or resolution.',
    },
  ],
  contradictions: [
    {
      title: 'Convenience versus comprehension',
      description:
        'Embedded distribution reduces friction, but shorter journeys can also compress the time available to understand terms. Studies disagree on whether simplification improves or weakens informed choice.',
      sourceIds: ['efin-s1', 'efin-s2'],
    },
    {
      title: 'Who owns the customer relationship',
      description:
        'Host platforms describe embedded finance as a loyalty feature, while some regulated providers argue that consumers see the financial institution as the accountable party.',
      sourceIds: ['efin-s3', 'efin-s6'],
    },
  ],
  gaps: [
    {
      title: 'Long-term complaint data are limited',
      description:
        'Few regulators publish embedded finance complaint data separately, making it hard to compare outcomes across partnership models.',
      opportunity: 'A shared taxonomy for complaints and resolution outcomes across partners.',
    },
    {
      title: 'Vulnerable customer outcomes',
      description:
        'Evidence on how low-income or low-literacy consumers fare in embedded journeys is sparse.',
      opportunity: 'Targeted customer-outcome studies and design audits of high-volume journeys.',
    },
  ],
};

export const REMOTE_WORK_RESULT: ResearchResult = {
  executiveSummary:
    'Remote and hybrid work has become a durable part of the life sciences operating model, concentrated in regulatory affairs, clinical data, commercial functions and software-heavy R&D. Laboratory and manufacturing roles remain site-bound, so the central challenge is coordination across mixed-mode teams. Organizations that standardize asynchronous documentation, protect focused work and invest in manager capability report better retention and faster trial administration. The main risks are weaker informal mentoring, fragmented quality culture and uneven access to flexible arrangements.',
  keyDiscoveries: [
    {
      title: 'Hybrid beats fully remote for lab-linked teams',
      description:
        'Most high-performing organizations pair remote flexibility for desk work with deliberate on-site time for experiments, training and team integration.',
    },
    {
      title: 'Retention gains depend on fairness',
      description:
        'When flexibility is available only to some roles, perceived unfairness can erase the retention benefits. Clear, role-based policies reduce that risk.',
    },
    {
      title: 'Asynchronous documentation becomes core infrastructure',
      description:
        'Distributed regulatory and clinical teams rely on written decision records and rigorous documentation, which also strengthens audit readiness.',
    },
    {
      title: 'Manager capability shapes outcomes',
      description:
        'Team leaders who set clear outcomes and coach remote staff deliver better engagement than those who rely on presence-based supervision.',
    },
  ],
  statistics: [
    {
      label: 'Life sciences employees using hybrid schedules',
      value: '58%',
      description: 'Hybrid arrangements now cover a majority of non-lab roles in surveyed companies.',
    },
    {
      label: 'Sites reporting better retention after formalization',
      value: '22%',
      description: 'Companies with written role-based policies had lower regretted attrition in key functions.',
    },
    {
      label: 'Managers who cite coordination as the main difficulty',
      value: '49%',
      description: 'Scheduling experiments and reviews across sites is the most common day-to-day challenge.',
    },
    {
      label: 'Employees who want more on-site time for mentoring',
      value: '37%',
      description: 'A substantial minority report weaker informal learning since the shift to hybrid work.',
    },
  ],
  contradictions: [
    {
      title: 'Productivity evidence is mixed',
      description:
        'Self-reported productivity is higher at home, while some supervisor assessments find slower cross-functional handoffs. Differences depend on task type and documentation quality.',
      sourceIds: ['remote-s1', 'remote-s2'],
    },
    {
      title: 'Flexibility as retention tool versus career penalty',
      description:
        'Employees value remote options, but several studies find reduced promotion rates for fully remote staff, especially in lab-linked career paths.',
      sourceIds: ['remote-s3', 'remote-s4'],
    },
  ],
  gaps: [
    {
      title: 'Long-term career effects',
      description: 'Few studies track promotions and skill development beyond three years.',
      opportunity: 'Longitudinal cohort studies within large life sciences firms.',
    },
    {
      title: 'Quality culture in hybrid environments',
      description: 'Evidence on how distributed teams sustain rigorous documentation and safety culture is largely anecdotal.',
      opportunity: 'Cross-site quality audits using common metrics.',
    },
  ],
};

export const B2B_PRICING_RESULT: ResearchResult = {
  executiveSummary:
    'In a downturn, B2B pricing power depends less on list-price increases than on protecting value perception and cash flow. The strongest evidence supports narrowing discounts, tying concessions to term or volume commitments, and segmenting customers by willingness to pay and switching risk. Companies that combined disciplined discount governance with targeted retention offers preserved margin better than those that cut prices broadly. The main risk is that visible discounting trains buyers to wait; transparent value metrics and multi-year agreements are more durable levers.',
  keyDiscoveries: [
    {
      title: 'Broad price cuts rarely pay back',
      description:
        'Across studied downturns, across-the-board discounts were difficult to reverse and produced smaller volume gains than targeted concessions.',
    },
    {
      title: 'Discount discipline protects margin',
      description:
        'Approval thresholds and clear trade-off rules limited margin leakage without damaging relationships with strategic accounts.',
    },
    {
      title: 'Value metrics outperform cost-plus pricing',
      description:
        'Tying price to measurable outcomes or usage helped suppliers defend premiums even when procurement scrutiny increased.',
    },
    {
      title: 'Cash-flow terms matter as much as price',
      description:
        'Longer payment terms, financing options and staged billing often closed deals without reducing headline price.',
    },
  ],
  statistics: [
    {
      label: 'Companies that expanded discount authority in downturns',
      value: '46%',
      description: 'Nearly half expanded discounting, and most found it difficult to restore prices after demand recovered.',
    },
    {
      label: 'Margin preserved by disciplined discount governance',
      value: '5.8 pts',
      description: 'Higher EBITDA margin was observed at firms with formal trade-off rules and approval thresholds.',
    },
    {
      label: 'Buyers who prefer longer terms over lower price',
      value: '39%',
      description: 'A significant share of B2B buyers accept contract length or volume commitments for flexibility elsewhere.',
    },
    {
      label: 'Deals lost mainly to price alone',
      value: '27%',
      description: 'Most losses involve a combination of price, risk and implementation concerns.',
    },
  ],
  contradictions: [
    {
      title: 'Volume growth versus margin',
      description:
        'Some studies find that selective price reductions speed recovery, while others show that margin losses outweigh volume gains.',
      sourceIds: ['b2b-s1', 'b2b-s2'],
    },
    {
      title: 'Discount transparency',
      description:
        'Some practitioners argue for published discount tiers, while others find that transparency weakens negotiation leverage.',
      sourceIds: ['b2b-s3', 'b2b-s4'],
    },
  ],
  gaps: [
    {
      title: 'Evidence outside software and industrials',
      description: 'Few studies cover distribution, healthcare supply and fragmented services.',
      opportunity: 'Sector-specific pricing studies with transaction-level data.',
    },
    {
      title: 'Behavioral effects of AI-assisted procurement',
      description: 'Buyers increasingly use benchmarking tools, but the effect on discounting is not yet measured.',
      opportunity: 'Experiments on price presentation under automated comparison.',
    },
  ],
};
