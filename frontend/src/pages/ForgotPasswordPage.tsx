import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button, Input } from '@/components/ui';
import { AuthLayout } from '@/features/auth/AuthLayout';
import { extractApiErrorMessage, useForgotPassword } from '@/hooks';

export function ForgotPasswordPage() {
  const forgot = useForgotPassword();
  const [email, setEmail] = useState('');
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSentMessage(null);
    try {
      const res = await forgot.mutateAsync(email.trim());
      setSentMessage(res.message);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to submit reset request.'));
    }
  };

  return (
    <AuthLayout
      title="Reset password"
      subtitle="Enter your email address and we will queue a password reset link if an account exists."
      footer={
        <Link to="/login" className="font-medium text-ink underline underline-offset-4 hover:text-accent-text">
          Back to log in
        </Link>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3.5 sm:space-y-4">
        <Input
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />

        {sentMessage && (
          <p role="status" className="rounded-sm border border-done/40 bg-[var(--done-wash)] px-3 py-2 text-[13px] text-done break-words">
            {sentMessage}
          </p>
        )}

        {error && (
          <p role="alert" className="rounded-sm border border-danger/40 bg-danger/10 px-3 py-2 text-[13px] text-danger break-words">
            {error}
          </p>
        )}

        <Button type="submit" variant="primary" className="w-full" loading={forgot.isPending}>
          Send reset link
        </Button>
      </form>
    </AuthLayout>
  );
}

export default ForgotPasswordPage;
