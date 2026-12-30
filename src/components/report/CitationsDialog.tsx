import { ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { formatDate } from '@/lib/utils';
import type { Source } from '@/types';

interface CitationsDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sources: Source[];
  onSelectSource: (source: Source, citationNumber: number) => void;
}

export function CitationsDialog({ open, onOpenChange, sources, onSelectSource }: CitationsDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl gap-0 p-0">
        <DialogHeader className="border-b border-border p-6 pb-4 pr-12">
          <DialogTitle>Citations</DialogTitle>
          <DialogDescription>
            {sources.length} {sources.length === 1 ? 'reference supports' : 'references support'} this report. Select a
            reference to inspect the source, or open it in a new tab.
          </DialogDescription>
        </DialogHeader>

        {sources.length === 0 ? (
          <p className="px-6 py-10 text-center text-[13px] text-muted-foreground">No references are attached to this report.</p>
        ) : (
          <ol className="scrollbar-thin max-h-[56vh] divide-y divide-border/80 overflow-y-auto px-6">
            {sources.map((source, index) => (
              <li key={source.id} className="flex items-start gap-3 py-3.5">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-secondary text-[11px] font-semibold tabular-nums text-muted-foreground">
                  {index + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-medium leading-snug tracking-[-0.005em] text-foreground">{source.title}</p>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">
                    {source.author ?? source.domain} · {source.domain} · {formatDate(source.publishedAt)}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-0.5">
                  <Button variant="ghost" size="sm" onClick={() => onSelectSource(source, index + 1)}>
                    Details
                  </Button>
                  <Button asChild variant="ghost" size="icon-sm" title="Open original source">
                    <a href={source.url} target="_blank" rel="noreferrer noopener" aria-label={`Open ${source.domain} in a new tab`}>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  </Button>
                </div>
              </li>
            ))}
          </ol>
        )}

        <div className="border-t border-border px-6 py-3">
          <p className="text-[11.5px] leading-relaxed text-muted-foreground">
            Citation numbers match the markers in the report. Click any marker to open its source.
          </p>
        </div>
      </DialogContent>
    </Dialog>
  );
}
