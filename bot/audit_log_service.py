"""Framework-neutral immutable audit writer used by FastAPI mutations.

The PostgreSQL RPC remains authoritative. Metadata is sanitized before the RPC,
and client addresses are converted to the same HMAC hash used by the legacy API.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from bot.dz_db_contract import AUDIT_LOG_RPC
from bot.security_subject_hash import subject_hash


_AUDIT_SENSITIVE_KEY_RE = re.compile(
    r"(?:phone|address|token|secret|password|init[_-]?data|email|charge[_-]?id|"
    r"payment[_-]?id|provider[_-]?id|object[_-]?path|raw|authorization|cookie)",
    re.IGNORECASE,
)


def sanitize_audit_metadata(value: Any, *, depth: int = 0):
    if depth > 3:
        return None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, str):
        return re.sub(r"[\x00-\x1f\x7f]+", " ", value).strip()[:240]
    if isinstance(value, (list, tuple)):
        return [
            sanitize_audit_metadata(item, depth=depth + 1)
            for item in list(value)[:20]
        ]
    if isinstance(value, dict):
        result = {}
        for raw_key, raw_value in list(value.items())[:30]:
            key = re.sub(r"[^a-zA-Z0-9._-]+", "_", str(raw_key or ""))[:80]
            if not key or _AUDIT_SENSITIVE_KEY_RE.search(key):
                continue
            result[key] = sanitize_audit_metadata(raw_value, depth=depth + 1)
        return result
    return str(value)[:240]


def audit_ip_hash(address: str | None) -> str | None:
    normalized = str(address or "").strip()
    if not normalized or normalized == "unknown":
        return None
    return subject_hash("audit-ip", normalized)


def append_audit_event_sync(
    client,
    *,
    actor_telegram_id,
    actor_role,
    action,
    entity_type,
    entity_id=None,
    seller_id=None,
    outcome="success",
    request_id=None,
    client_address=None,
    metadata=None,
    required: bool = False,
):
    correlation_id = str(request_id or uuid.uuid4().hex)
    try:
        response = client.rpc(
            AUDIT_LOG_RPC,
            {
                "p_actor_telegram_id": str(actor_telegram_id or "system"),
                "p_actor_role": str(actor_role or "system"),
                "p_seller_id": str(seller_id) if seller_id is not None else None,
                "p_action": str(action or "unknown.action"),
                "p_entity_type": str(entity_type or "unknown"),
                "p_entity_id": str(entity_id) if entity_id is not None else None,
                "p_outcome": str(outcome or "success"),
                "p_request_id": correlation_id,
                "p_ip_hash": audit_ip_hash(client_address),
                "p_metadata": sanitize_audit_metadata(metadata or {}),
            },
        ).execute()
        data = getattr(response, "data", response)
        if isinstance(data, list) and len(data) == 1:
            data = data[0]
        if not data:
            raise RuntimeError("Audit RPC returned no id")
        return correlation_id
    except Exception as error:
        print(
            "[fastapi_audit] write failed "
            f"action={str(action or 'unknown.action')[:80]} "
            f"actor={str(actor_telegram_id or 'system')[:40]} "
            f"error_type={type(error).__name__}",
            flush=True,
        )
        if required:
            return None
        return correlation_id
