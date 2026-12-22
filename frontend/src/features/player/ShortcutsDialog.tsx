import { Dialog } from '@/components/ui';

const SHORTCUTS = [
  { key: 'F', desc: 'Toggle distraction-free mode' },
  { key: 'J', desc: 'Previous lesson' },
  { key: 'K', desc: 'Next lesson' },
  { key: 'N', desc: 'Open new timestamped note' },
  { key: '?', desc: 'Show keyboard shortcuts' },
];

export function ShortcutsDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Keyboard shortcuts" size="sm">
      <ul className="divide-y divide-border min-w-0">
        {SHORTCUTS.map((item) => (
          <li
            key={item.key}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 py-2 sm:py-2.5 text-[13px] sm:text-[14px]"
          >
            <span className="min-w-0 text-ink-muted break-words">{item.desc}</span>
            <kbd className="inline-flex min-w-[1.75rem] shrink-0 items-center justify-center rounded-sm border border-border bg-surface-2 px-2 py-0.5 font-mono text-[12px] text-ink">
              {item.key}
            </kbd>
          </li>
        ))}
      </ul>
    </Dialog>
  );
}
