import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button, Input } from '@/components/ui';
import { AuthLayout } from '@/features/auth/AuthLayout';
import { extractApiErrorMessage, useLogin } from '@/hooks';
import { getSafeInternalRedirect } from '@/lib/uiHelpers';
import { parseYouTubeUrl } from '@/lib/urlParser';

export function LoginPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const login = useLogin();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  const nextUrl = params.get('next');
  const rawPendingVideoUrl = params.get('url');
  const parsedPendingVideo = rawPendingVideoUrl ? parseYouTubeUrl(rawPendingVideoUrl) : null;
  const pendingVideoUrl = parsedPendingVideo?.normalizedUrl ?? null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await login.mutateAsync({ email: email.trim(), password });
      if (pendingVideoUrl) {
        navigate(`/courses/new?url=${encodeURIComponent(pendingVideoUrl)}`, { replace: true });
      } else {
        navigate(getSafeInternalRedirect(nextUrl, '/dashboard'), { replace: true });
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Invalid email or password.'));
    }
  };

  const signupLink = pendingVideoUrl
    ? `/signup?url=${encodeURIComponent(pendingVideoUrl)}`
    : '/signup';

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Pick up right where you paused in your study plan."
      footer={
        <>
          New to Kramet Learn?{' '}
          <Link to={signupLink} className="font-medium text-ink underline underline-offset-4 hover:text-accent-text">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3.5 sm:space-y-4">
        {pendingVideoUrl && (
          <div className="rounded-sm bg-surface-2 border border-border px-3 py-2 text-[13px] text-ink-muted break-words">
            Log in to import your YouTube lecture into a structured study plan.
          </div>
        )}

        <Input
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />

        <div className="space-y-1.5">
          <Input
            label="Password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Your password"
          />
          <div className="text-right">
            <Link
              to="/forgot-password"
              className="text-[12px] text-ink-muted hover:text-ink underline underline-offset-2"
            >
              Forgot password?
            </Link>
          </div>
        </div>

        {error && (
          <p role="alert" className="rounded-sm border border-danger/40 bg-danger/10 px-3 py-2 text-[13px] text-danger break-words">
            {error}
          </p>
        )}

        <Button type="submit" variant="primary" className="w-full" loading={login.isPending}>
          Log in
        </Button>
      </form>
    </AuthLayout>
  );
}

export default LoginPage;
