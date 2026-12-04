import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider transition-colors',
  {
    variants: {
      variant: {
        default: 'border-blue-500/30 bg-blue-500/15 text-blue-300',
        secondary: 'border-border bg-secondary text-secondary-foreground',
        outline: 'border-border bg-transparent text-muted-foreground',
        destructive: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
        warning: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
        success: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
        purple: 'border-cyan-500/30 bg-cyan-500/15 text-cyan-300',
        pink: 'border-sky-500/30 bg-sky-500/15 text-sky-300',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge };
