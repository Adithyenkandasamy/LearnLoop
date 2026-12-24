import { forwardRef, useId, type InputHTMLAttributes, type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
  error?: string;
  leftAdornment?: ReactNode;
  rightAdornment?: ReactNode;
  containerClassName?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    {
      label,
      hint,
      error,
      leftAdornment,
      rightAdornment,
      className,
      containerClassName,
      id,
      ...props
    },
    ref,
  ) => {
    const generatedId = useId();
    const inputId = id ?? generatedId;
    const errorId = `${inputId}-error`;
    const hintId = `${inputId}-hint`;
    const describedBy = error ? errorId : hint ? hintId : undefined;

    return (
      <div className={cn('flex w-full min-w-0 flex-col gap-1.5', containerClassName)}>
        {label && (
          <label htmlFor={inputId} className="text-[13px] font-medium text-ink">
            {label}
          </label>
        )}
        <div
          className={cn(
            'flex w-full min-w-0 items-center gap-2 h-11 px-3.5 rounded-sm bg-surface-2 border transition-[border-color,box-shadow,background-color] duration-base ease-paper',
            error
              ? 'border-danger focus-within:ring-2 focus-within:ring-danger/30'
              : 'border-border focus-within:border-accent focus-within:shadow-ring',
            props.disabled && 'opacity-55 cursor-not-allowed bg-surface-1',
          )}
        >
          {leftAdornment && <span className="text-text-muted shrink-0">{leftAdornment}</span>}
          <input
            ref={ref}
            id={inputId}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
            className={cn(
              'min-w-0 flex-1 w-full bg-transparent text-[15px] text-text placeholder:text-text-muted focus:outline-none',
              className,
            )}
            {...props}
          />
          {rightAdornment && <span className="text-ink-muted shrink-0">{rightAdornment}</span>}
        </div>
        {error ? (
          <p id={errorId} className="text-[12px] text-danger">
            {error}
          </p>
        ) : hint ? (
          <p id={hintId} className="text-[12px] text-ink-muted">
            {hint}
          </p>
        ) : null}
      </div>
    );
  },
);

Input.displayName = 'Input';
