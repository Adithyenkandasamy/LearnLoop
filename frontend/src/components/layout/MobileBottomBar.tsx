import { NavLink } from 'react-router-dom';
import { BarChart3, BookOpen, CalendarDays, User } from 'lucide-react';
import { FlameIcon } from '@/components/ui';
import { cn } from '@/lib/cn';

const ITEMS = [
  { to: '/dashboard', label: 'Today', icon: 'today' as const },
  { to: '/courses/new', label: 'Courses', icon: 'courses' as const },
  { to: '/analytics', label: 'Streak', icon: 'streak' as const },
  { to: '/settings', label: 'Profile', icon: 'profile' as const },
];

export function MobileBottomBar() {
  return (
    <nav
      aria-label="Mobile navigation"
      className="fixed inset-x-0 bottom-0 z-30 md:hidden border-t border-border bg-surface pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-4">
        {ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              cn(
                'flex min-h-[52px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors',
                isActive ? 'text-accent-text' : 'text-ink-muted hover:text-ink',
              )
            }
          >
            {({ isActive }) => (
              <>
                {item.icon === 'today' && <CalendarDays className="h-5 w-5" strokeWidth={1.5} />}
                {item.icon === 'courses' && <BookOpen className="h-5 w-5" strokeWidth={1.5} />}
                {item.icon === 'streak' && (
                  isActive ? (
                    <FlameIcon size={20} active />
                  ) : (
                    <BarChart3 className="h-5 w-5" strokeWidth={1.5} />
                  )
                )}
                {item.icon === 'profile' && <User className="h-5 w-5" strokeWidth={1.5} />}
                <span>{item.label}</span>
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
