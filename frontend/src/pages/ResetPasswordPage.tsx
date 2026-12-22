import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Button, Input } from '@/components/ui';
import { AuthLayout } from '@/features/auth/AuthLayout';
import { extractApiErrorMessage, useResetPassword } from '@/hooks';

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const reset = useResetPassword();

  const [token, setToken] = useState(params.get('token') ?? '');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [doneMessage, setDoneMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    if (password !== confirm) {
      setError('Passwords do not match.');
      return;
    }
    try {
      const res = await reset.mutateAsync({ token: token.trim(), new_password: password });
      setDoneMessage(res.message);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Invalid or expired reset token.'));
    }
  };

  return (
    <AuthLayout
      title="Set a new password"
      subtitle="Use the token from your reset email to choose a new password."
      footer={
        <Link to="/login" className="font-medium text-ink underline underline-offset-4 hover:text-accent-text">
          Go to log in
        </Link>
      }
    >
      {doneMessage ? (
        <div className="space-y-3.5 sm:space-y-4">
          <p role="status" className="rounded-sm border border-done/40 bg-[var(--done-wash)] px-3 py-2 text-[14px] text-done break-words">
            {doneMessage}
          </p>
          <Link to="/login" className="block">
            <Button variant="primary" className="w-full">Log in with new password</Button>
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-3.5 sm:space-y-4">
          <Input
            label="Reset token"
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste reset token"
          />

          <Input
            label="New password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
          />

          <Input
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            placeholder="Repeat new password"
          />

          {error && (
            <p role="alert" className="rounded-sm border border-danger/40 bg-danger/10 px-3 py-2 text-[13px] text-danger break-words">
              {error}
            </p>
          )}

          <Button type="submit" variant="primary" className="w-full" loading={reset.isPending}>
            Update password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}

export default ResetPasswordPage;
