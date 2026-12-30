import { Check } from 'lucide-react';
import { cn } from '@/lib/utils';

const STEPS = ['Configure brief', 'Review plan', 'Live research'] as const;

export function StepIndicator({ current }: { current: 1 | 2 | 3 }) {
  return (
    <ol className="flex items-center gap-1.5" aria-label="Research workflow progress">
      {STEPS.map((step, index) => {
        const number = index + 1;
        const active = number === current;
        const complete = number < current;
        return (
          <li key={step} className="flex items-center gap-1.5">
            <span
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors',
                active
                  ? 'border-primary/25 bg-accent text-accent-foreground'
                  : complete
                    ? 'border-success/20 bg-success-soft text-success'
                    : 'border-border bg-card text-muted-foreground',
              )}
              aria-current={active ? 'step' : undefined}
            >
              <span
                className={cn(
                  'flex h-4 w-4 items-center justify-center rounded-full text-[9.5px] font-semibold',
                  active ? 'bg-primary text-primary-foreground' : complete ? 'bg-success text-white' : 'bg-secondary text-muted-foreground',
                )}
              >
                {complete ? <Check className="h-2.5 w-2.5" strokeWidth={3} /> : number}
              </span>
              <span className={cn(index === 2 && 'hidden sm:inline')}>{step}</span>
            </span>
            {index < STEPS.length - 1 && <span className="h-px w-2.5 bg-border sm:w-4" aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}
