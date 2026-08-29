#!/usr/bin/env python3
"""Read-only diagnosis for stale DZ seller Platega payments.

The helper never calls the database finalizer and never prints transaction ids,
credentials, amounts or payload values. It only reports bounded reason/fact
counts so an operator can locate the stale-payment boundary safely.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import UUID

BOT_DIR = Path(__file__).resolve().parent
ROOT_DIR = BOT_DIR.parent
for candidate in (str(ROOT_DIR), str(BOT_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from bot.fastapi_data import create_server_supabase_client
from bot.platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaProtocolError,
    PlategaRequestError,
)


def _load_rows_sync(client: Any) -> list[dict[str, Any]]:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    response = (
        client.table("seller_payment_transactions")
        .select("order_id,external_transaction_id,amount,currency")
        .eq("provider", "platega")
        .eq("status", "pending")
        .lte("created_at", cutoff)
        .order("created_at", desc=False)
        .limit(25)
        .execute()
    )
    return [row for row in (getattr(response, "data", None) or []) if isinstance(row, dict)]


def _uuid(value: Any) -> str | None:
    try:
        return str(UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError):
        return None


def _amount(value: Any) -> Decimal | None:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not amount.is_finite() or amount <= 0:
        return None
    return amount.quantize(Decimal("0.01"))


def _currency(value: Any) -> str:
    return str(value or "").strip().upper()


def classify_provider_record(
    *,
    order_id: str,
    local_amount: Decimal,
    local_currency: str,
    transaction: Any,
) -> dict[str, Any]:
    """Return only non-sensitive comparison facts for one provider response."""
    status = str(getattr(transaction, "status", "") or "").strip().lower()
    provider_order_id = _uuid(getattr(transaction, "payload", None))
    return {
        "status": status or "unsupported",
        "amount_mismatch": getattr(transaction, "amount", None) != local_amount,
        "currency_mismatch": _currency(getattr(transaction, "currency", "")) != local_currency,
        "payload_mismatch": provider_order_id != order_id,
    }


async def diagnose() -> dict[str, Any]:
    db = create_server_supabase_client()
    rows = await asyncio.to_thread(_load_rows_sync, db)
    reasons: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    mismatches: Counter[str] = Counter()

    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError:
        return {
            "ok": False,
            "seen": len(rows),
            "reasons": {"provider_config_invalid": len(rows)},
            "read_only": True,
        }

    async with PlategaClient(config) as provider:
        for row in rows:
            order_id = _uuid(row.get("order_id"))
            transaction_id = _uuid(row.get("external_transaction_id"))
            local_amount = _amount(row.get("amount"))
            local_currency = _currency(row.get("currency"))
            if not order_id or not transaction_id or local_amount is None or not local_currency:
                reasons["local_ledger_invalid"] += 1
                continue

            try:
                transaction = await provider.get_transaction(transaction_id)
            except PlategaRequestError as error:
                if error.http_status is not None:
                    reasons[f"provider_http_{error.http_status}"] += 1
                else:
                    reasons["provider_network_or_timeout"] += 1
                continue
            except PlategaProtocolError:
                reasons["provider_protocol_invalid"] += 1
                continue
            except Exception:
                reasons["unexpected_provider_error"] += 1
                continue

            facts = classify_provider_record(
                order_id=order_id,
                local_amount=local_amount,
                local_currency=local_currency,
                transaction=transaction,
            )
            statuses[facts["status"]] += 1
            if facts["amount_mismatch"]:
                mismatches["amount"] += 1
            if facts["currency_mismatch"]:
                mismatches["currency"] += 1
            if facts["payload_mismatch"]:
                mismatches["payload"] += 1

            if facts["status"] not in {"pending", "confirmed", "canceled", "chargebacked"}:
                reasons["provider_status_unsupported"] += 1

    return {
        "ok": True,
        "seen": len(rows),
        "statuses": dict(sorted(statuses.items())),
        "mismatches": {
            "amount": int(mismatches.get("amount", 0)),
            "currency": int(mismatches.get("currency", 0)),
            "payload": int(mismatches.get("payload", 0)),
        },
        "reasons": dict(sorted(reasons.items())),
        "read_only": True,
    }


def main() -> int:
    try:
        payload = asyncio.run(diagnose())
    except Exception as error:
        payload = {
            "ok": False,
            "read_only": True,
            "reasons": {f"diagnostic_{type(error).__name__}": 1},
        }
        code = 2
    else:
        code = 0 if payload.get("ok") is True else 1
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
