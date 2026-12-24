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
      className="fixed inset-x-0 bottom-0 z-30 w-full max-w-full md:hidden border-t border-border bg-bg pb-[env(safe-area-inset-bottom,0px)] pl-[env(safe-area-inset-left,0px)] pr-[env(safe-area-inset-right,0px)]"
    >
      <div className="grid grid-cols-4 w-full">
        {ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              cn(
                'flex min-h-[56px] min-w-0 flex-col items-center justify-center gap-0.5 px-1 py-1 text-[11px] font-medium transition-colors',
                isActive ? 'text-accent-text' : 'text-text-muted hover:text-text',
              )
            }
          >
            {({ isActive }) => (
              <>
                {item.icon === 'today' && <CalendarDays className="h-5 w-5 shrink-0" strokeWidth={1.75} />}
                {item.icon === 'courses' && <BookOpen className="h-5 w-5 shrink-0" strokeWidth={1.75} />}
                {item.icon === 'streak' && (
                  isActive ? (
                    <FlameIcon size={20} active />
                  ) : (
                    <BarChart3 className="h-5 w-5 shrink-0" strokeWidth={1.75} />
                  )
                )}
                {item.icon === 'profile' && <User className="h-5 w-5 shrink-0" strokeWidth={1.75} />}
                <span className="max-w-full truncate leading-tight">{item.label}</span>
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
