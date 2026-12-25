import { forwardRef, useId, type SelectHTMLAttributes } from 'react';
import { ChevronDown } from 'lucide-react';
import { cn } from '@/lib/cn';

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  hint?: string;
  error?: string;
  options?: SelectOption[];
  containerClassName?: string;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  ({ label, hint, error, options, className, containerClassName, id, children, ...props }, ref) => {
    const generatedId = useId();
    const selectId = id ?? generatedId;
    const errorId = `${selectId}-error`;
    const hintId = `${selectId}-hint`;
    const describedBy = error ? errorId : hint ? hintId : undefined;

    return (
      <div className={cn('flex w-full min-w-0 flex-col gap-1.5', containerClassName)}>
        {label && (
          <label htmlFor={selectId} className="text-[13px] font-medium text-ink">
            {label}
          </label>
        )}
        <div className="relative min-w-0 w-full">
          <select
            ref={ref}
            id={selectId}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
            className={cn(
              'w-full min-w-0 truncate h-11 appearance-none rounded-sm bg-surface-2 border pl-3.5 pr-9 text-[15px] text-text',
              'transition-colors duration-fast ease-paper focus:outline-none cursor-pointer',
              error
                ? 'border-danger focus:ring-2 focus:ring-danger/30'
                : 'border-border focus:border-accent focus:ring-2 focus:ring-focus/35',
              props.disabled && 'opacity-55 cursor-not-allowed bg-surface-1',
              className,
            )}
            {...props}
          >
            {options
              ? options.map((opt) => (
                  <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                    {opt.label}
                  </option>
                ))
              : children}
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-ink-muted"
            strokeWidth={1.5}
            aria-hidden="true"
          />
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

Select.displayName = 'Select';
