import type { ResearchProject } from '@/types';

/** Default destination when a user reopens a research project. */
export function getProjectDestination(project: ResearchProject) {
  if (project.status === 'in_progress') return `/research/${project.id}/live`;
  return `/research/${project.id}/results`;
}

export function getRecentStatusDot(status: ResearchProject['status']) {
  switch (status) {
    case 'in_progress':
      return 'bg-info animate-pulse';
    case 'awaiting_review':
      return 'bg-warning';
    case 'completed':
      return 'bg-success';
    case 'failed':
      return 'bg-destructive';
    default:
      return 'bg-muted-foreground/45';
  }
}
