import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, X } from 'lucide-react';
import { Button, Card } from '@/components/ui';
import {
  extractApiErrorMessage,
  useBYOKMutations,
  useBYOKNotifications,
  type UserNotificationDTO,
} from '@/hooks';
import { useUiStore } from '@/stores/uiStore';

const ROTATION_REMINDER_KIND = 'api_key_rotation_reminder';

export interface RotationReminderBannerProps {
  notifications?: UserNotificationDTO[];
  onDismiss?: (notificationId: string) => Promise<void> | void;
  dismissingId?: string | null;
}

export function RotationReminderBanner({
  notifications: notificationsProp,
  onDismiss: onDismissProp,
  dismissingId: dismissingIdProp,
}: RotationReminderBannerProps = {}) {
  const pushToast = useUiStore((s) => s.pushToast);
  const query = useBYOKNotifications(notificationsProp === undefined);
  const { dismissNotification } = useBYOKMutations();

  const source = notificationsProp ?? query.data ?? [];
  const activeReminders = source.filter(
    (item) => item.kind === ROTATION_REMINDER_KIND && !item.dismissed_at,
  );

  if (activeReminders.length === 0) return null;

  const handleDismiss = async (notificationId: string) => {
    if (onDismissProp) {
      await onDismissProp(notificationId);
      return;
    }
    try {
      await dismissNotification.mutateAsync(notificationId);
    } catch (err) {
      pushToast({
        title: 'Could not dismiss reminder',
        description: extractApiErrorMessage(err),
        tone: 'danger',
      });
    }
  };

  const activeDismissingId =
    dismissingIdProp !== undefined
      ? dismissingIdProp
      : dismissNotification.isPending
        ? (dismissNotification.variables ?? null)
        : null;

  return (
    <div className="space-y-2.5 min-w-0" role="region" aria-label="API key rotation reminders">
      {activeReminders.map((reminder) => {
        const providerLabel = reminder.provider
          ? reminder.provider.charAt(0).toUpperCase() + reminder.provider.slice(1)
          : null;
        const targetUrl = reminder.action_url || '/settings/api-providers';

        return (
          <Card
            key={reminder.id}
            variant="surface"
            className="border-warning/35 bg-warning-soft/60 p-4 min-w-0"
            role="status"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 min-w-0">
              <div className="flex items-start gap-2.5 min-w-0">
                <AlertTriangle
                  className="h-[18px] w-[18px] shrink-0 mt-0.5 text-warning"
                  strokeWidth={1.75}
                />
                <div className="space-y-0.5 min-w-0">
                  <p className="text-[13.5px] font-semibold text-text break-words">
                    {providerLabel
                      ? `${providerLabel} API key rotation reminder`
                      : reminder.title}
                  </p>
                  <p className="text-[12.5px] text-text-secondary leading-relaxed break-words">
                    {reminder.message}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <Link to={targetUrl} className="inline-block">
                  <Button
                    variant="secondary"
                    size="sm"
                    rightIcon={<ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  >
                    API Providers
                  </Button>
                </Link>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  loading={activeDismissingId === reminder.id}
                  leftIcon={<X className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  onClick={() => handleDismiss(reminder.id)}
                >
                  Dismiss
                </Button>
              </div>
            </div>
          </Card>
        );
      })}
    </div>
  );
}
