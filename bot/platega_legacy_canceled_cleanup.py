"""One-shot compatibility cleanup for retired DZ Platega checkout rows.

The generic pre-P3.5D checkout stored the public tariff amount while Platega may
report a different provider amount. Those rows can no longer be created by the
current fixed-method checkout.

This helper deliberately handles only legacy local rows whose provider status is
CANCELED. It still requires the authenticated Platega transaction, exact local
order payload and matching currency. It passes the already-stored local amount
to the trusted database finalizer, which for CANCELED only closes the order and
never grants subscription access.

CONFIRMED, CHARGEBACKED and unknown statuses fail closed here and remain subject
to the normal strict reconciliation path.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from bot.platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)
from bot.platega_reconciliation import _finalize_sync

_DEFAULT_MIN_AGE_SECONDS = 1800
_DEFAULT_LIMIT = 25


def _normalize_uuid(value: Any) -> str:
    try:
        return str(UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise ValueError("invalid UUID") from error


def _normalize_amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError("invalid amount") from error
    if not amount.is_finite() or amount <= 0 or -amount.as_tuple().exponent > 2:
        raise ValueError("invalid amount")
    return amount.quantize(Decimal("0.01"))


def _normalize_currency(value: Any) -> str:
    currency = str(value or "").strip().upper()
    if not currency.isascii() or not currency.isalpha() or not 3 <= len(currency) <= 8:
        raise ValueError("invalid currency")
    return currency


def _is_legacy_row(row: dict[str, Any]) -> bool:
    return all(
        row.get(field) in (None, "")
        for field in (
            "payment_method",
            "provider_method_code",
            "customer_charge_amount",
            "provider_fee_percent",
        )
    )


def _load_legacy_pending_sync(
    supabase: Any,
    *,
    cutoff: str,
    limit: int = _DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    response = (
        supabase.table("seller_payment_transactions")
        .select(
            "order_id,external_transaction_id,amount,currency,status,created_at,"
            "payment_method,provider_method_code,customer_charge_amount,"
            "provider_fee_percent"
        )
        .eq("provider", "platega")
        .eq("status", "pending")
        .lte("created_at", cutoff)
        .order("created_at", desc=False)
        .limit(limit)
        .execute()
    )
    rows = [
        row
        for row in (getattr(response, "data", None) or [])
        if isinstance(row, dict)
    ]
    return [row for row in rows if _is_legacy_row(row)]


async def reconcile_legacy_canceled_platega_transactions(
    supabase: Any,
) -> dict[str, int | bool]:
    """Close only provider-confirmed CANCELED rows from the retired checkout."""
    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=_DEFAULT_MIN_AGE_SECONDS)
    ).isoformat()

    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError:
        return {
            "seen": 0,
            "canceled": 0,
            "finalized": 0,
            "pending": 0,
            "errors": 0,
            "disabled": True,
        }

    try:
        rows = await asyncio.to_thread(
            _load_legacy_pending_sync,
            supabase,
            cutoff=cutoff,
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        return {
            "seen": 0,
            "canceled": 0,
            "finalized": 0,
            "pending": 0,
            "errors": 1,
            "disabled": False,
        }

    summary: dict[str, int | bool] = {
        "seen": len(rows),
        "canceled": 0,
        "finalized": 0,
        "pending": 0,
        "errors": 0,
        "disabled": False,
    }
    if not rows:
        return summary

    async with PlategaClient(config) as provider:
        for row in rows:
            try:
                order_id = _normalize_uuid(row.get("order_id"))
                transaction_id = _normalize_uuid(row.get("external_transaction_id"))
                local_amount = _normalize_amount(row.get("amount"))
                local_currency = _normalize_currency(row.get("currency"))

                authoritative = await provider.get_transaction(transaction_id)
                provider_status = str(authoritative.status or "").strip().upper()

                provider_order_id = _normalize_uuid(authoritative.payload)
                if provider_order_id != order_id:
                    raise RuntimeError("provider payload mismatch")
                if _normalize_currency(authoritative.currency) != local_currency:
                    raise RuntimeError("provider currency mismatch")

                if provider_status == "PENDING":
                    summary["pending"] = int(summary["pending"]) + 1
                    continue
                if provider_status != "CANCELED":
                    # Never relax monetary validation for paid/charged-back states.
                    raise RuntimeError("legacy compatibility is canceled-only")

                summary["canceled"] = int(summary["canceled"]) + 1
                result = await asyncio.to_thread(
                    _finalize_sync,
                    supabase,
                    order_id=order_id,
                    external_transaction_id=transaction_id,
                    status="CANCELED",
                    amount=local_amount,
                    currency=local_currency,
                )
                if result.get("applied") is True:
                    raise RuntimeError("canceled payment unexpectedly applied access")
                summary["finalized"] = int(summary["finalized"]) + 1
            except asyncio.CancelledError:
                raise
            except PlategaError:
                summary["errors"] = int(summary["errors"]) + 1
            except Exception:
                summary["errors"] = int(summary["errors"]) + 1

    return summary
