import { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Eye,
  EyeOff,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { Button, Card, Chip, Input, Select } from '@/components/ui';
import type {
  CredentialDTO,
  ModelInfoDTO,
  ProviderCatalogItemDTO,
  ValidationStatus,
} from '@/hooks';
import { cn } from '@/lib/cn';

function formatLifecycleDate(iso: string | null | undefined): string {
  if (!iso) return 'Never';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return 'Never';
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function statusMeta(
  status: ValidationStatus | null | undefined,
): { label: string; tone: 'done' | 'danger' | 'accent' | 'neutral' } {
  switch (status) {
    case 'valid':
      return { label: 'Connected', tone: 'done' };
    case 'invalid':
      return { label: 'Invalid key', tone: 'danger' };
    case 'quota_exceeded':
      return { label: 'Quota exceeded', tone: 'danger' };
    case 'api_not_enabled':
      return { label: 'API not enabled', tone: 'danger' };
    case 'error':
      return { label: 'Connection error', tone: 'danger' };
    case 'pending':
      return { label: 'Needs validation', tone: 'accent' };
    default:
      return { label: 'Not configured', tone: 'neutral' };
  }
}

export interface BYOKKeySectionProps {
  title: string;
  subtitle: string;
  badge?: string;
  providers: ProviderCatalogItemDTO[];
  selectedProvider: string;
  onProviderChange?: (slug: string) => void;
  credential: CredentialDTO | null;
  showModelSelector?: boolean;
  selectedModel?: string;
  discoveredModels?: ModelInfoDTO[];
  isLoadingModels?: boolean;
  onRefreshModels?: () => void;
  onModelChange?: (model: string) => void;
  onSave: (payload: {
    provider: string;
    apiKey: string;
    baseUrl: string;
    model?: string;
  }) => Promise<void>;
  onTest: (credentialId: string) => Promise<void>;
  onDelete: (credentialId: string) => Promise<void>;
  onSaveModelOnly?: (model: string) => Promise<void>;
  onMarkRotated?: (credentialId: string) => Promise<void>;
  onDismissReminder?: (credentialId: string) => Promise<void>;
  isSaving?: boolean;
  isTesting?: boolean;
  isDeleting?: boolean;
  isMarkingRotated?: boolean;
  isDismissingReminder?: boolean;
  testFeedback?: { ok: boolean; message: string } | null;
  footerSlot?: React.ReactNode;
}

export function BYOKKeySection({
  title,
  subtitle,
  badge,
  providers,
  selectedProvider,
  onProviderChange,
  credential,
  showModelSelector = false,
  selectedModel = '',
  discoveredModels = [],
  isLoadingModels = false,
  onRefreshModels,
  onModelChange,
  onSave,
  onTest,
  onDelete,
  onSaveModelOnly,
  onMarkRotated,
  onDismissReminder,
  isSaving = false,
  isTesting = false,
  isDeleting = false,
  isMarkingRotated = false,
  isDismissingReminder = false,
  testFeedback,
  footerSlot,
}: BYOKKeySectionProps) {
  const [apiKey, setApiKey] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [modelInput, setModelInput] = useState(selectedModel);
  const [showKey, setShowKey] = useState(false);

  const activeSpec = useMemo(
    () => providers.find((p) => p.slug === selectedProvider) ?? providers[0] ?? null,
    [providers, selectedProvider],
  );

  useEffect(() => {
    setApiKey('');
    setShowKey(false);
    setBaseUrl(credential?.base_url_host ?? '');
  }, [selectedProvider, credential?.id, credential?.base_url_host]);

  useEffect(() => {
    if (selectedModel) {
      setModelInput(selectedModel);
    } else if (activeSpec?.suggested_models?.length) {
      setModelInput(activeSpec.suggested_models[0] ?? '');
    } else {
      setModelInput('');
    }
  }, [selectedModel, activeSpec]);

  const modelOptions = useMemo(() => {
    const seen = new Set<string>();
    const options: { value: string; label: string }[] = [];
    for (const m of discoveredModels) {
      if (!seen.has(m.id)) {
        seen.add(m.id);
        options.push({
          value: m.id,
          label: m.display_name && m.display_name !== m.id ? `${m.display_name} (${m.id})` : m.id,
        });
      }
    }
    for (const id of activeSpec?.suggested_models ?? []) {
      if (!seen.has(id)) {
        seen.add(id);
        options.push({ value: id, label: id });
      }
    }
    return options;
  }, [discoveredModels, activeSpec]);

  const statusInfo = statusMeta(credential?.validation_status);
  const needsBaseUrl = Boolean(activeSpec?.requires_base_url);
  const showBaseUrl = Boolean(activeSpec?.requires_base_url || activeSpec?.supports_base_url_override);
  const canSaveKey = Boolean(apiKey.trim()) && (!needsBaseUrl || Boolean(baseUrl.trim()));
  const canSaveModelOnly =
    Boolean(onSaveModelOnly) && Boolean(credential) && Boolean(modelInput.trim()) && !apiKey.trim();

  const handleSave = async () => {
    if (!activeSpec) return;
    if (!canSaveKey && canSaveModelOnly && onSaveModelOnly) {
      await onSaveModelOnly(modelInput.trim());
      return;
    }
    await onSave({
      provider: activeSpec.slug,
      apiKey: apiKey.trim(),
      baseUrl: baseUrl.trim(),
      model: showModelSelector ? modelInput.trim() : undefined,
    });
    setApiKey('');
    setShowKey(false);
  };

  return (
    <Card variant="index" className="p-4 sm:p-5 space-y-4 min-w-0">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-3 min-w-0">
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-serif text-[20px] font-medium text-ink">{title}</h2>
            {badge && (
              <Chip tone="accent" mono>
                {badge}
              </Chip>
            )}
          </div>
          <p className="text-[13px] text-ink-muted leading-relaxed">{subtitle}</p>
        </div>
        <Chip tone={statusInfo.tone} mono>
          {credential?.validation_status === 'valid' && (
            <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.75} />
          )}
          {statusInfo.label}
        </Chip>
      </div>

      {onProviderChange && providers.length > 1 && (
        <div className="space-y-1.5">
          <Select
            label="Provider"
            value={selectedProvider}
            onChange={(e) => onProviderChange(e.target.value)}
            options={providers.map((p) => ({
              value: p.slug,
              label:
                p.supports_video_analysis
                  ? `${p.display_name} (Supports YouTube video)`
                  : p.display_name,
            }))}
          />
          {activeSpec && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-ink-muted">
              <span className="min-w-0 break-words">{activeSpec.description}</span>
              {activeSpec.docs_url && (
                <a
                  href={activeSpec.docs_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex shrink-0 items-center gap-1 font-mono text-[11px] text-accent-text hover:underline"
                >
                  Get key <ExternalLink className="h-3 w-3" strokeWidth={1.75} />
                </a>
              )}
            </div>
          )}
        </div>
      )}

      {!onProviderChange && activeSpec && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-ink-muted">
          <span className="min-w-0 break-words">{activeSpec.description}</span>
          {activeSpec.docs_url && (
            <a
              href={activeSpec.docs_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex shrink-0 items-center gap-1 font-mono text-[11px] text-accent-text hover:underline"
            >
              Get key <ExternalLink className="h-3 w-3" strokeWidth={1.75} />
            </a>
          )}
        </div>
      )}

      {credential && (
        <div className="rounded-sm border border-border bg-surface-2/70 px-3 py-2.5 text-[12px] space-y-2.5 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              <ShieldCheck className="h-4 w-4 shrink-0 text-done" strokeWidth={1.75} />
              <span className="font-mono text-ink tabular-nums break-all">
                Saved key: {credential.key_hint}
              </span>
              {credential.base_url_host && (
                <span className="font-mono text-ink-muted truncate max-w-full">
                  ({credential.base_url_host})
                </span>
              )}
            </div>
            <span className="font-mono text-[11px] text-ink-muted whitespace-nowrap">
              {statusInfo.label}
            </span>
          </div>

          <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-3 gap-y-2 border-t border-dashed border-border pt-2 min-w-0">
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                Connected
              </dt>
              <dd className="font-mono text-[11px] text-ink tabular-nums truncate">
                {formatLifecycleDate(credential.created_at)}
              </dd>
            </div>
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                Last validated
              </dt>
              <dd className="font-mono text-[11px] text-ink tabular-nums truncate">
                {formatLifecycleDate(credential.last_validated_at)}
              </dd>
            </div>
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                Last used
              </dt>
              <dd className="font-mono text-[11px] text-ink tabular-nums truncate">
                {formatLifecycleDate(credential.last_used_at)}
              </dd>
            </div>
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                Last rotated
              </dt>
              <dd className="font-mono text-[11px] text-ink tabular-nums truncate">
                {formatLifecycleDate(credential.last_rotated_at)}
              </dd>
            </div>
          </dl>
        </div>
      )}

      {credential?.rotation_due && (
        <div
          role="status"
          className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 rounded-sm border border-accent/50 bg-accent/10 px-3 py-2.5 text-[12px] text-ink min-w-0"
        >
          <div className="flex items-start gap-2 min-w-0">
            <AlertTriangle
              className="h-4 w-4 shrink-0 mt-0.5 text-accent-text"
              strokeWidth={1.75}
            />
            <p className="min-w-0 break-words leading-relaxed">
              Your {activeSpec?.display_name ?? credential.provider} API key is{' '}
              {credential.age_days} {credential.age_days === 1 ? 'day' : 'days'} old. Consider
              rotating it.
            </p>
          </div>
          {(onMarkRotated || onDismissReminder) && (
            <div className="flex flex-wrap items-center gap-1.5 shrink-0">
              {onMarkRotated && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  loading={isMarkingRotated}
                  onClick={() => onMarkRotated(credential.id)}
                >
                  Mark as rotated
                </Button>
              )}
              {onDismissReminder && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  loading={isDismissingReminder}
                  onClick={() => onDismissReminder(credential.id)}
                >
                  Dismiss
                </Button>
              )}
            </div>
          )}
        </div>
      )}

      <div className="space-y-3">
        <div className="relative">
          <Input
            label={credential ? 'Replace API key' : 'API key'}
            type={showKey ? 'text' : 'password'}
            autoComplete="off"
            spellCheck={false}
            placeholder={activeSpec?.key_placeholder ?? 'Paste your API key'}
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="pr-10 font-mono text-[13px]"
          />
          <button
            type="button"
            onClick={() => setShowKey((prev) => !prev)}
            aria-label={showKey ? 'Hide API key' : 'Show API key'}
            className="absolute right-2.5 top-[31px] inline-flex h-7 w-7 items-center justify-center rounded-sm text-ink-muted hover:text-ink hover:bg-surface-2"
          >
            {showKey ? (
              <EyeOff className="h-4 w-4" strokeWidth={1.5} />
            ) : (
              <Eye className="h-4 w-4" strokeWidth={1.5} />
            )}
          </button>
        </div>

        {showBaseUrl && (
          <Input
            label={needsBaseUrl ? 'Custom base URL (required)' : 'Custom base URL (optional)'}
            placeholder={activeSpec?.default_base_url ?? 'https://api.example.com/v1'}
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            hint="Use HTTPS in production. Private/internal IPs are blocked."
          />
        )}

        {showModelSelector && (
          <div className="space-y-2">
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-0 flex-1">
                <Input
                  label="Model ID"
                  placeholder={activeSpec?.suggested_models[0] ?? 'Enter provider model ID'}
                  value={modelInput}
                  onChange={(e) => {
                    setModelInput(e.target.value);
                    onModelChange?.(e.target.value);
                  }}
                />
              </div>
              {credential && onRefreshModels && activeSpec?.supports_model_discovery && (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  loading={isLoadingModels}
                  leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} />}
                  onClick={onRefreshModels}
                >
                  Load models
                </Button>
              )}
            </div>

            {modelOptions.length > 0 && (
              <Select
                label="Quick pick model"
                value={modelOptions.some((o) => o.value === modelInput) ? modelInput : ''}
                onChange={(e) => {
                  if (e.target.value) {
                    setModelInput(e.target.value);
                    onModelChange?.(e.target.value);
                  }
                }}
                options={[
                  { value: '', label: 'Select a discovered or suggested model...' },
                  ...modelOptions,
                ]}
              />
            )}
          </div>
        )}
      </div>

      {(testFeedback || credential?.last_validation_error) && (
        <div
          role="alert"
          className={cn(
            'flex items-start gap-2 rounded-sm border px-3 py-2 text-[12px] min-w-0',
            testFeedback?.ok
              ? 'border-done/40 bg-[var(--done-wash)] text-done'
              : 'border-danger/40 bg-[var(--danger-wash)] text-danger',
          )}
        >
          {testFeedback?.ok ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" strokeWidth={1.75} />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" strokeWidth={1.75} />
          )}
          <span className="min-w-0 break-words">
            {testFeedback ? testFeedback.message : credential?.last_validation_error}
          </span>
        </div>
      )}

      {footerSlot}

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={isSaving}
            disabled={!canSaveKey && !canSaveModelOnly}
            onClick={handleSave}
          >
            {canSaveKey
              ? credential
                ? 'Replace key'
                : 'Save'
              : canSaveModelOnly
                ? 'Save model'
                : credential
                  ? 'Replace key'
                  : 'Save'}
          </Button>
          {credential && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              loading={isTesting}
              leftIcon={
                isTesting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.75} />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.5} />
                )
              }
              onClick={() => onTest(credential.id)}
            >
              Test connection
            </Button>
          )}
        </div>

        {credential && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            loading={isDeleting}
            leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />}
            onClick={() => onDelete(credential.id)}
            className="text-danger hover:text-danger"
          >
            Disconnect
          </Button>
        )}
      </div>
    </Card>
  );
}
