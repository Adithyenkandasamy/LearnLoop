export type CredentialType = 'llm' | 'youtube';

export type ValidationStatus =
  | 'pending'
  | 'valid'
  | 'invalid'
  | 'quota_exceeded'
  | 'api_not_enabled'
  | 'error';

export type UsageStatus = 'success' | 'error' | 'rate_limited' | 'auth_failed';

export interface ProviderCatalogItemDTO {
  slug: string;
  display_name: string;
  credential_type: CredentialType;
  description: string;
  default_base_url: string | null;
  requires_base_url: boolean;
  supports_base_url_override: boolean;
  supports_model_discovery: boolean;
  supports_video_analysis: boolean;
  supports_structured_output: boolean;
  recommended_role: string | null;
  suggested_models: string[];
  docs_url: string | null;
  key_placeholder: string;
}

export interface ModelInfoDTO {
  id: string;
  display_name: string;
  context_window: number | null;
  supports_structured_output: boolean;
  supports_video_url: boolean;
}

export interface CredentialDTO {
  id: string;
  provider: string;
  credential_type: CredentialType;
  display_label: string | null;
  key_hint: string;
  base_url_host: string | null;
  is_active: boolean;
  validation_status: ValidationStatus;
  last_validated_at: string | null;
  last_validation_error: string | null;
  last_used_at: string | null;
  last_rotated_at: string | null;
  last_rotation_reminder_at: string | null;
  rotation_reminder_dismissed_at: string | null;
  age_days: number;
  rotation_due: boolean;
  next_rotation_due_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserNotificationDTO {
  id: string;
  credential_id: string | null;
  kind: string;
  provider: string | null;
  title: string;
  message: string;
  action_url: string;
  is_read: boolean;
  dismissed_at: string | null;
  created_at: string;
}

export interface CredentialTestResponseDTO {
  credential: CredentialDTO;
  ok: boolean;
  status: ValidationStatus;
  message: string;
  error_code: string | null;
  available_models: ModelInfoDTO[];
}

export interface UserAIConfigDTO {
  primary_provider_id: string | null;
  backup_provider_id: string | null;
  primary_provider: string | null;
  backup_provider: string | null;
  primary_model: string | null;
  backup_model: string | null;
  fallback_enabled: boolean;
}

export interface BYOKSetupStatusDTO {
  setup_complete: boolean;
  encryption_configured: boolean;
  platform_api_keys_enabled: boolean;
  youtube_configured: boolean;
  youtube_validated: boolean;
  youtube_status: ValidationStatus | null;
  primary_configured: boolean;
  primary_validated: boolean;
  primary_provider: string | null;
  primary_model: string | null;
  backup_configured: boolean;
  backup_validated: boolean;
  backup_provider: string | null;
  backup_model: string | null;
  fallback_enabled: boolean;
  missing_steps: string[];
}

export interface UsageSummaryItemDTO {
  provider: string;
  model: string;
  request_count: number;
  input_tokens: number;
  output_tokens: number;
  fallback_count: number;
}

export interface UsageLogDTO {
  id: string;
  job_id: string | null;
  provider: string;
  model: string;
  operation: string;
  input_tokens: number | null;
  output_tokens: number | null;
  status: UsageStatus;
  used_fallback: boolean;
  error_code: string | null;
  created_at: string;
}

export interface UsageResponseDTO {
  summary: UsageSummaryItemDTO[];
  recent: UsageLogDTO[];
}
