import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, Plus, Settings } from 'lucide-react';
import { BrandLogo, Button, ThemeToggle } from '@/components/ui';
import { useCurrentUser, useLogout } from '@/hooks';
import { cn } from '@/lib/cn';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Today' },
  { to: '/analytics', label: 'Analytics' },
  { to: '/settings', label: 'Settings' },
];

export function TopNav() {
  const { data: user } = useCurrentUser();
  const logout = useLogout();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout.mutateAsync();
    navigate('/', { replace: true });
  };

  return (
    <header className="sticky top-0 z-30 w-full min-h-14 border-b border-border bg-bg">
      <div className="mx-auto flex h-14 w-full max-w-shell 2xl:max-w-shell-wide items-center justify-between gap-2 sm:gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3 md:gap-4 lg:gap-6 min-w-0">
          <Link
            to="/dashboard"
            className="shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm"
          >
            <BrandLogo markSize={22} />
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-0.5 lg:gap-1 min-w-0">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'shrink-0 whitespace-nowrap px-2.5 lg:px-3 py-1.5 rounded-sm text-[14px] font-medium transition-colors duration-fast ease-paper',
                    isActive
                      ? 'bg-surface-2 text-ink'
                      : 'text-ink-muted hover:text-ink hover:bg-surface-2/60',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
          <Link to="/courses/new" className="hidden sm:inline-flex shrink-0">
            <Button variant="primary" size="sm" leftIcon={<Plus className="h-3.5 w-3.5" strokeWidth={2} />}>
              New course
            </Button>
          </Link>

          <ThemeToggle compact />

          {user && (
            <div className="hidden md:flex items-center gap-1 pl-1.5 lg:pl-2 border-l border-border">
              <Link
                to="/settings"
                aria-label={`Account settings (${user.display_name})`}
                className="flex items-center gap-2 rounded-sm p-1.5 lg:px-2 lg:py-1 text-[13px] text-ink-muted hover:text-ink hover:bg-surface-2 transition-colors min-w-0"
                title={user.email}
              >
                <Settings className="h-4 w-4 shrink-0" strokeWidth={1.5} />
                <span className="hidden lg:inline max-w-[clamp(5rem,10vw,9rem)] truncate">
                  {user.display_name}
                </span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                disabled={logout.isPending}
                aria-label="Log out"
                title="Log out"
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-sm text-ink-muted hover:text-ink hover:bg-surface-2 transition-colors disabled:opacity-50"
              >
                <LogOut className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
