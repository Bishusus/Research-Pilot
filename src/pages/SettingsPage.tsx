import { useState, type FormEvent } from 'react';
import { motion } from 'framer-motion';
import {
  Bell,
  Check,
  CheckCircle2,
  Info,
  Mail,
  Megaphone,
  Monitor,
  Moon,
  Newspaper,
  Palette,
  SlidersHorizontal,
  Sun,
  UserRound,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { useResearch } from '@/context/ResearchContext';
import { useTheme } from '@/context/ThemeContext';
import { useToast } from '@/context/ToastContext';
import { AUDIENCE_OPTIONS, DEPTH_OPTIONS, REPORT_TYPE_OPTIONS } from '@/lib/constants';
import { cn, getInitials } from '@/lib/utils';
import type { ReportType, ResearchDepth, Theme, UserPreferences } from '@/types';

const SECTION_NAV: { id: string; label: string; icon: LucideIcon }[] = [
  { id: 'profile', label: 'Profile', icon: UserRound },
  { id: 'appearance', label: 'Appearance', icon: Palette },
  { id: 'research', label: 'Research defaults', icon: SlidersHorizontal },
  { id: 'notifications', label: 'Notifications', icon: Bell },
];

const THEME_OPTIONS: { value: Theme; label: string; description: string; icon: LucideIcon }[] = [
  { value: 'light', label: 'Light', description: 'Warm paper canvas with ink text and claret accents.', icon: Sun },
  { value: 'dark', label: 'Dark', description: 'Low-light charcoal surfaces with muted claret accents.', icon: Moon },
  { value: 'system', label: 'System', description: 'Follow your device appearance automatically.', icon: Monitor },
];

const NOTIFICATION_OPTIONS: {
  key: 'emailOnComplete' | 'weeklyDigest' | 'productUpdates';
  title: string;
  description: string;
  icon: LucideIcon;
}[] = [
  {
    key: 'emailOnComplete',
    title: 'Research completion emails',
    description: 'Get a summary and report link as soon as a research project finishes.',
    icon: Mail,
  },
  {
    key: 'weeklyDigest',
    title: 'Weekly research digest',
    description: 'A Monday recap of new reports, saved sources and active projects.',
    icon: Newspaper,
  },
  {
    key: 'productUpdates',
    title: 'Product updates',
    description: 'Occasional notes about new ResearchPilot capabilities and improvements.',
    icon: Megaphone,
  },
];

const PREVIEW_PALETTES = {
  light: {
    shell: 'bg-[#f7f5f1]',
    sidebar: 'border-[#e5e0d8] bg-[#efede8]',
    card: 'border-[#e7e2da] bg-white',
    line: 'bg-[#d6d1c8]',
    accent: 'bg-[#7a2233]',
  },
  dark: {
    shell: 'bg-[#111113]',
    sidebar: 'border-[#27272a] bg-[#18181b]',
    card: 'border-[#2c2c31] bg-[#1c1c20]',
    line: 'bg-[#3f3f46]',
    accent: 'bg-[#d98a99]',
  },
} as const;

function MiniPreview({ mode }: { mode: keyof typeof PREVIEW_PALETTES }) {
  const palette = PREVIEW_PALETTES[mode];
  return (
    <div className={cn('flex h-full w-full', palette.shell)}>
      <div className={cn('flex h-full w-[32%] flex-col border-r p-1.5', palette.sidebar)}>
        <div className={cn('h-1.5 w-4 rounded-sm', palette.accent)} />
        <div className="mt-2 space-y-1.5">
          <div className={cn('h-1 w-full rounded-full', palette.line)} />
          <div className={cn('h-1 w-3/4 rounded-full', palette.line)} />
          <div className={cn('h-1 w-5/6 rounded-full', palette.line)} />
        </div>
      </div>
      <div className="flex-1 space-y-1.5 p-2">
        <div className={cn('h-1.5 w-1/2 rounded-full', palette.line)} />
        <div className={cn('h-9 rounded-md border', palette.card)} />
        <div className={cn('h-1 w-2/3 rounded-full', palette.line)} />
      </div>
    </div>
  );
}

function ThemePreview({ mode }: { mode: Theme }) {
  if (mode === 'system') {
    return (
      <div className="grid h-[78px] w-full grid-cols-2 overflow-hidden rounded-lg border border-border">
        <MiniPreview mode="light" />
        <MiniPreview mode="dark" />
      </div>
    );
  }
  return (
    <div className="h-[78px] w-full overflow-hidden rounded-lg border border-border">
      <MiniPreview mode={mode} />
    </div>
  );
}

function SectionHeader({ icon: Icon, title, description }: { icon: LucideIcon; title: string; description: string }) {
  return (
    <div className="flex items-start gap-2.5">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
        <Icon className="h-4 w-4" strokeWidth={1.9} />
      </span>
      <div>
        <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">{title}</h2>
        <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted-foreground">{description}</p>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const { profile, preferences, updateProfile, updatePreferences } = useResearch();
  const { theme, setTheme } = useTheme();
  const { toast } = useToast();

  const [activeSection, setActiveSection] = useState('profile');
  const [profileDraft, setProfileDraft] = useState(profile);
  const [researchDraft, setResearchDraft] = useState({
    defaultDepth: preferences.defaultDepth,
    defaultReportType: preferences.defaultReportType,
    defaultAudience: preferences.defaultAudience,
    autoSaveReports: preferences.autoSaveReports,
  });

  const profileDirty = JSON.stringify(profileDraft) !== JSON.stringify(profile);
  const researchDirty =
    researchDraft.defaultDepth !== preferences.defaultDepth ||
    researchDraft.defaultReportType !== preferences.defaultReportType ||
    researchDraft.defaultAudience !== preferences.defaultAudience ||
    researchDraft.autoSaveReports !== preferences.autoSaveReports;

  const goToSection = (sectionId: string) => {
    setActiveSection(sectionId);
    document.getElementById(`settings-${sectionId}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const handleProfileSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = profileDraft.name.trim();
    const email = profileDraft.email.trim();
    if (!name || !email) {
      toast({ title: 'Name and email are required', variant: 'warning' });
      return;
    }
    const next = { ...profileDraft, name, email, role: profileDraft.role.trim(), organization: profileDraft.organization.trim() };
    updateProfile(next);
    setProfileDraft(next);
    toast({ title: 'Profile updated', description: 'Your changes were saved and will appear on new reports.', variant: 'success' });
  };

  const handleSaveResearchDefaults = () => {
    if (!researchDirty) return;
    updatePreferences(researchDraft);
    toast({
      title: 'Research defaults updated',
      description: 'New research briefs will start with these preferences.',
      variant: 'success',
    });
  };

  const handleThemeChange = (nextTheme: Theme) => {
    setTheme(nextTheme);
  };

  const handleNotificationChange = (key: (typeof NOTIFICATION_OPTIONS)[number]['key'], value: boolean) => {
    updatePreferences({ [key]: value } as Partial<UserPreferences>);
  };

  const navList = (
    <nav aria-label="Settings sections" className="space-y-0.5">
      {SECTION_NAV.map((item) => {
        const active = activeSection === item.id;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => goToSection(item.id)}
            aria-current={active ? 'true' : undefined}
            className={cn(
              'flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-[13px] font-medium transition-colors',
              active
                ? 'bg-accent text-accent-foreground'
                : 'text-muted-foreground hover:bg-secondary/60 hover:text-foreground',
            )}
          >
            <item.icon className="h-4 w-4 shrink-0" strokeWidth={1.9} />
            {item.label}
          </button>
        );
      })}
    </nav>
  );

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[280px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6"
        >
          <p className="label-caps mb-2.5 text-primary">Workspace</p>
          <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
            Settings
          </h1>
          <p className="mt-2 max-w-2xl text-[14.5px] leading-relaxed text-muted-foreground">
            Manage your profile, appearance, research defaults and notification preferences.
          </p>
        </motion.header>

        {/* Mobile / tablet section tabs */}
        <div className="scrollbar-thin mb-4 flex gap-1 overflow-x-auto rounded-xl border border-border bg-card p-1.5 lg:hidden">
          {SECTION_NAV.map((item) => {
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => goToSection(item.id)}
                className={cn(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-[12.5px] font-medium transition-colors',
                  active ? 'bg-accent text-accent-foreground' : 'text-muted-foreground hover:bg-secondary/60 hover:text-foreground',
                )}
              >
                <item.icon className="h-3.5 w-3.5" strokeWidth={1.9} />
                {item.label}
              </button>
            );
          })}
        </div>

        <div className="grid items-start gap-6 lg:grid-cols-[220px_minmax(0,1fr)]">
          <aside className="hidden lg:block">
            <div className="surface-card sticky top-6 overflow-hidden p-3">
              <p className="label-caps px-3 pb-2 pt-1.5">Preferences</p>
              {navList}
              <div className="mt-3 flex items-start gap-2 border-t border-border/80 px-3 pb-1 pt-3">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
                <p className="text-[11px] leading-relaxed text-muted-foreground">
                  Changes are saved in this browser for the demo workspace.
                </p>
              </div>
            </div>
          </aside>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
            className="min-w-0 space-y-5"
          >
            {/* Profile */}
            <section id="settings-profile" className="surface-card scroll-mt-24 p-5 sm:p-6" aria-labelledby="settings-profile-title">
              <SectionHeader icon={UserRound} title="Profile" description="How you appear across ResearchPilot and on generated reports." />
              <span id="settings-profile-title" className="sr-only">Profile settings</span>

              <form onSubmit={handleProfileSubmit} className="mt-6">
                <div className="flex flex-col gap-4 rounded-xl border border-border bg-secondary/25 p-4 sm:flex-row sm:items-center">
                  <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-lg bg-primary text-lg font-semibold text-primary-foreground">
                    {getInitials(profileDraft.name || profile.name)}
                  </span>
                  <div className="min-w-0">
                    <p className="text-[13px] font-semibold text-foreground">{profileDraft.name || profile.name}</p>
                    <p className="mt-0.5 text-[12px] leading-relaxed text-muted-foreground">
                      Your initials are generated from your name. Report covers and DOCX exports use this profile.
                    </p>
                  </div>
                </div>

                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="settings-name" className="mb-2 block text-[13px]">
                      Full name
                    </Label>
                    <Input
                      id="settings-name"
                      value={profileDraft.name}
                      onChange={(event) => setProfileDraft((current) => ({ ...current, name: event.target.value }))}
                      autoComplete="name"
                      required
                    />
                  </div>
                  <div>
                    <Label htmlFor="settings-email" className="mb-2 block text-[13px]">
                      Email address
                    </Label>
                    <Input
                      id="settings-email"
                      type="email"
                      value={profileDraft.email}
                      onChange={(event) => setProfileDraft((current) => ({ ...current, email: event.target.value }))}
                      autoComplete="email"
                      required
                    />
                  </div>
                  <div>
                    <Label htmlFor="settings-role" className="mb-2 block text-[13px]">
                      Role
                    </Label>
                    <Input
                      id="settings-role"
                      value={profileDraft.role}
                      onChange={(event) => setProfileDraft((current) => ({ ...current, role: event.target.value }))}
                      placeholder="e.g. Head of Research"
                    />
                  </div>
                  <div>
                    <Label htmlFor="settings-organization" className="mb-2 block text-[13px]">
                      Organization
                    </Label>
                    <Input
                      id="settings-organization"
                      value={profileDraft.organization}
                      onChange={(event) => setProfileDraft((current) => ({ ...current, organization: event.target.value }))}
                      placeholder="e.g. Northstar Labs"
                    />
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-border/70 pt-4">
                  <p className="text-[11.5px] text-muted-foreground">Used on report covers and DOCX exports.</p>
                  <Button type="submit" size="sm" disabled={!profileDirty}>
                    <Check className="h-3.5 w-3.5" />
                    Save profile
                  </Button>
                </div>
              </form>
            </section>

            {/* Appearance */}
            <section id="settings-appearance" className="surface-card scroll-mt-24 p-5 sm:p-6" aria-labelledby="settings-appearance-title">
              <SectionHeader icon={Palette} title="Appearance" description="Choose how ResearchPilot looks on this device." />
              <span id="settings-appearance-title" className="sr-only">Appearance settings</span>

              <div className="mt-6 grid gap-3 sm:grid-cols-3" role="group" aria-label="Theme">
                {THEME_OPTIONS.map((option) => {
                  const selected = theme === option.value;
                  return (
                    <button
                      key={option.value}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => handleThemeChange(option.value)}
                      className={cn(
                        'rounded-xl border p-3 text-left transition-all duration-150',
                        selected
                          ? 'border-primary/45 bg-accent/50 shadow-[0_0_0_2px_hsl(var(--primary)/0.07)]'
                          : 'border-border bg-background/40 hover:border-border hover:bg-secondary/35',
                      )}
                    >
                      <ThemePreview mode={option.value} />
                      <div className="mt-3 flex items-center gap-2">
                        <option.icon className={cn('h-3.5 w-3.5', selected ? 'text-primary' : 'text-muted-foreground')} strokeWidth={1.9} />
                        <span className="text-[13px] font-semibold text-foreground">{option.label}</span>
                        <span
                          className={cn(
                            'ml-auto flex h-[18px] w-[18px] items-center justify-center rounded-full border transition-colors',
                            selected ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card',
                          )}
                        >
                          {selected && <Check className="h-3 w-3" strokeWidth={2.6} />}
                        </span>
                      </div>
                      <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">{option.description}</p>
                    </button>
                  );
                })}
              </div>

              <p className="mt-4 flex items-start gap-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                Theme changes apply instantly and are saved for this browser. System mode follows your device setting.
              </p>
            </section>

            {/* Research defaults */}
            <section id="settings-research" className="surface-card scroll-mt-24 p-5 sm:p-6" aria-labelledby="settings-research-title">
              <SectionHeader
                icon={SlidersHorizontal}
                title="Default research preferences"
                description="Pre-fill new research briefs with the settings you use most."
              />
              <span id="settings-research-title" className="sr-only">Default research preferences</span>

              <div className="mt-6 grid gap-4 sm:grid-cols-2">
                <div>
                  <Label htmlFor="default-depth" className="mb-2 block text-[13px]">
                    Default research depth
                  </Label>
                  <Select
                    value={researchDraft.defaultDepth}
                    onValueChange={(value) => setResearchDraft((current) => ({ ...current, defaultDepth: value as ResearchDepth }))}
                  >
                    <SelectTrigger id="default-depth">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {DEPTH_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="mt-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                    {DEPTH_OPTIONS.find((option) => option.value === researchDraft.defaultDepth)?.description}
                  </p>
                </div>

                <div>
                  <Label htmlFor="default-report-type" className="mb-2 block text-[13px]">
                    Default report type
                  </Label>
                  <Select
                    value={researchDraft.defaultReportType}
                    onValueChange={(value) => setResearchDraft((current) => ({ ...current, defaultReportType: value as ReportType }))}
                  >
                    <SelectTrigger id="default-report-type">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {REPORT_TYPE_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="mt-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                    {REPORT_TYPE_OPTIONS.find((option) => option.value === researchDraft.defaultReportType)?.description}
                  </p>
                </div>

                <div className="sm:col-span-2">
                  <Label htmlFor="default-audience" className="mb-2 block text-[13px]">
                    Default target audience
                  </Label>
                  <Select
                    value={researchDraft.defaultAudience}
                    onValueChange={(value) => setResearchDraft((current) => ({ ...current, defaultAudience: value }))}
                  >
                    <SelectTrigger id="default-audience">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {AUDIENCE_OPTIONS.map((option) => (
                        <SelectItem key={option} value={option}>
                          {option}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="mt-5 flex items-start justify-between gap-4 rounded-xl border border-border bg-background/45 p-4">
                <div className="min-w-0">
                  <Label htmlFor="auto-save-reports" className="cursor-pointer text-[13px]">
                    Auto-save generated reports
                  </Label>
                  <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                    Add each new report to Saved Reports as soon as it is generated.
                  </p>
                </div>
                <Switch
                  id="auto-save-reports"
                  checked={researchDraft.autoSaveReports}
                  onCheckedChange={(checked) => setResearchDraft((current) => ({ ...current, autoSaveReports: checked }))}
                  aria-label="Auto-save generated reports"
                />
              </div>

              <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-border/70 pt-4">
                <p className="text-[11.5px] text-muted-foreground">Applied when you start a new research brief.</p>
                <Button size="sm" onClick={handleSaveResearchDefaults} disabled={!researchDirty}>
                  <Check className="h-3.5 w-3.5" />
                  Save research defaults
                </Button>
              </div>
            </section>

            {/* Notifications */}
            <section id="settings-notifications" className="surface-card scroll-mt-24 p-5 sm:p-6" aria-labelledby="settings-notifications-title">
              <SectionHeader
                icon={Bell}
                title="Notification preferences"
                description="Decide which updates you want to receive by email."
              />
              <span id="settings-notifications-title" className="sr-only">Notification preferences</span>

              <div className="mt-6 divide-y divide-border/80">
                {NOTIFICATION_OPTIONS.map((item) => {
                  const checked = preferences[item.key];
                  return (
                    <div key={item.key} className="flex items-start justify-between gap-4 py-4 first:pt-0 last:pb-0">
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
                          <item.icon className="h-3.5 w-3.5" strokeWidth={1.9} />
                        </span>
                        <div className="min-w-0">
                          <Label htmlFor={`notif-${item.key}`} className="cursor-pointer text-[13px]">
                            {item.title}
                          </Label>
                          <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">{item.description}</p>
                        </div>
                      </div>
                      <Switch
                        id={`notif-${item.key}`}
                        checked={checked}
                        onCheckedChange={(value) => handleNotificationChange(item.key, value)}
                        aria-label={item.title}
                      />
                    </div>
                  );
                })}
              </div>

              <p className="mt-5 flex items-start gap-1.5 border-t border-border/70 pt-4 text-[11.5px] leading-relaxed text-muted-foreground">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
                Notification preferences are saved automatically. Email delivery is simulated in this frontend demo.
              </p>
            </section>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
