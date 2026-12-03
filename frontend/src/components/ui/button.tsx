import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-xl text-xs font-semibold transition-all duration-150 cursor-pointer select-none disabled:pointer-events-none disabled:opacity-50 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&_svg]:pointer-events-none [&_svg]:size-3.5 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default:
          'bg-primary text-primary-foreground shadow-md shadow-indigo-500/20 hover:bg-indigo-500',
        secondary:
          'bg-secondary text-secondary-foreground border border-border hover:bg-white/10 hover:text-foreground',
        outline:
          'border border-border bg-transparent text-muted-foreground hover:bg-white/5 hover:text-foreground',
        ghost:
          'bg-transparent text-muted-foreground hover:bg-white/5 hover:text-foreground',
        destructive:
          'border border-rose-500/30 bg-rose-500/12 text-rose-300 hover:bg-rose-500/22 hover:text-rose-200',
        warning:
          'border border-amber-500/30 bg-amber-500/15 text-amber-300 hover:bg-amber-500/25 hover:text-amber-200',
        success:
          'border border-emerald-500/30 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25 hover:text-emerald-200',
      },
      size: {
        default: 'h-8 px-3.5 py-1.5',
        sm: 'h-7 rounded-lg px-2.5 text-[11px]',
        lg: 'h-9 rounded-xl px-4 text-xs font-bold',
        icon: 'size-8 p-0',
        'icon-sm': 'size-7 rounded-lg p-0',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = 'button', ...props }, ref) => {
    return (
      <button
        ref={ref}
        type={type}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    );
  }
);
Button.displayName = 'Button';

export { Button };
