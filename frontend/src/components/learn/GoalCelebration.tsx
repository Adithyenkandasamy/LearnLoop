import type { CSSProperties } from 'react';
import { cn } from '@/lib/cn';
import { FlameIcon } from '@/components/ui/BrandLogo';

export interface GoalCelebrationProps {
  /** Number of consecutive days in the current streak. */
  streakDays?: number;
  title?: string;
  subtitle?: string;
  size?: number;
  active?: boolean;
  className?: string;
}

/**
 * Restrained daily-goal celebration: the Kramet Learn SVG ring draws closed
 * and the custom FlameIcon ignites over 600ms. No confetti or emoji rain;
 * automatically respects prefers-reduced-motion via CSS classes.
 */
export function GoalCelebration({
  streakDays,
  title = 'Daily loop closed',
  subtitle,
  size = 84,
  active = true,
  className,
}: GoalCelebrationProps) {
  const strokeWidth = 4.5;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  const ringStyle = {
    '--ll-ring-start': `${circumference}`,
  } as CSSProperties;

  return (
    <div
      className={cn(
        'flex w-full min-w-0 max-w-full flex-col items-center text-center gap-3 py-4 px-4 sm:px-5 rounded-md border border-border bg-surface',
        className,
      )}
      role="status"
      aria-live="polite"
    >
      <div className="relative inline-flex max-w-full aspect-square items-center justify-center" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="-rotate-90"
          aria-hidden="true"
        >
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="var(--border)"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="var(--accent)"
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={active ? 0 : circumference}
            style={ringStyle}
            className={cn(active && 'll-animate-ring-close')}
          />
        </svg>
        <div
          className={cn(
            'absolute flex items-center justify-center',
            active && 'll-animate-flame-ignite',
          )}
        >
          <FlameIcon size={Math.round(size * 0.42)} active={active} />
        </div>
      </div>

      <div className="space-y-1 min-w-0 max-w-full">
        <h3 className="font-serif text-[clamp(1.125rem,1rem+0.4vw,1.25rem)] font-medium leading-tight text-ink break-words">
          {title}
        </h3>
        {(subtitle || typeof streakDays === 'number') && (
          <p className="font-mono text-[12px] text-ink-muted tabular-nums">
            {subtitle ?? `${streakDays} ${streakDays === 1 ? 'day' : 'days'} in a row`}
          </p>
        )}
      </div>
    </div>
  );
}
