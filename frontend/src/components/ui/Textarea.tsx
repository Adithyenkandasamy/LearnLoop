import { forwardRef, useId, type TextareaHTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  hint?: string;
  error?: string;
  containerClassName?: string;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ label, hint, error, className, containerClassName, id, rows = 4, ...props }, ref) => {
    const generatedId = useId();
    const textareaId = id ?? generatedId;
    const errorId = `${textareaId}-error`;
    const hintId = `${textareaId}-hint`;
    const describedBy = error ? errorId : hint ? hintId : undefined;

    return (
      <div className={cn('flex w-full min-w-0 flex-col gap-1.5', containerClassName)}>
        {label && (
          <label htmlFor={textareaId} className="text-[13px] font-medium text-ink">
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          id={textareaId}
          rows={rows}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            'w-full min-w-0 max-w-full rounded-sm bg-surface-2 border px-3.5 py-2.5 text-[15px] leading-relaxed text-text placeholder:text-text-muted',
            'transition-colors duration-fast ease-paper focus:outline-none',
            error
              ? 'border-danger focus:ring-2 focus:ring-danger/30'
              : 'border-border focus:border-accent focus:ring-2 focus:ring-focus/35',
            props.disabled && 'opacity-55 cursor-not-allowed bg-surface-1',
            className,
          )}
          {...props}
        />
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

Textarea.displayName = 'Textarea';
