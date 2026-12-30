import { useMemo } from 'react';
import { motion } from 'framer-motion';
import { Clock4, FileText, FolderKanban, Globe2, TrendingUp } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { useResearch } from '@/context/ResearchContext';
import { formatNumber } from '@/lib/utils';

interface StatItem {
  label: string;
  value: string;
  footnote: string;
  icon: LucideIcon;
  iconClass: string;
  trend?: boolean;
}

export function StatsCards() {
  const { projects, reports } = useResearch();

  const stats = useMemo<StatItem[]>(() => {
    const now = new Date();
    const createdThisMonth = projects.filter((project) => {
      const date = new Date(project.createdAt);
      return date.getMonth() === now.getMonth() && date.getFullYear() === now.getFullYear();
    }).length;
    const sourcesAccepted = projects.reduce((sum, project) => sum + project.metrics.sourcesAccepted, 0);
    const sourcesDiscovered = projects.reduce((sum, project) => sum + project.metrics.sourcesDiscovered, 0);
    const hoursSaved = projects.reduce((sum, project) => sum + project.metrics.hoursSaved, 0);
    const savedReports = reports.filter((report) => report.saved).length;
    const acceptanceRate = sourcesDiscovered ? Math.round((sourcesAccepted / sourcesDiscovered) * 100) : 0;
    const workdays = (hoursSaved / 8).toFixed(1);

    return [
      {
        label: 'Total Research Projects',
        value: formatNumber(projects.length),
        footnote: createdThisMonth > 0 ? `+${createdThisMonth} created this month` : 'All research in one workspace',
        icon: FolderKanban,
        iconClass: 'bg-accent text-accent-foreground',
        trend: createdThisMonth > 0,
      },
      {
        label: 'Reports Generated',
        value: formatNumber(reports.length),
        footnote: `${savedReports} saved to your library`,
        icon: FileText,
        iconClass: 'bg-[hsl(262_70%_96%)] text-[hsl(262_60%_50%)] dark:bg-[hsl(262_35%_19%)] dark:text-[hsl(262_80%_78%)]',
      },
      {
        label: 'Sources Analyzed',
        value: formatNumber(sourcesAccepted),
        footnote: `${acceptanceRate}% acceptance across ${formatNumber(sourcesDiscovered)} discovered`,
        icon: Globe2,
        iconClass: 'bg-info-soft text-info',
      },
      {
        label: 'Research Hours Saved',
        value: `${hoursSaved.toFixed(1)}h`,
        footnote: `About ${workdays} working days returned to you`,
        icon: Clock4,
        iconClass: 'bg-success-soft text-success',
      },
    ];
  }, [projects, reports]);

  return (
    <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      {stats.map((stat, index) => (
        <motion.div
          key={stat.label}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.08 + index * 0.05, ease: [0.22, 1, 0.36, 1] }}
          className="surface-card group p-5 transition-shadow duration-200 hover:shadow-lift"
        >
          <div className="flex items-start justify-between gap-3">
            <p className="text-[12.5px] font-medium text-muted-foreground">{stat.label}</p>
            <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${stat.iconClass}`}>
              <stat.icon className="h-4 w-4" strokeWidth={1.9} />
            </span>
          </div>
          <p className="mt-2.5 text-[30px] font-semibold leading-none tracking-[-0.035em] text-foreground tabular-nums">
            {stat.value}
          </p>
          <p className="mt-3 flex items-center gap-1.5 text-[11.5px] leading-snug text-muted-foreground">
            {stat.trend && <TrendingUp className="h-3.5 w-3.5 shrink-0 text-success" />}
            {stat.footnote}
          </p>
        </motion.div>
      ))}
    </div>
  );
}
