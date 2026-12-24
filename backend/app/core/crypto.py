"""AES-256-GCM application-level encryption and secret masking for BYOK credentials."""

from __future__ import annotations

import base64
import binascii
import logging
import os
import re
from collections.abc import Sequence

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings, get_settings
from app.core.errors import ServiceDisabledError, ValidationError

_ENVELOPE_PREFIX = "v1"
_NONCE_BYTES = 12
_KEY_BYTES = 32
logger = logging.getLogger(__name__)

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z_\-]{10,}"),
    re.compile(r"gsk_[0-9A-Za-z_\-]{10,}"),
    re.compile(r"sk-[0-9A-Za-z_\-]{10,}"),
    re.compile(r"xai-[0-9A-Za-z_\-]{10,}"),
    re.compile(r"Bearer\s+[0-9A-Za-z_\-\.=]{8,}", re.IGNORECASE),
    re.compile(
        r"((?:api[_-]?key|x-goog-api-key|key|token|secret|password)\s*[=:]\s*)([^\s&\"',;]+)",
        re.IGNORECASE,
    ),
)


class EncryptionError(Exception):
    """Raised when encrypting or decrypting a BYOK credential fails."""


def generate_encryption_key() -> str:
    """Generate a URL-safe base64-encoded 32-byte AES-256 master key."""
    return base64.urlsafe_b64encode(os.urandom(_KEY_BYTES)).decode("ascii")


def _decode_master_key(raw_key: str | None) -> bytes:
    cleaned = (raw_key or "").strip()
    if not cleaned:
        raise ServiceDisabledError(
            "BYOK encryption is not configured on the server. "
            "Set BYOK_ENCRYPTION_KEY (32-byte base64 or 64-char hex) in environment variables.",
            code="byok_encryption_key_missing",
        )

    # Support 64-char hex keys.
    if len(cleaned) == _KEY_BYTES * 2:
        try:
            decoded_hex = bytes.fromhex(cleaned)
            if len(decoded_hex) == _KEY_BYTES:
                return decoded_hex
        except ValueError:
            pass

    # Support standard or URL-safe base64 (with or without padding).
    padded = cleaned + "=" * (-len(cleaned) % 4)
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            decoded = decoder(padded.encode("ascii"))
            if len(decoded) == _KEY_BYTES:
                return decoded
        except (binascii.Error, ValueError, UnicodeEncodeError):
            continue

    raise ServiceDisabledError(
        "BYOK_ENCRYPTION_KEY is invalid. Provide a 32-byte base64 or 64-character hex key.",
        code="byok_encryption_key_invalid",
    )


def _resolve_key_bytes(
    *,
    master_key: str | None = None,
    settings: Settings | None = None,
) -> bytes:
    if master_key is not None:
        return _decode_master_key(master_key)
    cfg = settings or get_settings()
    return _decode_master_key(cfg.byok_encryption_key)


def validate_master_key_on_startup(settings: Settings | None = None) -> bool:
    """Validate BYOK_ENCRYPTION_KEY on startup.

    In production, raises ServiceDisabledError (fail fast) if missing or invalid.
    In non-production environments, logs a warning without exposing any secret and returns False.
    """
    cfg = settings or get_settings()
    try:
        _decode_master_key(cfg.byok_encryption_key)
        return True
    except ServiceDisabledError as exc:
        if cfg.is_restricted_env:
            raise
        logger.warning("BYOK master key check (%s): %s", exc.code, exc.message)
        return False


def build_aad(user_id: str, provider: str, credential_type: str) -> bytes:
    """Bind ciphertext to its owning user, provider, and credential type."""
    return f"kramet:byok:v1:{user_id}:{provider}:{credential_type}".encode()


def encrypt_secret(
    plaintext: str,
    *,
    aad: bytes | None = None,
    master_key: str | None = None,
    settings: Settings | None = None,
) -> str:
    """Encrypt a secret string with AES-256-GCM and a fresh random 96-bit nonce."""
    if not isinstance(plaintext, str) or not plaintext.strip():
        raise ValidationError("Credential value must not be empty.", code="empty_credential")
    key = _resolve_key_bytes(master_key=master_key, settings=settings)
    nonce = os.urandom(_NONCE_BYTES)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.strip().encode("utf-8"), aad)
    nonce_b64 = base64.urlsafe_b64encode(nonce).decode("ascii")
    ct_b64 = base64.urlsafe_b64encode(ciphertext).decode("ascii")
    return f"{_ENVELOPE_PREFIX}:{nonce_b64}:{ct_b64}"


def decrypt_secret(
    envelope: str,
    *,
    aad: bytes | None = None,
    master_key: str | None = None,
    settings: Settings | None = None,
) -> str:
    """Decrypt an AES-256-GCM envelope produced by `encrypt_secret`."""
    parts = envelope.split(":")
    if len(parts) != 3 or parts[0] != _ENVELOPE_PREFIX:
        raise EncryptionError("Encrypted credential envelope has an unsupported format.")
    key = _resolve_key_bytes(master_key=master_key, settings=settings)
    try:
        nonce = base64.urlsafe_b64decode(parts[1].encode("ascii"))
        ciphertext = base64.urlsafe_b64decode(parts[2].encode("ascii"))
        if len(nonce) != _NONCE_BYTES:
            raise EncryptionError("Encrypted credential nonce length is invalid.")
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        return plaintext.decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError, InvalidTag) as exc:
        raise EncryptionError("Failed to decrypt stored credential.") from exc


def mask_api_key(raw_key: str) -> str:
    """Return a non-reversible masked hint for safe display in the UI."""
    cleaned = raw_key.strip()
    if len(cleaned) <= 6:
        return "••••"
    if len(cleaned) <= 10:
        return f"••••{cleaned[-2:]}"
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


def sanitize_secret_text(text: str, secrets: Sequence[str] = ()) -> str:
    """Scrub exact secret values and common API key patterns from error/log text."""
    sanitized = text
    for secret in secrets:
        if secret and len(secret) >= 4 and secret in sanitized:
            sanitized = sanitized.replace(secret, "[REDACTED]")
    for idx, pattern in enumerate(_SECRET_PATTERNS):
        if idx == 5:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        elif idx == 4:
            sanitized = pattern.sub("Bearer [REDACTED]", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED_KEY]", sanitized)
    return sanitized[:500]
