import { Link } from 'react-router-dom';
import { cn } from '@/lib/utils';

interface LogoProps {
  collapsed?: boolean;
  className?: string;
  to?: string;
  onClick?: () => void;
}

export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        'relative flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-md bg-primary text-primary-foreground',
        className,
      )}
      aria-hidden="true"
    >
      <svg viewBox="0 0 32 32" className="h-[21px] w-[21px]" fill="none">
        <path
          d="M7.5 22.5V10l8.5 7.6L24.5 10v12.5"
          stroke="currentColor"
          strokeWidth="2.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="24.5" cy="8.2" r="2.4" fill="currentColor" opacity="0.7" />
      </svg>
    </span>
  );
}

export function Logo({ collapsed = false, className, to = '/', onClick }: LogoProps) {
  return (
    <Link
      to={to}
      onClick={onClick}
      className={cn('group flex min-w-0 items-center gap-2.5 rounded-lg', className)}
      aria-label="ResearchPilot home"
    >
      <LogoMark />
      {!collapsed && (
        <span className="truncate text-[15px] font-semibold tracking-[-0.02em] text-foreground">
          Research<span className="text-muted-foreground">Pilot</span>
        </span>
      )}
    </Link>
  );
}
