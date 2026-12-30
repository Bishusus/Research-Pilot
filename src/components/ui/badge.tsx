import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11.5px] font-medium leading-5 transition-colors [&_svg]:size-3',
  {
    variants: {
      variant: {
        default: 'border-transparent bg-primary text-primary-foreground',
        secondary: 'border-border/70 bg-secondary text-secondary-foreground',
        outline: 'border-border bg-transparent text-muted-foreground',
        accent: 'border-primary/15 bg-accent text-accent-foreground',
        success: 'border-success/15 bg-success-soft text-success',
        info: 'border-info/15 bg-info-soft text-info',
        warning: 'border-warning/15 bg-warning-soft text-warning',
        danger: 'border-destructive/15 bg-destructive/10 text-destructive',
        muted: 'border-border/70 bg-muted text-muted-foreground',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  },
);

export interface BadgeProps extends React.HTMLAttributes<HTMLDivElement>, VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
