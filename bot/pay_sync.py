#!/usr/bin/env python3
"""One-shot provider-authoritative sync for stale DZ seller tariff payments.

The current reconciliation stays strict for all active payment formats. Before
it runs, a bounded compatibility cleanup may close only retired generic Platega
rows that the authenticated provider reports as CANCELED. The compatibility
path never activates subscription access and never relaxes CONFIRMED payments.

Output is intentionally limited to counts/status flags. Transaction ids and
credentials are never printed.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BOT_DIR = Path(__file__).resolve().parent
ROOT_DIR = BOT_DIR.parent
for candidate in (str(ROOT_DIR), str(BOT_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from bot.fastapi_data import create_server_supabase_client
from bot.platega_legacy_canceled_cleanup import (
    reconcile_legacy_canceled_platega_transactions,
)
from bot.platega_reconciliation import reconcile_pending_platega_transactions


def _stale_pending_count_sync(client: Any) -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    response = (
        client.table("seller_payment_transactions")
        .select("id")
        .eq("provider", "platega")
        .eq("status", "pending")
        .lte("created_at", cutoff)
        .limit(100)
        .execute()
    )
    return len(
        [
            row
            for row in (getattr(response, "data", None) or [])
            if isinstance(row, dict)
        ]
    )


def exit_code_for_summary(summary: dict[str, Any]) -> int:
    if summary.get("disabled") is True:
        return 2
    if int(summary.get("errors") or 0) > 0:
        return 1
    return 0


async def run_once() -> tuple[dict[str, Any], int]:
    client = create_server_supabase_client()
    stale_before = await asyncio.to_thread(_stale_pending_count_sync, client)

    legacy = await reconcile_legacy_canceled_platega_transactions(client)
    strict = await reconcile_pending_platega_transactions(client)

    stale_after = await asyncio.to_thread(_stale_pending_count_sync, client)
    legacy_code = exit_code_for_summary(legacy)
    strict_code = exit_code_for_summary(strict)
    code = max(legacy_code, strict_code)

    payload = {
        "ok": code == 0,
        "stale_before": stale_before,
        "stale_after": stale_after,
        "legacy_seen": int(legacy.get("seen") or 0),
        "legacy_canceled": int(legacy.get("canceled") or 0),
        "legacy_finalized": int(legacy.get("finalized") or 0),
        "legacy_pending": int(legacy.get("pending") or 0),
        "legacy_errors": int(legacy.get("errors") or 0),
        "seen": int(strict.get("seen") or 0),
        "provider_pending": int(strict.get("pending") or 0),
        "finalized": int(strict.get("finalized") or 0),
        "errors": int(strict.get("errors") or 0),
        "provider_check_disabled": (
            legacy.get("disabled") is True or strict.get("disabled") is True
        ),
    }
    return payload, code


def main() -> int:
    try:
        payload, code = asyncio.run(run_once())
    except Exception as error:
        payload = {
            "ok": False,
            "status": "unexpected_error",
            "error_type": type(error).__name__,
        }
        code = 3
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
