import type { SVGProps } from 'react';
import { cn } from '@/lib/cn';

export type BrandVariant = 'light' | 'dark' | 'mono';

export interface LogoMarkProps extends SVGProps<SVGSVGElement> {
  size?: number;
  variant?: BrandVariant;
}

/**
 * Single continuous stroke lowercase "l" curling into a closed loop at the base.
 * Designed on a 24px grid matching favicon.svg.
 */
export function LogoMark({ size = 24, variant = 'light', className, ...props }: LogoMarkProps) {
  const strokeColor =
    variant === 'mono'
      ? 'currentColor'
      : variant === 'dark'
        ? '#FF7B50'
        : 'var(--accent)';

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={cn('shrink-0', className)}
      {...props}
    >
      <path
        d="M8.5 3.5V15.5C8.5 18.7 10.9 20.5 13.5 20.5C16.1 20.5 18 18.7 18 16.3C18 13.9 15.9 12.5 13.5 12.5C10.9 12.5 8.5 14.2 8.5 16.4"
        stroke={strokeColor}
        strokeWidth={2.2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export interface WordmarkProps {
  variant?: BrandVariant;
  className?: string;
}

/**
 * Fraunces wordmark where the second "L" is set slightly heavier to anchor the loop motif.
 */
export function Wordmark({ variant = 'light', className }: WordmarkProps) {
  const colorClass =
    variant === 'mono'
      ? 'text-current'
      : variant === 'dark'
        ? 'text-[#ECE7D9]'
        : 'text-ink';

  return (
    <span
      className={cn(
        'font-serif text-[20px] leading-none tracking-[-0.025em] select-none',
        colorClass,
        className,
      )}
    >
      <span className="font-normal">Learn</span>
      <span className="font-semibold">L</span>
      <span className="font-normal">oop</span>
    </span>
  );
}

export interface BrandLogoProps {
  variant?: BrandVariant;
  markSize?: number;
  showWordmark?: boolean;
  className?: string;
}

export function BrandLogo({
  variant = 'light',
  markSize = 24,
  showWordmark = true,
  className,
}: BrandLogoProps) {
  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <LogoMark size={markSize} variant={variant} />
      {showWordmark && <Wordmark variant={variant} />}
    </span>
  );
}

export interface FlameIconProps extends SVGProps<SVGSVGElement> {
  size?: number;
  active?: boolean;
}

/**
 * Custom LearnLoop flame icon in the same rounded single-stroke language as LogoMark.
 * Active state fills lightly with the burnt-orange accent; inactive stays hairline ink-muted.
 */
export function FlameIcon({ size = 20, active = true, className, ...props }: FlameIconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={cn('shrink-0', className)}
      {...props}
    >
      <path
        d="M12.3 3.2C13.6 6.4 17.5 8.5 17.5 13.4C17.5 17.1 15 19.8 11.8 19.8C8.6 19.8 6.5 17.2 6.5 14.1C6.5 11.5 8.1 9.6 9.5 8.4C9.5 10.2 10.4 11.2 11.5 11.2C10.9 8.7 11.2 5.9 12.3 3.2Z"
        stroke={active ? 'var(--accent)' : 'var(--ink-muted)'}
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
        fill={active ? 'var(--accent)' : 'none'}
        fillOpacity={active ? 0.16 : 0}
      />
      <path
        d="M12 19.2C10.6 19.2 9.7 18.1 9.7 16.8C9.7 15.6 10.8 14.6 12 13.6C13.2 14.6 14.3 15.6 14.3 16.8C14.3 18.1 13.4 19.2 12 19.2Z"
        stroke={active ? 'var(--accent)' : 'var(--ink-muted)'}
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
