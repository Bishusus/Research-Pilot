import { List, Loader2 } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { ReportSection, Source } from '@/types';

interface ReportTocContentProps {
  sections: ReportSection[];
  sources: Source[];
  activeSection: string;
  regeneratingId?: string | null;
  onNavigate: (sectionId: string) => void;
  onOpenSource: (source: Source, citationNumber: number) => void;
}

export function ReportTocContent({
  sections,
  sources,
  activeSection,
  regeneratingId,
  onNavigate,
  onOpenSource,
}: ReportTocContentProps) {
  const items = [
    ...sections.map((section, index) => ({
      id: section.id,
      title: section.title,
      label: String(index + 1).padStart(2, '0'),
    })),
    { id: 'references', title: 'References', label: String(sections.length + 1).padStart(2, '0') },
  ];

  return (
    <div>
      <nav aria-label="Table of contents" className="space-y-0.5">
        {items.map((item) => {
          const active = activeSection === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate(item.id)}
              aria-current={active ? 'location' : undefined}
              className={cn(
                'group flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[12.5px] transition-colors',
                active
                  ? 'bg-accent font-semibold text-accent-foreground'
                  : 'font-medium text-muted-foreground hover:bg-secondary/60 hover:text-foreground',
              )}
            >
              <span className={cn('w-4 shrink-0 text-[10px] font-semibold tabular-nums', active ? 'text-primary' : 'text-muted-foreground/60')}>
                {item.label}
              </span>
              <span className="min-w-0 flex-1 truncate">{item.title}</span>
              {regeneratingId === item.id && <Loader2 className="h-3 w-3 shrink-0 animate-spin text-primary" />}
              {active && regeneratingId !== item.id && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />}
            </button>
          );
        })}
      </nav>

      {sources.length > 0 && (
        <div className="mt-5 border-t border-border/80 pt-4">
          <div className="flex items-center justify-between px-2.5">
            <p className="label-caps">References</p>
            <span className="text-[10.5px] tabular-nums text-muted-foreground">{sources.length}</span>
          </div>
          <div className="mt-2 space-y-0.5">
            {sources.map((source, index) => (
              <button
                key={source.id}
                type="button"
                onClick={() => onOpenSource(source, index + 1)}
                title={source.title}
                className="flex w-full items-start gap-2 rounded-lg px-2.5 py-1.5 text-left transition-colors hover:bg-secondary/60"
              >
                <span className="mt-[1px] w-4 shrink-0 text-[10px] font-semibold tabular-nums text-muted-foreground/70">
                  {index + 1}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[11.5px] font-medium leading-snug text-foreground/80">{source.title}</span>
                  <span className="mt-0.5 block truncate text-[10.5px] text-muted-foreground">{source.domain}</span>
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

interface ReportTocProps extends ReportTocContentProps {
  readingTimeMinutes: number;
}

export function ReportToc({ readingTimeMinutes, ...contentProps }: ReportTocProps) {
  return (
    <aside className="print-hidden hidden xl:block">
      <div className="surface-card sticky top-24 flex max-h-[calc(100vh-7.5rem)] flex-col overflow-hidden">
        <div className="flex shrink-0 items-center justify-between border-b border-border px-4 py-3.5">
          <div className="flex items-center gap-2">
            <List className="h-4 w-4 text-muted-foreground" strokeWidth={1.9} />
            <h2 className="text-[13px] font-semibold text-foreground">Contents</h2>
          </div>
          <span className="text-[10.5px] tabular-nums text-muted-foreground">{readingTimeMinutes} min read</span>
        </div>
        <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto p-2.5">
          <ReportTocContent {...contentProps} />
        </div>
      </div>
    </aside>
  );
}
