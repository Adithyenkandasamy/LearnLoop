# BYOK Security, 90-Day Rotation Lifecycle, and Platform-Key Policy

Kramet Learn enforces a strict **Bring Your Own Key (BYOK)** model. Every user supplies, validates, rotates, and disconnects their own YouTube Data API v3, primary AI provider, and backup AI provider credentials.

## 1. Environment Variables & Master Key Rules

| Variable | Default | Purpose |
| --- | --- | --- |
| `BYOK_ENCRYPTION_KEY` | *(required in prod)* | 32-byte base64 (or 64-char hex) AES-256-GCM master key. |
| `BYOK_ENFORCE_SETUP` | `true` | Requires validated YouTube + primary AI + backup AI keys before new course creation. |
| `BYOK_ROTATION_REMINDER_DAYS` | `90` | Days after connection/rotation before surfacing a rotation reminder (`1`–`3650`). |
| `PLATFORM_API_KEYS_ENABLED` | `false` | Feature flag controlling whether platform-managed keys are permitted at all. |

### `BYOK_ENCRYPTION_KEY` Operational Rules
- Must match **identically** across the Azure API server and background worker.
- Production startup runs `validate_master_key_on_startup()` inside `app.main._lifespan` (only when `cfg.is_production` is true) and fails fast with `ServiceDisabledError` if the key is missing or invalid. Non-production logs a warning without printing any secret.
- **NEVER generate a new key for an existing database.** Doing so renders all existing AES-256-GCM ciphertexts unreadable. To rotate the master key safely, run an offline re-encryption script preserving the AAD `kramet:byok:v1:{user_id}:{provider}:{credential_type}`, or have users re-save their keys in **Settings → API Providers**.

## 2. Guarded / Removed Platform Fallbacks

While `PLATFORM_API_KEYS_ENABLED=false`, global environment API keys (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `YOUTUBE_API_KEY`) are **never** used as implicit fallbacks for user processing:

| File | Guard |
| --- | --- |
| `backend/app/workers/video_mode.py` (`resolve_video_llm`) | Raises `LLMError(code="byok_llm_required", http_status=403)` when `llm_factory is None` and `not settings.platform_api_keys_enabled`. |
| `backend/app/services/llm/gemini.py` | Implicit `os.environ.get(...)` fallback is blocked unless `get_settings().platform_api_keys_enabled` is `True`. Explicit `api_key=...` (from decrypted BYOK) continues to work. |
| `backend/app/services/llm/claude.py` | Same guard on implicit env API key fallback. |
| `backend/app/services/youtube/client.py` | Same guard on implicit env API key fallback. |
| `backend/app/api/routers/health.py` | Exposes `platform_api_keys_enabled` and `byok_only: True`; suppresses platform env keys from reported integrations while `PLATFORM_API_KEYS_ENABLED=false`. |

### Future `PLATFORM_API_KEYS_ENABLED=true` Design Contract
If managed platform keys are ever introduced later (e.g. for a paid tier):
1. `PLATFORM_API_KEYS_ENABLED` stays `false` by default and must be explicitly enabled per environment.
2. **Strict precedence:** a user's own BYOK credentials **always** take precedence over platform keys.
3. **Never mix keys:** a single request or job must never silently fall back from a user's BYOK key to a platform key (or combine a user LLM key with a platform YouTube key) without explicit user opt-in and clear billing/quota attribution.
4. No misleading platform-key option is rendered in the UI while `PLATFORM_API_KEYS_ENABLED=false`.

## 3. Storage & Client-Side Security

- **Server at rest:** AES-256-GCM with unique 96-bit random nonces per write; ciphertext bound via AAD to `(user_id, provider, credential_type)` so cross-user ciphertext reuse fails decryption.
- **Database lifecycle columns (`user_provider_credentials`, migration `0003_byok_rotation_lifecycle`):**
  - `last_used_at`: updated on successful provider resolution / `UsageStatus.SUCCESS` log without decrypting anything extra.
  - `last_rotated_at`: set on creation, key replacement, or explicit **Mark as rotated**.
  - `last_rotation_reminder_at`: timestamp when the current cycle's reminder was emitted.
  - `rotation_reminder_dismissed_at`: timestamp when the user dismissed the reminder for the current cycle.
- **Never auto-deleted:** credentials remain `is_active=True` even past 90+ days.
- **Frontend handling:** raw API keys exist strictly in local React `useState` during input, are cleared immediately after saving, and are **never** written to `localStorage`, `sessionStorage`, cookies, or Zustand. Only masked `key_hint` values are returned by the API.
- **Logs & checkpoints:** plaintext keys are never returned in responses or written to logs, `processing_jobs.checkpoint_data`, `error_detail`, or `ai_usage_logs`.

## 4. Idempotent 90-Day Rotation Reminder Engine

- Implemented in `backend/app/services/byok/rotation.py` (`process_due_rotation_reminders`).
- Scheduled directly inside the existing worker loop (`backend/app/workers/job_worker.py`): runs once on startup and every `rotation_check_interval_seconds` (`3600.0`s), wrapped in `try/except Exception` so reminder failures never disrupt job processing. No extra scheduler dependency is introduced.
- **Eligibility:** active credentials where `now - coalesce(last_rotated_at, created_at) >= BYOK_ROTATION_REMINDER_DAYS` and no reminder/dismissal has occurred for the current rotation cycle.
- **Idempotency:** notifications are written to `user_notifications` via `create_idempotent()` (savepoint + unique constraint `uq_user_notifications_dedupe_key`) using:
  ```text
  dedupe_key = rotation:{credential.id}:{cycle_date_iso}:{reminder_days}
  ```
  Repeated runs or concurrent workers cannot create duplicate notifications.
- **Lifecycle actions:**
  - Replacing a key (`upsert_credential` or `update_credential` with `api_key`) overwrites ciphertext with a fresh nonce, resets `last_rotated_at = utcnow()`, clears `last_rotation_reminder_at` and `rotation_reminder_dismissed_at`, and dismisses open rotation notifications for that credential.
  - Disconnecting/deleting a credential clears AI config references and cascades deletion of its notifications.
  - **Mark as rotated** resets `last_rotated_at` and clears/dismisses active reminders without altering the stored ciphertext.
  - **Dismiss** sets `rotation_reminder_dismissed_at` and dismisses the matching notification for the current cycle.
  - Each provider credential tracks an independent rotation cycle.

## 5. Lifecycle & Notification API Endpoints

All endpoints are authenticated and strictly user-scoped under `/api/v1/byok`:

| Method | Path | Response | Purpose |
| --- | --- | --- | --- |
| `POST` | `/credentials/{credential_id}/mark-rotated` | `CredentialRead` | Reset rotation clock and dismiss open reminders for that credential. |
| `POST` | `/credentials/{credential_id}/dismiss-reminder` | `CredentialRead` | Dismiss the current cycle's rotation reminder for that credential. |
| `GET` | `/notifications?limit=50` | `list[UserNotificationRead]` | List active, undismissed notifications (e.g. `api_key_rotation_reminder`). |
| `POST` | `/notifications/{notification_id}/dismiss` | `UserNotificationRead` | Dismiss a specific notification banner item. |

`CredentialRead` includes `last_used_at`, `last_rotated_at`, `last_rotation_reminder_at`, `rotation_reminder_dismissed_at`, `age_days`, `rotation_due`, and `next_rotation_due_at`. `BYOKSetupStatusRead` includes `platform_api_keys_enabled`.
