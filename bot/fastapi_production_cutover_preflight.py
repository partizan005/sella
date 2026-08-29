"""Fail-closed production cutover preflight for DZ FastAPI."""
from __future__ import annotations

import base64
import json
import os
import re
from urllib.parse import urlsplit
from uuid import UUID

_TRUE = frozenset({"1", "true", "yes", "on"})
_WEBHOOK_SECRET = re.compile(r"^[A-Za-z0-9_-]{16,256}$")


def _check(ok: bool, ready_status: str = "ready", fail_status: str = "invalid") -> dict[str, object]:
    return {"ok": bool(ok), "status": ready_status if ok else fail_status, "required": True}


def _jwt_role(value: str) -> str:
    try:
        parts = value.split(".")
        if len(parts) != 3:
            return ""
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")).decode("utf-8"))
        return str(data.get("role") or "").strip().lower()
    except Exception:
        return ""


def _supabase_server_key_ok() -> bool:
    secret = os.getenv("SUPABASE_SECRET_KEY", "").strip()
    if secret:
        return secret.startswith("sb_secret_")
    service = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if service:
        return _jwt_role(service) == "service_role"
    legacy = os.getenv("SUPABASE_KEY", "").strip()
    return bool(legacy and _jwt_role(legacy) == "service_role")


def _clean_https(value: str, *, origin_only: bool = False) -> bool:
    parsed = urlsplit(str(value or "").strip())
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return False
    if parsed.username or parsed.password or parsed.fragment:
        return False
    if origin_only and (parsed.query or parsed.path.rstrip("/")):
        return False
    return True


def _webhook_ok() -> bool:
    if os.getenv("DZ_SELLER_WEBHOOK_ENABLED", "").strip().lower() not in _TRUE:
        return False
    if not os.getenv("DZ_SELLER_BOT_TOKEN", "").strip():
        return False
    secret = os.getenv("DZ_SELLER_WEBHOOK_SECRET", "").strip()
    if not _WEBHOOK_SECRET.fullmatch(secret):
        return False
    return _clean_https(os.getenv("DZ_SELLER_WEBHOOK_BASE_URL", ""), origin_only=True)


def _platega_ok() -> bool:
    if os.getenv("DZ_PLATEGA_PAYMENTS_ENABLED", "").strip().lower() not in _TRUE:
        return False
    try:
        UUID(os.getenv("PLATEGA_MERCHANT_ID", "").strip())
    except (ValueError, AttributeError):
        return False
    if not os.getenv("PLATEGA_SECRET", "").strip():
        return False
    return (
        _clean_https(os.getenv("DZ_PLATEGA_RETURN_URL", ""))
        and _clean_https(os.getenv("DZ_PLATEGA_FAILED_URL", ""))
    )


def evaluate_production_cutover_preflight(*, production_authority: bool) -> dict[str, object]:
    checks = {
        "runtime_target": _check(os.getenv("DZ_RUNTIME_TARGET", "").strip().lower() == "fastapi"),
        "runtime_profile": _check(os.getenv("DZ_FASTAPI_RUNTIME_PROFILE", "").strip().lower() == "production"),
        "production_authority": _check(bool(production_authority), fail_status="disabled"),
        "supabase_server_key": _check(_supabase_server_key_ok(), fail_status="config_invalid"),
        "buyer_bot_token": _check(bool(os.getenv("BOT_TOKEN", "").strip()), fail_status="missing"),
        "seller_webhook": _check(_webhook_ok(), fail_status="config_invalid"),
        "platega": _check(_platega_ok(), fail_status="config_invalid"),
    }
    return {
        "ready": all(bool(item["ok"]) for item in checks.values()),
        "checks": checks,
    }


def apply_platega_backlog_check(report: dict[str, object], *, stale_pending_count: int) -> dict[str, object]:
    checks = dict(report.get("checks") or {})
    count = max(0, int(stale_pending_count))
    checks["platega_backlog"] = {
        "ok": count == 0,
        "status": "ready" if count == 0 else "stale_pending",
        "required": True,
        "count": count,
    }
    return {
        **report,
        "ready": all(bool(item.get("ok")) for item in checks.values()),
        "checks": checks,
    }


def stale_platega_pending_count_sync(client, *, cutoff: str) -> int:
    response = (
        client.table("seller_payment_transactions")
        .select("id")
        .eq("provider", "platega")
        .eq("status", "pending")
        .lte("created_at", str(cutoff))
        .limit(100)
        .execute()
    )
    return len([row for row in (getattr(response, "data", None) or []) if isinstance(row, dict)])


def main() -> int:
    import sys
    from datetime import datetime, timedelta, timezone
    from pathlib import Path

    bot_dir = Path(__file__).resolve().parent
    root_dir = bot_dir.parent
    for candidate in (str(root_dir), str(bot_dir)):
        if candidate not in sys.path:
            sys.path.insert(0, candidate)

    from bot.fastapi_data import create_server_supabase_client
    from bot.fastapi_server import PRODUCTION_AUTHORITY

    report = evaluate_production_cutover_preflight(
        production_authority=PRODUCTION_AUTHORITY,
    )
    try:
        client = create_server_supabase_client()
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
        stale_count = stale_platega_pending_count_sync(client, cutoff=cutoff)
        report = apply_platega_backlog_check(
            report,
            stale_pending_count=stale_count,
        )
    except Exception:
        checks = dict(report.get("checks") or {})
        checks["platega_backlog"] = {
            "ok": False,
            "status": "unavailable",
            "required": True,
        }
        report = {
            **report,
            "ready": False,
            "checks": checks,
        }

    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report.get("ready") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
