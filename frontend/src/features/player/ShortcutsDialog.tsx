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
      <ul className="divide-y divide-border">
        {SHORTCUTS.map((item) => (
          <li key={item.key} className="flex items-center justify-between py-2.5 text-[14px]">
            <span className="text-ink-muted">{item.desc}</span>
            <kbd className="rounded-sm border border-border bg-surface-2 px-2 py-0.5 font-mono text-[12px] text-ink">
              {item.key}
            </kbd>
          </li>
        ))}
      </ul>
    </Dialog>
  );
}
