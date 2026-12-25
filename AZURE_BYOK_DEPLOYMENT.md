# Kramet AI — BYOK Deployment Guide (Azure + Aiven PostgreSQL + Aiven Valkey)

Kramet AI operates on a strict **Bring Your Own Key (BYOK)** architecture. No developer-owned or Kramet-owned LLM/YouTube API keys are used for user course generation, metadata fetching, or study assistant requests while `PLATFORM_API_KEYS_ENABLED=false` (the default).

See [BYOK_SECURITY_AND_ROTATION.md](docs/BYOK_SECURITY_AND_ROTATION.md) for the full security design, 90-day rotation lifecycle, guarded platform fallbacks, and future `PLATFORM_API_KEYS_ENABLED` contract.

## 1. Required Secrets

Generate a strong 32-byte AES-256-GCM master encryption key **once per environment**:

```bash
python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Store this in **Azure Container Apps Secrets** or **Azure App Service / Key Vault**:

> **CRITICAL:** `BYOK_ENCRYPTION_KEY` must match **identically** across both the Azure API server and the background worker. **NEVER generate a new key for an existing database** — all stored user API key ciphertexts would immediately become unreadable.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `BYOK_ENCRYPTION_KEY` | **Yes** | *(none)* | 32-byte base64 (or 64-char hex) AES-256-GCM master key for encrypting user API keys at rest. Production startup fails fast if missing or invalid. |
| `BYOK_ENFORCE_SETUP` | Yes | `true` | Blocks new YouTube course creation until user validates YouTube + primary LLM + backup LLM keys. |
| `BYOK_ROTATION_REMINDER_DAYS` | No | `90` | Days after connection/rotation before surfacing an in-app key rotation reminder (`1`–`3650`). |
| `PLATFORM_API_KEYS_ENABLED` | No | `false` | Keeps platform-managed API keys disabled. When `false`, global env keys are never used or reported as active user integrations. |
| `DATABASE_URL` | Yes | — | Aiven PostgreSQL connection string (`postgresql+psycopg://...sslmode=require`). |
| `REDIS_URL` | Optional | — | Aiven Valkey (`rediss://...`) connection string for distributed rate limiting. |
| `JWT_SECRET` | Yes | — | Random 32+ char secret for signing JWT access tokens. |
| `ENVIRONMENT` | Yes | — | `production` |
| `DEBUG` | Yes | — | `false` |
| `COOKIE_SECURE` | Yes | — | `true` |
| `COOKIE_SAMESITE` | Yes | — | `lax` (when frontend proxies `/api/*` same-origin) |
| `FRONTEND_ORIGIN` | Yes | — | Public frontend origin (e.g., `https://learn-loop-mu.vercel.app`) |
| `CORS_ORIGINS` | Yes | — | Comma-separated allowed origins |

> Do **not** configure global `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, or `YOUTUBE_API_KEY` for user processing.

## 2. Database Migrations

Run Alembic migrations against Aiven PostgreSQL before starting the new backend revision:

```bash
cd backend
.venv/bin/alembic upgrade head
```

Relevant BYOK migrations:
- `0002_byok_credentials`: creates `user_provider_credentials`, `user_ai_configs`, `ai_usage_logs`.
- `0003_byok_rotation_lifecycle`: adds nullable UTC lifecycle columns (`last_used_at`, `last_rotated_at`, `last_rotation_reminder_at`, `rotation_reminder_dismissed_at`) to `user_provider_credentials` and creates `user_notifications` with a unique `dedupe_key` constraint.

## 3. Running Backend + Background Worker on Azure

Deploy two processes sharing the same Aiven PostgreSQL, Aiven Valkey, and `BYOK_ENCRYPTION_KEY` secret:

1. **API Server:** `uvicorn app.main:app --host 0.0.0.0 --port 8000`
2. **Background Worker:** `python -m app.workers.job_worker`

- On API startup in `production`, `validate_master_key_on_startup()` fails fast if `BYOK_ENCRYPTION_KEY` is missing or malformed.
- Credentials are decrypted dynamically inside the worker at job execution time using the owning user's `user_id` as AES-256-GCM Associated Authenticated Data (AAD).
- Updating or deleting a credential immediately takes effect on future jobs, and worker restarts preserve all configuration.
- The existing worker loop (`run_worker_loop`) also executes idempotent 90-day rotation reminder checks on startup and every `3600` seconds without adding a separate scheduler service.

## 4. Rotating `BYOK_ENCRYPTION_KEY`

If you need to rotate the master key, perform an offline re-encryption script inside a trusted environment (reading with old key, re-encrypting with new key and same AAD `kramet:byok:v1:{user_id}:{provider}:{credential_type}`), or instruct users to re-save their keys in **Settings → API Providers**. Never replace `BYOK_ENCRYPTION_KEY` blindly on a live database.

## 5. Key Security Guarantees

- AES-256-GCM authenticated encryption with unique 96-bit random nonces per write.
- AAD binds every ciphertext to `(user_id, provider, credential_type)` — cross-user copy attacks fail decryption.
- Plaintext API keys are never returned by API endpoints, never stored in DB, never stored in browser storage (`localStorage`/`sessionStorage`/cookies/Zustand), and never logged.
- Custom OpenAI-compatible base URLs enforce HTTPS and block private/loopback/metadata IPs in production.
- Bounded retries + backup fallback only trigger on transient availability errors (`llm_high_demand`, `llm_timeout`, `llm_connection_error`) — never silently on invalid credentials or billing/quota exhaustion.
- Keys are never auto-deleted after 90 days; users receive dismissible in-app rotation reminders only.
