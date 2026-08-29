#!/usr/bin/env python3
"""One-shot provider-authoritative sync for stale DZ seller tariff payments.

This operational helper never guesses a payment result from age. It asks the
existing Platega reconciliation service, which verifies provider identity,
amount, currency and order payload before the trusted database finalizer can
change any local payment/order state.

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
    summary = await reconcile_pending_platega_transactions(client)
    stale_after = await asyncio.to_thread(_stale_pending_count_sync, client)
    code = exit_code_for_summary(summary)
    payload = {
        "ok": code == 0,
        "stale_before": stale_before,
        "stale_after": stale_after,
        "seen": int(summary.get("seen") or 0),
        "provider_pending": int(summary.get("pending") or 0),
        "finalized": int(summary.get("finalized") or 0),
        "errors": int(summary.get("errors") or 0),
        "provider_check_disabled": summary.get("disabled") is True,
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
