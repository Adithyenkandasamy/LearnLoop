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
 * Circular SVG progress ring that leaves a subtle open notch while in progress
 * and visually closes into a continuous Kramet Learn ring at 100%.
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
  // Slightly open gap at <100% makes the ring closing at 100% tangible
  const maxArc = isClosed ? circumference : circumference * 0.96;
  const dashOffset = isClosed ? 0 : circumference - clamped * maxArc;

  const activeStroke = isClosed
    ? completedColor === 'accent'
      ? 'var(--accent)'
      : 'var(--done)'
    : 'var(--accent)';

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
          stroke="var(--border)"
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
          className="transition-[stroke-dashoffset,stroke] duration-base ease-paper"
        />
      </svg>
      {showValue && (
        <span
          className={cn(
            'absolute font-mono tabular-nums font-medium text-ink',
            size <= 40 ? 'text-[10px]' : size <= 64 ? 'text-[12px]' : 'text-[15px]',
          )}
        >
          {percent}%
        </span>
      )}
    </div>
  );
}
