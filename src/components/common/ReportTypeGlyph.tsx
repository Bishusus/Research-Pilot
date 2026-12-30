import { Briefcase, Cpu, FileText, GraduationCap } from 'lucide-react';
import type { ReportType } from '@/types';
import { cn } from '@/lib/utils';

const ICONS = {
  general: FileText,
  academic: GraduationCap,
  technical: Cpu,
  business: Briefcase,
} as const;

export function ReportTypeGlyph({ type, className }: { type: ReportType; className?: string }) {
  const Icon = ICONS[type];
  return <Icon className={cn('h-4 w-4', className)} strokeWidth={1.9} />;
}
