import { AlertTriangle, CheckCircle2, Clock3, Loader2, MinusCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { STATUS_META } from '@/lib/constants';
import { cn } from '@/lib/utils';
import type { ProjectStatus } from '@/types';

const ICONS = {
  in_progress: Loader2,
  awaiting_review: Clock3,
  completed: CheckCircle2,
  cancelled: MinusCircle,
  failed: AlertTriangle,
} as const;

export function StatusBadge({ status, className }: { status: ProjectStatus; className?: string }) {
  const meta = STATUS_META[status];
  const Icon = ICONS[status];
  return (
    <Badge variant={meta.tone} className={cn('gap-1.5 py-0.5', className)}>
      <Icon className={cn('h-3 w-3', status === 'in_progress' && 'animate-spin [animation-duration:2.2s]')} />
      {meta.label}
    </Badge>
  );
}
