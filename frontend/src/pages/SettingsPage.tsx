import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Download, KeyRound, Trash2 } from 'lucide-react';
import { AppShell } from '@/components/layout';
import { Button, Card, Chip, Dialog, Input, Select, ThemeToggle } from '@/components/ui';
import {
  extractApiErrorMessage,
  useBYOKStatus,
  useCurrentUser,
  useDeleteAccount,
  useExportUserData,
  useTimezoneOptions,
  useUpdatePreferences,
  useUpdateProfile,
} from '@/hooks';
import { useUiStore } from '@/stores/uiStore';

export function SettingsPage() {
  const navigate = useNavigate();
  const pushToast = useUiStore((s) => s.pushToast);
  const { data: user } = useCurrentUser();
  const { data: byokStatus } = useBYOKStatus();
  const timezoneOptions = useTimezoneOptions();

  const updateProfile = useUpdateProfile();
  const updatePrefs = useUpdatePreferences();
  const exportData = useExportUserData();
  const deleteAccount = useDeleteAccount();

  const [displayName, setDisplayName] = useState(user?.display_name ?? '');
  const [timezone, setTimezone] = useState(user?.preferences?.timezone ?? 'UTC');
  const [dailyGoal, setDailyGoal] = useState(String(user?.preferences?.daily_goal_minutes ?? 45));
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deletePhrase, setDeletePhrase] = useState('');

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name);
      if (user.preferences) {
        setTimezone(user.preferences.timezone);
        setDailyGoal(String(user.preferences.daily_goal_minutes));
      }
    }
  }, [user]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    const goalNum = Number.parseInt(dailyGoal, 10);
    if (!Number.isFinite(goalNum) || goalNum < 5 || goalNum > 600) {
      pushToast({ title: 'Daily goal must be 5–600 minutes', tone: 'danger' });
      return;
    }
    try {
      await updateProfile.mutateAsync({ display_name: displayName.trim() });
      await updatePrefs.mutateAsync({
        timezone,
        daily_goal_minutes: goalNum,
        theme: useUiStore.getState().theme,
      });
      pushToast({ title: 'Settings saved', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Save failed', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleExport = async () => {
    try {
      const json = await exportData.mutateAsync();
      const blob = new Blob([JSON.stringify(json, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'kramet-learn-export.json';
      a.click();
      URL.revokeObjectURL(url);
      pushToast({ title: 'Export downloaded', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Export failed', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleDelete = async () => {
    try {
      await deleteAccount.mutateAsync();
      pushToast({ title: 'Account deleted', tone: 'info' });
      navigate('/', { replace: true });
    } catch (err) {
      pushToast({ title: 'Delete failed', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-[min(100%,44rem)] space-y-5 lg:space-y-6 min-w-0">
        <header className="space-y-1 border-b border-border pb-3.5 lg:pb-4">
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            Preferences
          </p>
          <h1 className="font-serif text-[clamp(1.625rem,1.25rem+1.2vw,2rem)] font-medium leading-tight text-ink">
            Settings
          </h1>
        </header>

        <Card variant="index" className="p-4 sm:p-5 min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-3 min-w-0">
              <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-sm border border-border bg-surface-2 text-ink">
                <KeyRound className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <div className="space-y-0.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-serif text-[20px] font-medium text-ink">API Providers</h2>
                  <Chip tone={byokStatus?.setup_complete ? 'done' : 'accent'} mono>
                    {byokStatus?.setup_complete ? 'BYOK Ready' : 'Action required'}
                  </Chip>
                </div>
                <p className="text-[13px] text-ink-muted">
                  Configure your encrypted YouTube Data API v3, primary AI (Gemini), and backup AI
                  (Groq) keys.
                </p>
              </div>
            </div>
            <Link to="/settings/api-providers" className="w-full sm:w-auto shrink-0">
              <Button
                variant="secondary"
                size="sm"
                className="w-full sm:w-auto"
                rightIcon={<ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Manage keys
              </Button>
            </Link>
          </div>
        </Card>

        <Card variant="index" className="p-4 sm:p-5 min-w-0">
          <form onSubmit={handleSave} className="space-y-4 min-w-0">
            <Input
              label="Display name"
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
            <Input label="Email" value={user?.email ?? ''} disabled />
            <Select
              label="Timezone"
              hint="Used for future daily streak boundaries; past dates never shift."
              options={timezoneOptions}
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            />
            <Input
              label="Daily study goal (minutes)"
              type="number"
              min={5}
              max={600}
              value={dailyGoal}
              onChange={(e) => setDailyGoal(e.target.value)}
            />
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-dashed border-border pt-4">
              <span className="text-[14px] font-medium text-ink">Appearance</span>
              <ThemeToggle />
            </div>
            <div className="flex justify-end pt-2">
              <Button
                type="submit"
                variant="primary"
                className="w-full sm:w-auto"
                loading={updateProfile.isPending || updatePrefs.isPending}
              >
                Save changes
              </Button>
            </div>
          </form>
        </Card>

        <Card className="p-4 sm:p-5 space-y-3 min-w-0">
          <h2 className="font-serif text-[20px] font-medium text-ink">Your data</h2>
          <p className="text-[14px] text-ink-muted">
            Download a JSON copy of your profile, courses, notes, schedules, quizzes, and streak
            history.
          </p>
          <Button
            variant="secondary"
            className="w-full sm:w-auto"
            loading={exportData.isPending}
            leftIcon={<Download className="h-4 w-4" strokeWidth={1.5} />}
            onClick={handleExport}
          >
            Export JSON data
          </Button>
        </Card>

        <Card className="p-4 sm:p-5 space-y-3 border-danger/45 min-w-0">
          <h2 className="font-serif text-[20px] font-medium text-danger">Delete account</h2>
          <p className="text-[14px] text-ink-muted">
            Permanently deletes your account and all courses, schedules, notes, and learning logs.
            This action cannot be undone.
          </p>
          <Button
            variant="danger"
            className="w-full sm:w-auto"
            leftIcon={<Trash2 className="h-4 w-4" strokeWidth={1.5} />}
            onClick={() => setConfirmDelete(true)}
          >
            Delete my account
          </Button>
        </Card>
      </div>

      <Dialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title="Delete your account?"
        description="Type DELETE below to confirm permanent removal of all your data."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
            <Button
              variant="danger"
              disabled={deletePhrase !== 'DELETE'}
              loading={deleteAccount.isPending}
              onClick={handleDelete}
            >
              Confirm delete
            </Button>
          </>
        }
      >
        <Input
          label="Confirmation"
          placeholder="DELETE"
          value={deletePhrase}
          onChange={(e) => setDeletePhrase(e.target.value)}
        />
      </Dialog>
    </AppShell>
  );
}

export default SettingsPage;
