import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, Plus, Settings } from 'lucide-react';
import { BrandLogo, Button, ThemeToggle } from '@/components/ui';
import { useScrolled } from '@/hooks/useScrolled';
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
  const scrolled = useScrolled(8);

  const handleLogout = async () => {
    await logout.mutateAsync();
    navigate('/', { replace: true });
  };

  return (
    <header
      className={cn(
        'sticky top-0 z-30 w-full h-[72px] border-b transition-[background-color,border-color,backdrop-filter] duration-base ease-paper',
        scrolled ? 'kl-nav-scrolled' : 'border-border bg-bg',
      )}
    >
      <div className="mx-auto flex h-full w-full max-w-shell 2xl:max-w-shell-wide items-center justify-between gap-3 sm:gap-5 px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-4 md:gap-6 lg:gap-8 min-w-0">
          <Link
            to="/dashboard"
            className="shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus rounded-sm"
          >
            <BrandLogo markSize={24} />
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-1 min-w-0">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'shrink-0 whitespace-nowrap px-3.5 py-2 rounded-sm text-[14px] font-medium transition-colors duration-fast ease-paper',
                    isActive
                      ? 'bg-surface-2 text-text'
                      : 'text-text-muted hover:text-text hover:bg-surface-1',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
          <Link to="/courses/new" className="hidden sm:inline-flex shrink-0">
            <Button
              variant="primary"
              size="md"
              className="h-10 px-3.5"
              leftIcon={<Plus className="h-[18px] w-[18px]" strokeWidth={1.75} />}
            >
              New course
            </Button>
          </Link>

          <ThemeToggle compact className="h-10 w-10" />

          {user && (
            <div className="hidden md:flex items-center gap-1 pl-2.5 border-l border-border">
              <Link
                to="/settings"
                aria-label={`Account settings (${user.display_name})`}
                className="flex h-10 items-center gap-2 rounded-sm px-2.5 text-[13px] font-medium text-text-secondary hover:text-text hover:bg-surface-2 transition-colors min-w-0"
                title={user.email}
              >
                <Settings className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} />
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
                className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-sm text-text-muted hover:text-text hover:bg-surface-2 transition-colors disabled:opacity-50"
              >
                <LogOut className="h-[18px] w-[18px]" strokeWidth={1.75} />
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
