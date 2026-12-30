import { useEffect, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Loader2, Menu, Moon, Plus, Sun } from 'lucide-react';
import { Logo } from '@/components/common/Logo';
import { Sidebar } from '@/components/layout/Sidebar';
import { Button } from '@/components/ui/button';
import { useResearch } from '@/context/ResearchContext';
import { useTheme } from '@/context/ThemeContext';
import { USE_MOCKS } from '@/services/apiClient';
import { APP_STORAGE_KEYS } from '@/lib/constants';
import { cn } from '@/lib/utils';

function readCollapsed() {
  try {
    return localStorage.getItem(APP_STORAGE_KEYS.sidebar) === 'collapsed';
  } catch {
    return false;
  }
}

export function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { beginDraft, isLoading, error, refreshAll } = useResearch();
  const { resolvedTheme, toggleTheme } = useTheme();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    try {
      localStorage.setItem(APP_STORAGE_KEYS.sidebar, collapsed ? 'collapsed' : 'expanded');
    } catch {
      // Ignore storage failures.
    }
  }, [collapsed]);

  return (
    <div className="min-h-screen bg-background">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((value) => !value)}
        mobileOpen={mobileOpen}
        onMobileOpenChange={setMobileOpen}
      />

      <header className="print-hidden fixed inset-x-0 top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-background/90 px-4 backdrop-blur-md lg:hidden">
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Open navigation"
            onClick={() => setMobileOpen(true)}
            className="flex h-9 w-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
          >
            <Menu className="h-[19px] w-[19px]" />
          </button>
          <Logo />
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            className="flex h-9 w-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
          >
            {resolvedTheme === 'dark' ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
          </button>
          <button
            type="button"
            onClick={() => {
              beginDraft();
              navigate('/research/new');
            }}
            className="flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-[13px] font-medium text-primary-foreground"
          >
            <Plus className="h-4 w-4" />
            New
          </button>
        </div>
      </header>

      <div
        className={cn(
          'min-h-screen pt-14 transition-[padding] duration-200 ease-out lg:pt-0 print:pl-0 print:pt-0',
          collapsed ? 'lg:pl-[76px]' : 'lg:pl-[264px]',
        )}
      >
        <main className="min-h-screen">
          {!USE_MOCKS && (isLoading || error) && (
            <div className="mx-auto mb-4 flex max-w-7xl items-center justify-between gap-3 border-b border-border bg-secondary/40 px-4 py-2 text-[12.5px] text-muted-foreground sm:px-6 lg:px-10">
              <span className="flex items-center gap-2">
                {isLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />}
                {error ? error : 'Loading workspace data…'}
              </span>
              {error && (
                <Button variant="outline" size="sm" onClick={() => { void refreshAll(); }}>
                  Retry
                </Button>
              )}
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
