export interface ActivityPoint {
  month: string;
  projects: number;
  reports: number;
}

export interface SourcePoint {
  month: string;
  sources: number;
}

export interface CategoryPoint {
  name: string;
  value: number;
  color: string;
}

export interface CompletionPoint {
  type: string;
  minutes: number;
}

export interface AnalyticsSummary {
  averageMinutes: number;
  averageChange: number;
  reportsThisMonth: number;
  reportsChange: number;
  sourcesThisMonth: number;
  sourcesChange: number;
  hoursSaved: number;
  hoursSavedChange: number;
}

export interface AnalyticsData {
  activity: ActivityPoint[];
  sources: SourcePoint[];
  categories: CategoryPoint[];
  completion: CompletionPoint[];
  summary: AnalyticsSummary;
}

export const ANALYTICS_ACTIVITY: ActivityPoint[] = [
  { month: 'Jan', projects: 7, reports: 5 },
  { month: 'Feb', projects: 9, reports: 7 },
  { month: 'Mar', projects: 11, reports: 8 },
  { month: 'Apr', projects: 10, reports: 7 },
  { month: 'May', projects: 13, reports: 10 },
  { month: 'Jun', projects: 15, reports: 12 },
  { month: 'Jul', projects: 12, reports: 9 },
  { month: 'Aug', projects: 17, reports: 13 },
  { month: 'Sep', projects: 16, reports: 12 },
  { month: 'Oct', projects: 21, reports: 17 },
  { month: 'Nov', projects: 19, reports: 15 },
  { month: 'Dec', projects: 23, reports: 18 },
];

export const ANALYTICS_SOURCES: SourcePoint[] = [
  { month: 'Jan', sources: 112 },
  { month: 'Feb', sources: 128 },
  { month: 'Mar', sources: 146 },
  { month: 'Apr', sources: 138 },
  { month: 'May', sources: 172 },
  { month: 'Jun', sources: 198 },
  { month: 'Jul', sources: 184 },
  { month: 'Aug', sources: 236 },
  { month: 'Sep', sources: 228 },
  { month: 'Oct', sources: 318 },
  { month: 'Nov', sources: 294 },
  { month: 'Dec', sources: 362 },
];

export const ANALYTICS_CATEGORIES: CategoryPoint[] = [
  { name: 'Technology', value: 34, color: '#6366f1' },
  { name: 'Business & strategy', value: 24, color: '#8b5cf6' },
  { name: 'Energy & climate', value: 16, color: '#0ea5e9' },
  { name: 'Health & life sciences', value: 13, color: '#10b981' },
  { name: 'Finance', value: 8, color: '#f59e0b' },
  { name: 'Other', value: 5, color: '#a1a1aa' },
];

export const ANALYTICS_COMPLETION: CompletionPoint[] = [
  { type: 'Quick Overview', minutes: 5.2 },
  { type: 'Standard', minutes: 9.8 },
  { type: 'Academic', minutes: 14.6 },
  { type: 'Comprehensive', minutes: 16.4 },
];

export const ANALYTICS_SUMMARY = {
  averageMinutes: 11.6,
  averageChange: -18,
  reportsThisMonth: 18,
  reportsChange: 20,
  sourcesThisMonth: 362,
  sourcesChange: 23,
  hoursSaved: 42.5,
  hoursSavedChange: 14,
};
