import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '@/lib/cn';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-accent text-accent-ink border border-ink font-semibold shadow-stamp hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-stamp-sm active:translate-x-[2px] active:translate-y-[2px] active:shadow-stamp-none disabled:hover:translate-x-0 disabled:hover:translate-y-0 disabled:hover:shadow-stamp',
  secondary:
    'bg-surface text-ink border border-border font-medium hover:bg-surface-2 hover:border-ink/40 active:bg-surface-2',
  ghost:
    'bg-transparent text-ink border border-transparent font-medium hover:bg-surface-2 active:bg-border/60',
  danger:
    'bg-danger text-[#FFF8F0] border border-ink font-semibold shadow-stamp hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-stamp-sm active:translate-x-[2px] active:translate-y-[2px] active:shadow-stamp-none dark:text-[#1A0E08]',
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-[13px] gap-1.5 rounded-sm',
  md: 'h-10 px-4 text-[14px] gap-2 rounded-sm',
  lg: 'h-11 px-5 text-[15px] gap-2 rounded-sm',
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = 'secondary',
      size = 'md',
      loading = false,
      disabled = false,
      leftIcon,
      rightIcon,
      className,
      children,
      type = 'button',
      ...props
    },
    ref,
  ) => {
    const isDisabled = disabled || loading;

    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        aria-busy={loading || undefined}
        className={cn(
          'inline-flex items-center justify-center whitespace-nowrap select-none',
          'transition-all duration-fast ease-paper',
          'disabled:opacity-50 disabled:cursor-not-allowed',
          VARIANT_CLASSES[variant],
          SIZE_CLASSES[size],
          className,
        )}
        {...props}
      >
        {loading ? (
          <Loader2 className="h-4 w-4 animate-spin shrink-0" strokeWidth={1.5} aria-hidden="true" />
        ) : (
          leftIcon && <span className="shrink-0">{leftIcon}</span>
        )}
        {children}
        {!loading && rightIcon && <span className="shrink-0">{rightIcon}</span>}
      </button>
    );
  },
);

Button.displayName = 'Button';
