import { useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  BrainCircuit,
  CheckCircle2,
  Clock3,
  FileText,
  Globe2,
  HelpCircle,
  Loader2,
  Quote,
  Search,
  Sparkles,
  Square,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { cn, formatRelativeTime } from '@/lib/utils';
import type { ActivityItem, ActivityType } from '@/types';

interface ActivityFeedProps {
  activities: ActivityItem[];
  isRunning: boolean;
  isComplete: boolean;
  isStopped: boolean;
  awaitingReview?: boolean;
  currentStageTitle: string;
}

type FeedFilter = 'all' | 'search' | 'sources' | 'analysis';

const FILTERS: { value: FeedFilter; label: string }[] = [
  { value: 'all', label: 'All updates' },
  { value: 'search', label: 'Searches' },
  { value: 'sources', label: 'Sources' },
  { value: 'analysis', label: 'Analysis' },
];

const TYPE_META: Record<ActivityType, { icon: LucideIcon; className: string }> = {
  search: { icon: Search, className: 'bg-info-soft text-info' },
  source: { icon: Globe2, className: 'bg-accent text-accent-foreground' },
  question: { icon: HelpCircle, className: 'bg-[hsl(262_70%_96%)] text-[hsl(262_60%_50%)] dark:bg-[hsl(262_35%_19%)] dark:text-[hsl(262_80%_78%)]' },
  evidence: { icon: Quote, className: 'bg-warning-soft text-warning' },
  analysis: { icon: BrainCircuit, className: 'bg-success-soft text-success' },
  system: { icon: Sparkles, className: 'bg-secondary text-muted-foreground' },
};

function matchesFilter(item: ActivityItem, filter: FeedFilter) {
  if (filter === 'all') return true;
  if (filter === 'search') return item.type === 'search';
  if (filter === 'sources') return item.type === 'source';
  return item.type === 'analysis' || item.type === 'evidence' || item.type === 'system';
}

export function ActivityFeed({ activities, isRunning, isComplete, isStopped, awaitingReview = false, currentStageTitle }: ActivityFeedProps) {
  const [filter, setFilter] = useState<FeedFilter>('all');
  const filtered = useMemo(() => activities.filter((item) => matchesFilter(item, filter)), [activities, filter]);

  const statusLabel = isComplete ? 'Complete' : isStopped ? 'Stopped' : awaitingReview ? 'Review' : 'Live';

  return (
    <section
      className="surface-card flex h-[540px] flex-col overflow-hidden sm:h-[600px] lg:h-[640px] xl:h-[calc(100vh-220px)] xl:max-h-[780px] xl:min-h-[570px]"
      aria-labelledby="activity-heading"
    >
      <div className="shrink-0 border-b border-border px-4 pt-3.5 sm:px-5">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
            <h2 id="activity-heading" className="text-[13px] font-semibold text-foreground">
              Research activity
            </h2>
            <span className="rounded-full border border-border bg-secondary/50 px-2 py-0.5 text-[10.5px] font-medium tabular-nums text-muted-foreground">
              {activities.length}
            </span>
          </div>
          <span
            className={cn(
              'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10.5px] font-semibold uppercase tracking-[0.07em]',
              isComplete
                ? 'border-success/20 bg-success-soft text-success'
                : isStopped
                  ? 'border-border bg-secondary text-muted-foreground'
                  : awaitingReview
                    ? 'border-warning/20 bg-warning-soft text-warning'
                    : 'border-primary/15 bg-accent text-accent-foreground',
            )}
          >
            {isRunning && (
              <span className="relative flex h-1.5 w-1.5">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-70" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-primary" />
              </span>
            )}
            {isComplete && <CheckCircle2 className="h-3 w-3" />}
            {isStopped && <Square className="h-2.5 w-2.5 fill-current" />}
            {awaitingReview && !isComplete && !isStopped && <Clock3 className="h-3 w-3" />}
            {statusLabel}
          </span>
        </div>

        <div className="scrollbar-thin mt-3 flex items-center gap-1 overflow-x-auto pb-3" role="tablist" aria-label="Filter research activity">
          {FILTERS.map((item) => {
            const active = filter === item.value;
            return (
              <button
                key={item.value}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setFilter(item.value)}
                className={cn(
                  'shrink-0 rounded-md px-2.5 py-1 text-[11.5px] font-medium transition-colors',
                  active
                    ? 'bg-accent text-accent-foreground'
                    : 'text-muted-foreground hover:bg-secondary/60 hover:text-foreground',
                )}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="scrollbar-thin relative min-h-0 flex-1 overflow-y-auto px-2.5 py-3 sm:px-3.5">
        {filtered.length === 0 ? (
          <div className="flex h-full min-h-[220px] flex-col items-center justify-center px-6 text-center">
            {isRunning ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
                <p className="mt-3 text-[13px] font-medium text-foreground">Waiting for the first update</p>
                <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                  ResearchPilot is reading the brief and preparing its first searches.
                </p>
              </>
            ) : (
              <>
                <FileText className="h-5 w-5 text-muted-foreground/70" />
                <p className="mt-3 text-[13px] font-medium text-foreground">No updates in this view</p>
                <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                  Try another filter to see the rest of the activity.
                </p>
              </>
            )}
          </div>
        ) : (
          <ul className="space-y-0.5">
            <AnimatePresence initial={false}>
              {filtered.map((item) => {
                const meta = TYPE_META[item.type];
                const Icon = meta.icon;
                return (
                  <motion.li
                    key={item.id}
                    layout="position"
                    initial={{ opacity: 0, y: -8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                    className="group flex gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-secondary/35 sm:px-2.5"
                  >
                    <span className={cn('mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg', meta.className)}>
                      <Icon className="h-3.5 w-3.5" strokeWidth={1.9} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-3">
                        <p className="text-[12.5px] font-medium leading-[1.5] tracking-[-0.005em] text-foreground">{item.title}</p>
                        <span className="mt-0.5 shrink-0 text-[10.5px] tabular-nums text-muted-foreground/80">
                          {formatRelativeTime(item.timestamp)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[12px] leading-relaxed text-muted-foreground">{item.detail}</p>
                    </div>
                  </motion.li>
                );
              })}
            </AnimatePresence>
          </ul>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-2.5 border-t border-border bg-secondary/20 px-4 py-3 sm:px-5">
        {isRunning && (
          <>
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent text-accent-foreground">
              <Loader2 className="h-3 w-3 animate-spin" />
            </span>
            <p className="min-w-0 flex-1 truncate text-[11.5px] text-muted-foreground">
              <span className="font-medium text-foreground/80">Working now:</span> {currentStageTitle}
            </p>
            <span className="hidden shrink-0 items-center gap-1 text-[10.5px] font-medium text-muted-foreground sm:inline-flex">
              <span className="h-1 w-1 animate-bounce rounded-full bg-primary [animation-delay:-0.2s]" />
              <span className="h-1 w-1 animate-bounce rounded-full bg-primary [animation-delay:-0.1s]" />
              <span className="h-1 w-1 animate-bounce rounded-full bg-primary" />
            </span>
          </>
        )}
        {isComplete && (
          <>
            <CheckCircle2 className="h-4 w-4 shrink-0 text-success" />
            <p className="min-w-0 flex-1 text-[11.5px] text-muted-foreground">
              <span className="font-medium text-foreground/85">Research complete.</span> Results, sources and findings are ready to review.
            </p>
          </>
        )}
        {awaitingReview && !isComplete && !isStopped && (
          <>
            <Clock3 className="h-4 w-4 shrink-0 text-warning" />
            <p className="min-w-0 flex-1 text-[11.5px] text-muted-foreground">
              <span className="font-medium text-foreground/85">Awaiting your review.</span> Open the research results to approve the findings before the report is written.
            </p>
          </>
        )}
        {isStopped && (
          <>
            <Square className="h-3.5 w-3.5 shrink-0 fill-muted-foreground text-muted-foreground" />
            <p className="min-w-0 flex-1 text-[11.5px] text-muted-foreground">
              <span className="font-medium text-foreground/85">Research stopped.</span> No further sources will be searched.
            </p>
          </>
        )}
      </div>
    </section>
  );
}
