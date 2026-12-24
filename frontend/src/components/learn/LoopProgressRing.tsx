import { cn } from '@/lib/cn';

export interface LoopProgressRingProps {
  /** Completion progress from 0 to 1 (values > 1 clamp to 1). */
  progress: number;
  size?: number;
  strokeWidth?: number;
  showValue?: boolean;
  label?: string;
  completedColor?: 'done' | 'accent';
  className?: string;
}

/**
 * Circular SVG progress ring showing the exact percentage immediately
 * in primary text over the unfilled track.
 * Animates stroke smoothly from the previous value to the new value over 400ms
 * using cubic-bezier(.2,.8,.2,1); never derives the displayed number from animation.
 */
export function LoopProgressRing({
  progress,
  size = 56,
  strokeWidth = 4,
  showValue = false,
  label,
  completedColor = 'done',
  className,
}: LoopProgressRingProps) {
  const clamped = Number.isFinite(progress) ? Math.min(1, Math.max(0, progress)) : 0;
  const percent = Math.round(clamped * 100);
  const isClosed = clamped >= 0.999;

  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const maxArc = isClosed ? circumference : circumference * 0.96;
  const dashOffset = isClosed ? 0 : circumference - clamped * maxArc;

  const activeStroke = isClosed
    ? completedColor === 'accent'
      ? 'var(--color-accent)'
      : 'var(--color-completed)'
    : 'var(--color-accent)';

  return (
    <div
      className={cn('relative inline-flex max-w-full aspect-square items-center justify-center shrink-0', className)}
      style={{ width: size, height: size }}
      role="progressbar"
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label ?? `${percent}% complete`}
    >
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
          stroke="var(--color-track)"
          strokeWidth={strokeWidth}
          strokeDasharray={isClosed ? undefined : `${maxArc} ${circumference}`}
          strokeLinecap="round"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={activeStroke}
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          strokeLinecap="round"
          className="transition-[stroke-dashoffset,stroke] duration-[400ms] ease-paper motion-reduce:transition-none"
        />
      </svg>
      {showValue && (
        <span
          className={cn(
            'absolute font-mono tabular-nums font-semibold text-text',
            size <= 40 ? 'text-[10px]' : size <= 64 ? 'text-[12px]' : 'text-[15px]',
          )}
        >
          {percent}%
        </span>
      )}
      <span className="sr-only" aria-live="polite">
        {label ?? 'Progress'}: {percent}%
      </span>
    </div>
  );
}
