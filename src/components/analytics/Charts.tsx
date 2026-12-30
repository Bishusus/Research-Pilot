import type { ReactNode } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, FileText, Globe2, PieChart as PieChartIcon, Timer, TrendingDown, TrendingUp } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { cn, formatNumber } from '@/lib/utils';
import type { ActivityPoint, CategoryPoint, CompletionPoint, SourcePoint } from '@/data/analytics';

const tooltipContentStyle = {
  backgroundColor: 'hsl(var(--popover))',
  border: '1px solid hsl(var(--border))',
  borderRadius: '10px',
  boxShadow: '0 12px 32px -16px rgba(0, 0, 0, 0.3)',
  fontSize: '12px',
  padding: '8px 10px',
  color: 'hsl(var(--popover-foreground))',
};

const tooltipLabelStyle = {
  color: 'hsl(var(--foreground))',
  fontWeight: 600,
  marginBottom: '4px',
  fontSize: '12px',
};

const tooltipItemStyle = {
  color: 'hsl(var(--muted-foreground))',
  fontSize: '12px',
  padding: '1px 0',
};

const axisTick = { fill: 'hsl(var(--muted-foreground))', fontSize: 11 };

interface ChartCardProps {
  title: string;
  description: string;
  icon: LucideIcon;
  extra?: ReactNode;
  className?: string;
  children: ReactNode;
}

function ChartCard({ title, description, icon: Icon, extra, className, children }: ChartCardProps) {
  return (
    <section className={cn('surface-card flex flex-col p-5 sm:p-6', className)}>
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="flex min-w-0 items-start gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
            <Icon className="h-4 w-4" strokeWidth={1.9} />
          </span>
          <div className="min-w-0">
            <h2 className="text-[14px] font-semibold tracking-[-0.015em] text-foreground">{title}</h2>
            <p className="mt-0.5 text-[12px] leading-snug text-muted-foreground">{description}</p>
          </div>
        </div>
        {extra}
      </div>
      <div className="mt-5 flex-1">{children}</div>
    </section>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[11.5px] text-muted-foreground">
      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />
      {label}
    </span>
  );
}

export function ResearchActivityCard({ data, className }: { data: ActivityPoint[]; className?: string }) {
  return (
    <ChartCard
      title="Research activity over time"
      description="Research projects started and reports generated each month."
      icon={Activity}
      className={className}
      extra={
        <div className="flex items-center gap-3">
          <LegendDot color="#6366f1" label="Projects" />
          <LegendDot color="#a78bfa" label="Reports" />
        </div>
      }
    >
      <div className="h-[270px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 6, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="activityProjects" x1="0" y1="0" x2="0" y2="1">
                <stop offset="4%" stopColor="#6366f1" stopOpacity={0.26} />
                <stop offset="96%" stopColor="#6366f1" stopOpacity={0.02} />
              </linearGradient>
              <linearGradient id="activityReports" x1="0" y1="0" x2="0" y2="1">
                <stop offset="4%" stopColor="#a78bfa" stopOpacity={0.2} />
                <stop offset="96%" stopColor="#a78bfa" stopOpacity={0.01} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
            <XAxis dataKey="month" tickLine={false} axisLine={false} tick={axisTick} dy={8} minTickGap={16} />
            <YAxis tickLine={false} axisLine={false} tick={axisTick} width={38} allowDecimals={false} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipLabelStyle}
              itemStyle={tooltipItemStyle}
              cursor={{ stroke: 'hsl(var(--border))', strokeWidth: 1 }}
            />
            <Area
              type="monotone"
              dataKey="projects"
              name="Projects"
              stroke="#6366f1"
              strokeWidth={2.2}
              fill="url(#activityProjects)"
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: 'hsl(var(--card))' }}
            />
            <Area
              type="monotone"
              dataKey="reports"
              name="Reports"
              stroke="#a78bfa"
              strokeWidth={2.2}
              fill="url(#activityReports)"
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: 'hsl(var(--card))' }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function CategoryDonutCard({
  data,
  className,
  emptyMessage = 'No research categories yet.',
}: {
  data: CategoryPoint[];
  className?: string;
  emptyMessage?: string;
}) {
  const total = data.reduce((sum, item) => sum + item.value, 0);
  return (
    <ChartCard
      title="Research distribution"
      description="Share of projects by research category."
      icon={PieChartIcon}
      className={className}
    >
      {total <= 0 ? (
        <div className="flex h-[190px] items-center justify-center text-[12.5px] text-muted-foreground">{emptyMessage}</div>
      ) : (
        <div className="flex flex-col">
          <div className="relative mx-auto h-[190px] w-full max-w-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Tooltip
                  contentStyle={tooltipContentStyle}
                  labelStyle={tooltipLabelStyle}
                  itemStyle={tooltipItemStyle}
                  formatter={(value: unknown) => [`${String(value)}%`, 'Share']}
                />
                <Pie
                  data={data}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={84}
                  paddingAngle={2.5}
                  stroke="none"
                  startAngle={90}
                  endAngle={-270}
                >
                  {data.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-[25px] font-semibold leading-none tracking-[-0.03em] text-foreground">{total}%</span>
              <span className="mt-1 text-[10.5px] text-muted-foreground">of projects</span>
            </div>
          </div>

          <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2.5">
            {data.map((item) => (
              <li key={item.name} className="flex items-start gap-2 text-[11.5px] leading-snug">
                <span className="mt-[5px] h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
                <span className="min-w-0 flex-1 text-muted-foreground">{item.name}</span>
                <span className="shrink-0 font-semibold tabular-nums text-foreground">{item.value}%</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </ChartCard>
  );
}

export function ReportsBarCard({
  data,
  scopeLabel,
  change = 20,
  className,
}: {
  data: ActivityPoint[];
  scopeLabel: string;
  change?: number;
  className?: string;
}) {
  return (
    <ChartCard
      title="Reports generated"
      description={`Completed reports per month · ${scopeLabel.toLowerCase()}.`}
      icon={FileText}
      className={className}
      extra={
        <Badge variant={change >= 0 ? 'success' : 'warning'}>
          {change >= 0 ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
          {change > 0 ? `+${change}%` : change < 0 ? `${change}%` : 'No change'} this month
        </Badge>
      }
    >
      <div className="h-[248px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
            <XAxis dataKey="month" tickLine={false} axisLine={false} tick={axisTick} dy={8} minTickGap={8} />
            <YAxis tickLine={false} axisLine={false} tick={axisTick} width={38} allowDecimals={false} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipLabelStyle}
              itemStyle={tooltipItemStyle}
              cursor={{ fill: 'hsl(var(--secondary) / 0.65)' }}
            />
            <Bar
              dataKey="reports"
              name="Reports"
              fill="#6366f1"
              radius={[5, 5, 2, 2]}
              maxBarSize={data.length > 6 ? 14 : 28}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function SourcesAreaCard({
  data,
  monthTotal,
  className,
}: {
  data: SourcePoint[];
  monthTotal: number;
  className?: string;
}) {
  return (
    <ChartCard
      title="Sources collected"
      description="Accepted sources across research projects."
      icon={Globe2}
      className={className}
      extra={
        <div className="text-right">
          <p className="text-[19px] font-semibold leading-none tracking-[-0.025em] text-foreground tabular-nums">
            {formatNumber(monthTotal)}
          </p>
          <p className="mt-1 text-[10.5px] text-muted-foreground">this month</p>
        </div>
      }
    >
      <div className="h-[248px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 6, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="sourcesFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="4%" stopColor="#0ea5e9" stopOpacity={0.28} />
                <stop offset="96%" stopColor="#0ea5e9" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
            <XAxis dataKey="month" tickLine={false} axisLine={false} tick={axisTick} dy={8} minTickGap={12} />
            <YAxis tickLine={false} axisLine={false} tick={axisTick} width={42} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipLabelStyle}
              itemStyle={tooltipItemStyle}
              cursor={{ stroke: 'hsl(var(--border))', strokeWidth: 1 }}
            />
            <Area
              type="monotone"
              dataKey="sources"
              name="Sources"
              stroke="#0ea5e9"
              strokeWidth={2.2}
              fill="url(#sourcesFill)"
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: 'hsl(var(--card))' }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function CompletionTimeCard({
  data,
  averageMinutes,
  change = -18,
  className,
}: {
  data: CompletionPoint[];
  averageMinutes: number;
  change?: number;
  className?: string;
}) {
  return (
    <ChartCard
      title="Average completion time"
      description="Typical minutes to finish research, by report depth."
      icon={Timer}
      className={className}
      extra={
        <Badge variant={change <= 0 ? 'success' : 'warning'}>
          {change <= 0 ? <TrendingDown className="h-3 w-3" /> : <TrendingUp className="h-3 w-3" />}
          {change === 0 ? 'No prior baseline' : change < 0 ? `${Math.abs(change)}% faster` : `${change}% slower`}
        </Badge>
      }
    >
      <div className="h-[248px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 14, left: 4, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="hsl(var(--border))" />
            <XAxis
              type="number"
              domain={[0, Math.max(20, Math.ceil(Math.max(0, ...data.map((item) => item.minutes)) * 1.2))]}
              tickLine={false}
              axisLine={false}
              tick={axisTick}
              tickFormatter={(value: number) => `${value}m`}
            />
            <YAxis
              type="category"
              dataKey="type"
              width={92}
              tickLine={false}
              axisLine={false}
              tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
            />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipLabelStyle}
              itemStyle={tooltipItemStyle}
              cursor={{ fill: 'hsl(var(--secondary) / 0.65)' }}
              formatter={(value: unknown) => [`${String(value)} min`, 'Average']}
            />
            <Bar dataKey="minutes" name="Average minutes" fill="#8b5cf6" radius={[0, 6, 6, 0]} maxBarSize={18} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 flex items-center justify-between border-t border-border/70 pt-3 text-[11.5px]">
        <span className="text-muted-foreground">Overall average completion time</span>
        <span className="font-semibold tabular-nums text-foreground">{averageMinutes} min</span>
      </div>
    </ChartCard>
  );
}
