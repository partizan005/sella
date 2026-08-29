"""Server-only Supabase client construction for the FastAPI runtime."""

from __future__ import annotations

import base64
import json
import os


SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"


def _decode_supabase_jwt_role(value: str) -> str:
    try:
        parts = str(value or "").split(".")
        if len(parts) != 3:
            return ""
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(decoded.decode("utf-8"))
        return str(data.get("role") or "").strip().lower()
    except Exception:
        return ""


def resolve_supabase_server_key() -> tuple[str, str]:
    candidates = (
        ("secret", os.getenv("SUPABASE_SECRET_KEY", "").strip()),
        ("legacy-service-role", os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()),
        ("legacy-supabase-key", os.getenv("SUPABASE_KEY", "").strip()),
    )
    for configured_mode, key in candidates:
        if not key:
            continue
        if key.startswith("sb_secret_"):
            return key, "secret"
        if key.startswith("sb_publishable_"):
            return key, "publishable-invalid"
        jwt_role = _decode_supabase_jwt_role(key)
        if jwt_role == "service_role":
            return key, "legacy-service-role"
        if jwt_role == "anon":
            return key, "anon-invalid"
        return key, f"{configured_mode}-unknown"
    return "", "missing"


def create_server_supabase_client():
    from supabase import create_client

    key, mode = resolve_supabase_server_key()
    if mode not in {"secret", "legacy-service-role"}:
        raise RuntimeError(
            "FastAPI backend requires SUPABASE_SECRET_KEY (sb_secret_...) or "
            "SUPABASE_SERVICE_ROLE_KEY. Publishable/anon keys are forbidden."
        )
    return create_client(SUPABASE_URL, key)
