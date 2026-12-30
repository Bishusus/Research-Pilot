import { FileCheck2 } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { ResearchProject } from '@/types';

export function ReportAvailability({ project }: { project: ResearchProject }) {
  if (project.reportId) {
    return (
      <Badge variant="success">
        <FileCheck2 className="h-3 w-3" />
        Available
      </Badge>
    );
  }
  if (project.status === 'completed') {
    return <Badge variant="outline">Not generated</Badge>;
  }
  if (project.status === 'awaiting_review') {
    return project.findingsApproved ? <Badge variant="accent">Ready to generate</Badge> : <Badge variant="warning">Review needed</Badge>;
  }
  if (project.status === 'in_progress') {
    return <Badge variant="muted">Pending</Badge>;
  }
  return <Badge variant="outline">Unavailable</Badge>;
}
