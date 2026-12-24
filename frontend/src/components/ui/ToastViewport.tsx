import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { cn } from '@/lib/cn';
import { useUiStore, type ToastTone } from '@/stores/uiStore';

const TONE_STYLES: Record<ToastTone, string> = {
  info: 'border-border-strong bg-surface-1 text-text',
  success: 'border-success/40 bg-surface-1 text-text',
  warning: 'border-warning/40 bg-surface-1 text-text',
  danger: 'border-danger/40 bg-surface-1 text-text',
};

function ToastIcon({ tone }: { tone: ToastTone }) {
  const cls = 'h-[18px] w-[18px] shrink-0 mt-0.5';
  if (tone === 'success') return <CheckCircle2 className={cn(cls, 'text-success')} strokeWidth={1.75} />;
  if (tone === 'warning') return <AlertTriangle className={cn(cls, 'text-warning')} strokeWidth={1.75} />;
  if (tone === 'danger') return <XCircle className={cn(cls, 'text-danger')} strokeWidth={1.75} />;
  return <Info className={cn(cls, 'text-text-muted')} strokeWidth={1.75} />;
}

export function ToastViewport() {
  const toasts = useUiStore((s) => s.toasts);
  const dismissToast = useUiStore((s) => s.dismissToast);

  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      aria-relevant="additions text"
      className="fixed inset-x-4 bottom-[var(--bottom-bar-offset)] z-[60] flex max-w-[min(calc(100vw-2rem),24rem)] flex-col gap-2 pointer-events-none sm:inset-x-auto sm:right-4 sm:w-full md:bottom-4"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          role={toast.tone === 'danger' ? 'alert' : 'status'}
          className={cn(
            'pointer-events-auto flex items-start gap-2.5 rounded-card border px-4 py-3 shadow-popover',
            'transition-all duration-base ease-paper',
            TONE_STYLES[toast.tone],
          )}
        >
          <ToastIcon tone={toast.tone} />
          <div className="min-w-0 flex-1">
            <p className="text-[14px] font-medium leading-snug text-ink">{toast.title}</p>
            {toast.description && (
              <p className="mt-0.5 text-[13px] leading-snug text-ink-muted">{toast.description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={() => dismissToast(toast.id)}
            aria-label="Dismiss notification"
            className="shrink-0 rounded-sm p-0.5 text-ink-muted hover:text-ink hover:bg-surface-2 transition-colors duration-fast"
          >
            <X className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      ))}
    </div>
  );
}
