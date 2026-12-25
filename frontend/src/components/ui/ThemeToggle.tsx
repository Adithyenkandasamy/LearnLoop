import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { Check, Monitor, Moon, Sun } from 'lucide-react';
import { api, getAccessToken } from '@/lib/api';
import { cn } from '@/lib/cn';
import { queryClient } from '@/lib/queryClient';
import { useUiStore } from '@/stores/uiStore';
import type { UserDTO, UserPreferencesDTO } from '@/hooks/apiTypes';
import type { ThemeMode } from '@/types';

/**
 * Applies and saves the user's theme preference:
 * - Always persisted locally in localStorage ("learnloop-ui") via uiStore.
 * - When signed in, also persisted to the backend account (PATCH /profile/preferences)
 *   so it survives refreshes, logins, and other devices.
 */
function persistThemePreference(mode: ThemeMode): void {
  useUiStore.getState().setTheme(mode);

  if (!getAccessToken()) return;

  void api
    .patch<UserPreferencesDTO>('/profile/preferences', { theme: mode })
    .then((prefs) => {
      queryClient.setQueryData(['profile', 'preferences'], prefs);
      queryClient.setQueryData<UserDTO | null>(['auth', 'me'], (prev) =>
        prev ? { ...prev, preferences: prefs } : prev,
      );
      queryClient.setQueryData<UserDTO>(['profile'], (prev) =>
        prev ? { ...prev, preferences: prefs } : prev,
      );
    })
    .catch(() => {
      // Keep the local choice active; inform the user if cloud sync failed.
      useUiStore.getState().pushToast({
        title: 'Theme saved locally',
        description: 'Could not sync theme preference to your account.',
        tone: 'warning',
      });
    });
}

export interface ThemeToggleProps {
  compact?: boolean;
  className?: string;
}

const THEME_OPTIONS: ReadonlyArray<{ mode: ThemeMode; label: string; description: string }> = [
  { mode: 'light', label: 'Light', description: 'Warm paper daylight' },
  { mode: 'dark', label: 'Dark', description: 'Pine-tinted charcoal' },
  { mode: 'system', label: 'System', description: 'Match device setting' },
];

const LABELS: Record<ThemeMode, string> = {
  light: 'Light',
  dark: 'Dark',
  system: 'System',
};

function ThemeIcon({ mode, className }: { mode: ThemeMode; className?: string }) {
  const Icon = mode === 'dark' ? Moon : mode === 'light' ? Sun : Monitor;
  return <Icon className={className} strokeWidth={1.65} aria-hidden="true" />;
}

function CompactThemeMenu({ className }: { className?: string }) {
  const theme = useUiStore((s) => s.theme);
  const [open, setOpen] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const menuId = useId();
  const tooltipId = useId();

  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (event: PointerEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };

    const handleEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const activeIndex = THEME_OPTIONS.findIndex((opt) => opt.mode === theme);
    const target = itemRefs.current[activeIndex >= 0 ? activeIndex : 0];
    target?.focus();
  }, [open, theme]);

  const handleSelect = (mode: ThemeMode) => {
    persistThemePreference(mode);
    setOpen(false);
    triggerRef.current?.focus();
  };

  const handleMenuKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = itemRefs.current.filter((el): el is HTMLButtonElement => el !== null);
    if (items.length === 0) return;

    const currentIndex = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      items[(currentIndex + 1 + items.length) % items.length]?.focus();
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      items[(currentIndex - 1 + items.length) % items.length]?.focus();
    } else if (event.key === 'Home') {
      event.preventDefault();
      items[0]?.focus();
    } else if (event.key === 'End') {
      event.preventDefault();
      items[items.length - 1]?.focus();
    } else if (event.key === 'Tab') {
      setOpen(false);
    }
  };

  return (
    <div ref={containerRef} className="group relative inline-flex shrink-0">
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={`Color theme: ${LABELS[theme]}. Choose theme.`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-describedby={!open ? tooltipId : undefined}
        className={cn(
          'inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-sm border border-border-strong bg-surface-1 text-text-secondary',
          'hover:bg-surface-3 hover:text-text',
          'focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus focus-visible:outline-offset-[3px]',
          'transition-[background-color,border-color,color] duration-fast ease-paper',
          open && 'bg-surface-2 text-text border-focus',
          className,
        )}
      >
        <span
          key={theme}
          className="inline-flex items-center justify-center transition-transform duration-base ease-paper group-hover:scale-105 motion-reduce:transform-none"
        >
          <ThemeIcon mode={theme} className="h-4 w-4" />
        </span>
      </button>

      {/* Hover/focus tooltip strictly below trigger, hidden while menu is open */}
      {!open && (
        <span
          id={tooltipId}
          role="tooltip"
          className={cn(
            'pointer-events-none absolute left-1/2 top-[calc(100%+8px)] z-40 -translate-x-1/2 -translate-y-1',
            'whitespace-nowrap rounded-sm border border-border-strong bg-surface-2 px-2.5 py-1 text-[11px] font-medium leading-none text-text shadow-popover',
            'opacity-0 transition-[opacity,transform] duration-fast ease-paper',
            'group-hover:translate-y-0 group-hover:opacity-100',
            'group-focus-within:translate-y-0 group-focus-within:opacity-100',
          )}
        >
          Theme: {LABELS[theme]}
        </span>
      )}

      {/* Direct theme picker menu */}
      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label="Choose color theme"
          onKeyDown={handleMenuKeyDown}
          className={cn(
            'absolute right-0 top-[calc(100%+8px)] z-50 w-44 rounded-card border border-border bg-surface-1 p-1.5 shadow-popover',
            'flex flex-col gap-0.5',
          )}
        >
          {THEME_OPTIONS.map((option, idx) => {
            const active = theme === option.mode;
            return (
              <button
                key={option.mode}
                ref={(el) => {
                  itemRefs.current[idx] = el;
                }}
                type="button"
                role="menuitemradio"
                aria-checked={active}
                onClick={() => handleSelect(option.mode)}
                className={cn(
                  'flex w-full min-h-[40px] items-center gap-2.5 rounded-sm px-2.5 py-2 text-left transition-colors duration-fast ease-paper',
                  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus focus-visible:outline-offset-[-2px]',
                  active
                    ? 'bg-accent-soft text-accent-text'
                    : 'text-text hover:bg-surface-2',
                )}
              >
                <ThemeIcon
                  mode={option.mode}
                  className={cn(
                    'h-4 w-4 shrink-0',
                    active ? 'text-accent-text' : 'text-text-muted',
                  )}
                />
                <span className="min-w-0 flex-1 flex flex-col">
                  <span className="text-[13px] font-medium leading-tight">{option.label}</span>
                  <span
                    className={cn(
                      'text-[11px] leading-tight mt-0.5',
                      active ? 'text-accent-text' : 'text-text-muted',
                    )}
                  >
                    {option.description}
                  </span>
                </span>
                {active && (
                  <Check className="h-4 w-4 shrink-0 text-accent-text" strokeWidth={2.25} aria-hidden="true" />
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function ThemeToggle({ compact = false, className }: ThemeToggleProps) {
  const theme = useUiStore((s) => s.theme);

  if (compact) {
    return <CompactThemeMenu className={className} />;
  }

  return (
    <div
      role="group"
      aria-label="Color theme"
      className={cn(
        'inline-flex flex-wrap max-w-full items-center rounded-sm border border-border bg-surface-2 p-0.5',
        className,
      )}
    >
      {THEME_OPTIONS.map((option) => {
        const active = theme === option.mode;
        return (
          <button
            key={option.mode}
            type="button"
            onClick={() => persistThemePreference(option.mode)}
            aria-pressed={active}
            className={cn(
              'inline-flex min-h-[36px] items-center gap-1.5 rounded-sm px-2.5 py-1 text-[13px] font-medium transition-[background-color,color,border-color] duration-fast ease-paper',
              'focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus focus-visible:outline-offset-2',
              active
                ? 'bg-surface-1 text-text border border-border-strong'
                : 'border border-transparent text-text-muted hover:text-text',
            )}
          >
            <ThemeIcon
              mode={option.mode}
              className={cn(
                'h-3.5 w-3.5 transition-transform duration-base ease-paper',
                active && 'scale-105',
              )}
            />
            <span>{option.label}</span>
          </button>
        );
      })}
    </div>
  );
}
