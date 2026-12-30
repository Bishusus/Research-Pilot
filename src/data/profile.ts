import type { UserPreferences, UserProfile } from '@/types';

export const MOCK_PROFILE: UserProfile = {
  name: 'Maya Chen',
  email: 'maya.chen@northstar-labs.com',
  role: 'Head of Research',
  organization: 'Northstar Labs',
};

export const DEFAULT_PREFERENCES: UserPreferences = {
  defaultDepth: 'standard',
  defaultReportType: 'general',
  defaultAudience: 'Executive leadership',
  autoSaveReports: true,
  emailOnComplete: true,
  weeklyDigest: false,
  productUpdates: true,
};
