import { Clock4, FileSearch, Globe2, HelpCircle } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { formatDuration, formatNumber } from '@/lib/utils';
import type { ResearchMetrics } from '@/types';

interface SummaryItem {
  label: string;
  value: string;
  detail: string;
  icon: LucideIcon;
  iconClass: string;
}

export function ResultsSummaryCards({ metrics }: { metrics: ResearchMetrics }) {
  const questionPercent = metrics.questionsTotal > 0 ? Math.round((metrics.questionsAnswered / metrics.questionsTotal) * 100) : 0;
  const acceptance = metrics.sourcesDiscovered > 0 ? Math.round((metrics.sourcesAccepted / metrics.sourcesDiscovered) * 100) : 0;

  const items: SummaryItem[] = [
    {
      label: 'Research duration',
      value: formatDuration(metrics.durationSeconds),
      detail: 'From plan approval to final synthesis',
      icon: Clock4,
      iconClass: 'bg-accent text-accent-foreground',
    },
    {
      label: 'Total sources',
      value: formatNumber(metrics.sourcesDiscovered),
      detail: `${formatNumber(metrics.sourcesAccepted)} accepted · ${acceptance}% acceptance rate`,
      icon: Globe2,
      iconClass: 'bg-info-soft text-info',
    },
    {
      label: 'Questions answered',
      value: `${metrics.questionsAnswered} / ${metrics.questionsTotal}`,
      detail: `${questionPercent}% of the research plan answered`,
      icon: HelpCircle,
      iconClass: 'bg-[hsl(262_70%_96%)] text-[hsl(262_60%_50%)] dark:bg-[hsl(262_35%_19%)] dark:text-[hsl(262_80%_78%)]',
    },
    {
      label: 'Evidence collected',
      value: formatNumber(metrics.evidenceCollected),
      detail: 'Quotes, statistics and verified claims',
      icon: FileSearch,
      iconClass: 'bg-success-soft text-success',
    },
  ];

  return (
    <section aria-label="Research summary" className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="surface-card p-5 transition-shadow duration-200 hover:shadow-lift">
          <div className="flex items-start justify-between gap-3">
            <p className="text-[12.5px] font-medium text-muted-foreground">{item.label}</p>
            <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${item.iconClass}`}>
              <item.icon className="h-4 w-4" strokeWidth={1.9} />
            </span>
          </div>
          <p className="mt-2.5 text-[28px] font-semibold leading-none tracking-[-0.035em] text-foreground tabular-nums">
            {item.value}
          </p>
          <p className="mt-3 text-[11.5px] leading-snug text-muted-foreground">{item.detail}</p>
        </div>
      ))}
    </section>
  );
}
