"""Shared HMAC subject hashing for rate limits and privacy-preserving audit logs."""

from __future__ import annotations

import hashlib
import hmac
import os

from bot.fastapi_data import resolve_supabase_server_key


def rate_limit_hash_secret() -> str:
    server_key, _ = resolve_supabase_server_key()
    return (
        os.getenv("RATE_LIMIT_HASH_SECRET", "").strip()
        or os.getenv("BOT_TOKEN", "").strip()
        or server_key
        or os.getenv("ADMIN_SECRET", "").strip()
        or "nevo-development-rate-limit-secret"
    )


def subject_hash(scope: str, subject: str) -> str:
    payload = f"{scope}:{subject}".encode("utf-8", errors="ignore")
    return hmac.new(
        rate_limit_hash_secret().encode("utf-8", errors="ignore"),
        payload,
        hashlib.sha256,
    ).hexdigest()
