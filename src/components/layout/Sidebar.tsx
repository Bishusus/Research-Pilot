import { NavLink, Link, useLocation } from 'react-router-dom';
import {
  BarChart3,
  Bookmark,
  ChevronLeft,
  Clock3,
  History,
  LayoutDashboard,
  Moon,
  PlusCircle,
  Settings,
  Sun,
  X,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { Logo } from '@/components/common/Logo';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';
import { useResearch } from '@/context/ResearchContext';
import { useTheme } from '@/context/ThemeContext';
import { DEPTH_LABELS } from '@/lib/constants';
import { getProjectDestination, getRecentStatusDot } from '@/lib/navigation';
import { cn, formatRelativeDate, getInitials } from '@/lib/utils';

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onMobileOpenChange: (open: boolean) => void;
}

interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
  end?: boolean;
  isActive?: (pathname: string) => boolean;
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard, end: true },
  {
    label: 'New Research',
    to: '/research/new',
    icon: PlusCircle,
    isActive: (pathname) => pathname === '/research/new' || pathname === '/research/plan',
  },
  {
    label: 'Research History',
    to: '/history',
    icon: History,
    isActive: (pathname) => pathname.startsWith('/history'),
  },
  {
    label: 'Saved Reports',
    to: '/saved',
    icon: Bookmark,
    isActive: (pathname) => pathname.startsWith('/saved'),
  },
  {
    label: 'Analytics',
    to: '/analytics',
    icon: BarChart3,
    isActive: (pathname) => pathname.startsWith('/analytics'),
  },
];

interface SidebarBodyProps extends SidebarProps {
  mobile?: boolean;
}

function SidebarBody({ collapsed, onToggleCollapse, onMobileOpenChange, mobile = false }: SidebarBodyProps) {
  const location = useLocation();
  const { projects, profile, beginDraft } = useResearch();
  const { resolvedTheme, toggleTheme } = useTheme();
  const recent = [...projects].sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()).slice(0, 5);
  const isCollapsed = collapsed && !mobile;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div
        className={cn(
          'flex h-16 shrink-0 items-center border-b border-sidebar-border px-4',
          isCollapsed ? 'justify-center px-2' : 'justify-between',
        )}
      >
        <Logo collapsed={isCollapsed} onClick={() => onMobileOpenChange(false)} />
        {!isCollapsed && (
          mobile ? (
            <button
              type="button"
              onClick={() => onMobileOpenChange(false)}
              aria-label="Close navigation"
              className="flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Collapse sidebar"
              className="flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          )
        )}
      </div>

      {isCollapsed && (
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label="Expand sidebar"
          title="Expand sidebar"
          className="mx-auto mt-3 flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
        >
          <ChevronLeft className="h-4 w-4 rotate-180" />
        </button>
      )}

      <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-3 py-4">
        <nav aria-label="Primary" className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = item.isActive
              ? item.isActive(location.pathname)
              : item.end
                ? location.pathname === item.to
                : location.pathname.startsWith(item.to);
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => {
                  if (item.to === '/research/new') beginDraft();
                  onMobileOpenChange(false);
                }}
                title={isCollapsed ? item.label : undefined}
                className={cn(
                  'group relative flex h-10 items-center gap-3 rounded-lg text-[13.5px] font-medium transition-colors',
                  isCollapsed ? 'justify-center px-0' : 'px-3',
                  active
                    ? 'bg-card text-foreground shadow-[0_1px_2px_rgba(24,24,27,0.05)] ring-1 ring-border/80'
                    : 'text-muted-foreground hover:bg-secondary/70 hover:text-foreground',
                )}
              >
                {active && !isCollapsed && (
                  <span className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-primary" />
                )}
                <item.icon
                  className={cn(
                    'h-[18px] w-[18px] shrink-0 transition-colors',
                    active ? 'text-primary' : 'text-muted-foreground/80 group-hover:text-foreground',
                  )}
                  strokeWidth={active ? 2.1 : 1.8}
                />
                {!isCollapsed && <span className="truncate">{item.label}</span>}
                {!isCollapsed && item.to === '/saved' && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary/60" />}
              </NavLink>
            );
          })}
        </nav>

        {!isCollapsed && (
          <div className="mt-7">
            <div className="flex items-center justify-between px-3">
              <p className="label-caps">Recent research</p>
              <Link
                to="/history"
                onClick={() => onMobileOpenChange(false)}
                className="text-[11px] font-medium text-muted-foreground transition-colors hover:text-foreground"
              >
                View all
              </Link>
            </div>
            <div className="mt-2 space-y-0.5">
              {recent.map((project) => (
                <Link
                  key={project.id}
                  to={getProjectDestination(project)}
                  onClick={() => onMobileOpenChange(false)}
                  className="group flex items-start gap-2.5 rounded-lg px-3 py-2 transition-colors hover:bg-secondary/70"
                >
                  <span className={cn('mt-[6px] h-1.5 w-1.5 shrink-0 rounded-full', getRecentStatusDot(project.status))} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[12.5px] font-medium leading-[1.35] text-foreground/85 group-hover:text-foreground">
                      {project.title}
                    </span>
                    <span className="mt-0.5 block truncate text-[11px] text-muted-foreground">
                      {formatRelativeDate(project.createdAt)} · {DEPTH_LABELS[project.config.depth].split(' ')[0]}
                    </span>
                  </span>
                </Link>
              ))}
            </div>
          </div>
        )}

        {isCollapsed && (
          <div className="mt-5 flex flex-col items-center gap-2 border-t border-sidebar-border pt-4">
            <Clock3 className="h-3.5 w-3.5 text-muted-foreground/60" />
            {recent.slice(0, 3).map((project) => (
              <Link
                key={project.id}
                to={getProjectDestination(project)}
                title={project.title}
                aria-label={project.title}
                className="flex h-7 w-7 items-center justify-center rounded-md transition-colors hover:bg-secondary"
              >
                <span className={cn('h-1.5 w-1.5 rounded-full', getRecentStatusDot(project.status))} />
              </Link>
            ))}
          </div>
        )}
      </div>

      <div className="shrink-0 border-t border-sidebar-border p-3">
        <Link
          to="/settings"
          onClick={() => onMobileOpenChange(false)}
          title={isCollapsed ? `${profile.name} · Settings` : undefined}
          className={cn(
            'flex items-center gap-3 rounded-lg p-1.5 transition-colors hover:bg-secondary/70',
            isCollapsed && 'justify-center',
          )}
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-[11px] font-semibold text-primary-foreground">
            {getInitials(profile.name)}
          </span>
          {!isCollapsed && (
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[13px] font-semibold leading-tight text-foreground">{profile.name}</span>
              <span className="mt-0.5 block truncate text-[11px] text-muted-foreground">{profile.role}</span>
            </span>
          )}
        </Link>

        <div className={cn('mt-2 flex gap-1', isCollapsed ? 'flex-col items-center' : 'items-center')}>
          <Link
            to="/settings"
            onClick={() => onMobileOpenChange(false)}
            title="Settings"
            className={cn(
              'flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-[12.5px] font-medium transition-colors',
              isCollapsed ? 'w-9 justify-center px-0' : 'flex-1',
              location.pathname.startsWith('/settings')
                ? 'bg-card text-foreground shadow-[0_1px_2px_rgba(24,24,27,0.05)] ring-1 ring-border/80'
                : 'text-muted-foreground hover:bg-secondary/70 hover:text-foreground',
            )}
          >
            <Settings className="h-[17px] w-[17px]" strokeWidth={1.8} />
            {!isCollapsed && <span>Settings</span>}
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            title={resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            aria-label={resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            className={cn(
              'flex h-9 items-center justify-center gap-2.5 rounded-lg text-[12.5px] font-medium text-muted-foreground transition-colors hover:bg-secondary/70 hover:text-foreground',
              isCollapsed ? 'w-9 px-0' : 'w-9',
            )}
          >
            {resolvedTheme === 'dark' ? (
              <Sun className="h-[17px] w-[17px]" strokeWidth={1.8} />
            ) : (
              <Moon className="h-[17px] w-[17px]" strokeWidth={1.8} />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

export function Sidebar({ collapsed, onToggleCollapse, mobileOpen, onMobileOpenChange }: SidebarProps) {
  return (
    <>
      <aside
        className={cn(
          'print-hidden fixed inset-y-0 left-0 z-40 hidden border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-out lg:block',
          collapsed ? 'w-[76px]' : 'w-[264px]',
        )}
      >
        <SidebarBody
          collapsed={collapsed}
          onToggleCollapse={onToggleCollapse}
          mobileOpen={mobileOpen}
          onMobileOpenChange={onMobileOpenChange}
        />
      </aside>

      <Dialog open={mobileOpen} onOpenChange={onMobileOpenChange}>
        <DialogContent
          hideClose
          className="left-0 top-0 flex h-[100dvh] max-h-none w-[286px] max-w-[86vw] translate-x-0 translate-y-0 grid-cols-none flex-col gap-0 overflow-hidden rounded-none rounded-r-2xl border-y-0 border-l-0 bg-sidebar p-0 text-sidebar-foreground shadow-lift data-[state=closed]:slide-out-to-left data-[state=open]:slide-in-from-left"
        >
          <DialogTitle className="sr-only">Navigation</DialogTitle>
          <DialogDescription className="sr-only">Primary navigation and recent research</DialogDescription>
          <SidebarBody
            collapsed={false}
            onToggleCollapse={onToggleCollapse}
            mobileOpen={mobileOpen}
            onMobileOpenChange={onMobileOpenChange}
            mobile
          />
        </DialogContent>
      </Dialog>
    </>
  );
}
