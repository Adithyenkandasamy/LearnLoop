import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button, Input, Select } from '@/components/ui';
import { AuthLayout } from '@/features/auth/AuthLayout';
import {
  detectBrowserTimezone,
  extractApiErrorMessage,
  useSignup,
  useTimezoneOptions,
} from '@/hooks';
import { parseYouTubeUrl } from '@/lib/urlParser';

export function SignupPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const signup = useSignup();
  const timezoneOptions = useTimezoneOptions();

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [timezone, setTimezone] = useState(() => detectBrowserTimezone());
  const [error, setError] = useState<string | null>(null);

  const rawPendingVideoUrl = params.get('url');
  const parsedPendingVideo = rawPendingVideoUrl ? parseYouTubeUrl(rawPendingVideoUrl) : null;
  const pendingVideoUrl = parsedPendingVideo?.normalizedUrl ?? null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    try {
      await signup.mutateAsync({
        display_name: displayName.trim(),
        email: email.trim(),
        password,
        timezone,
      });
      if (pendingVideoUrl) {
        navigate(`/courses/new?url=${encodeURIComponent(pendingVideoUrl)}`, { replace: true });
      } else {
        navigate('/dashboard', { replace: true });
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not create your account.'));
    }
  };

  const loginLink = pendingVideoUrl
    ? `/login?url=${encodeURIComponent(pendingVideoUrl)}`
    : '/login';

  return (
    <AuthLayout
      title="Start your loop"
      subtitle="Create a free account to build schedules, track streaks, and keep video-linked notes."
      footer={
        <>
          Already have an account?{' '}
          <Link to={loginLink} className="font-medium text-ink underline underline-offset-4 hover:text-accent-text">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3 sm:space-y-3.5">
        {pendingVideoUrl && (
          <div className="rounded-sm bg-surface-2 border border-border px-3 py-2 text-[13px] text-ink break-words">
            Your YouTube link is saved — we will open it right after signup.
          </div>
        )}

        <Input
          label="Name"
          type="text"
          autoComplete="name"
          required
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          placeholder="How should we greet you?"
        />

        <Input
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />

        <Input
          label="Password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          hint="At least 8 characters."
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Create a password"
        />

        <Select
          label="Timezone"
          hint="Detected automatically for accurate daily streaks."
          options={timezoneOptions}
          value={timezone}
          onChange={(e) => setTimezone(e.target.value)}
        />

        {error && (
          <p role="alert" className="rounded-sm border border-danger/40 bg-danger/10 px-3 py-2 text-[13px] text-danger break-words">
            {error}
          </p>
        )}

        <Button type="submit" variant="primary" className="w-full" loading={signup.isPending}>
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}

export default SignupPage;
