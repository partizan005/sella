"""Provider-authoritative reconciliation for stale DZ Platega payments.

Callbacks remain the primary completion path. This worker is defense in depth for
local `pending` rows whose provider callback was delayed or missed. It never
infers a terminal payment state from local time alone: every state transition is
based on an authenticated Platega `GET /transaction/{id}` response and is
applied through the existing atomic `dz_finalize_platega_transaction(...)` RPC.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from observability import capture_exception, log_event
from platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)


_TERMINAL_STATUSES = frozenset({"CONFIRMED", "CANCELED", "CHARGEBACKED"})
_DEFAULT_INTERVAL_SECONDS = 3600
_DEFAULT_MIN_AGE_SECONDS = 1800
_DEFAULT_BATCH_LIMIT = 25
_MAX_BATCH_LIMIT = 100
_LAST_RECONCILIATION_SUMMARY: dict[str, int | bool] | None = None


def reset_reconciliation_status() -> None:
    global _LAST_RECONCILIATION_SUMMARY
    _LAST_RECONCILIATION_SUMMARY = None


def record_reconciliation_summary(summary: dict[str, Any]) -> None:
    """Remember only non-sensitive counters needed by readiness checks."""
    global _LAST_RECONCILIATION_SUMMARY
    _LAST_RECONCILIATION_SUMMARY = {
        "seen": max(0, int(summary.get("seen") or 0)),
        "pending": max(0, int(summary.get("pending") or 0)),
        "finalized": max(0, int(summary.get("finalized") or 0)),
        "errors": max(0, int(summary.get("errors") or 0)),
        "disabled": summary.get("disabled") is True,
    }


def platega_reconciliation_readiness(*, required: bool) -> dict[str, Any]:
    """Fail closed when the payment-status synchronizer is required but unhealthy."""
    if not required:
        return {"ok": True, "status": "disabled", "required": False}

    summary = _LAST_RECONCILIATION_SUMMARY
    if summary is None:
        return {"ok": False, "status": "starting", "required": True}
    if summary.get("disabled") is True:
        return {"ok": False, "status": "config_invalid", "required": True}
    if int(summary.get("errors") or 0) > 0:
        return {"ok": False, "status": "error", "required": True}
    return {"ok": True, "status": "ready", "required": True}


def _bounded_env_int(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        log_event(
            "payments.platega.reconciliation.invalid_config",
            level="warning",
            setting=name,
        )
        return default
    return min(max(value, minimum), maximum)


def _rpc_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        data = data[0] if data else None
    return data if isinstance(data, dict) else {}


def _normalize_uuid(value: Any, *, field_name: str) -> str:
    try:
        return str(UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise ValueError(f"invalid {field_name}") from error


def _normalize_amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValueError("invalid amount") from error
    if not amount.is_finite() or amount <= 0 or -amount.as_tuple().exponent > 2:
        raise ValueError("invalid amount")
    return amount.quantize(Decimal("0.01"))


def _normalize_currency(value: Any) -> str:
    currency = str(value or "").strip().upper()
    if not currency.isascii() or not currency.isalpha() or not 3 <= len(currency) <= 8:
        raise ValueError("invalid currency")
    return currency


def _load_pending_sync(supabase, *, cutoff: str, limit: int) -> list[dict[str, Any]]:
    response = (
        supabase.table("seller_payment_transactions")
        .select(
            "id,order_id,provider,external_transaction_id,amount,currency,"
            "status,created_at,updated_at"
        )
        .eq("provider", "platega")
        .eq("status", "pending")
        .lte("created_at", cutoff)
        .order("created_at", desc=False)
        .limit(limit)
        .execute()
    )
    return [row for row in (response.data or []) if isinstance(row, dict)]


def _finalize_sync(
    supabase,
    *,
    order_id: str,
    external_transaction_id: str,
    status: str,
    amount: Decimal,
    currency: str,
) -> dict[str, Any]:
    response = supabase.rpc(
        "dz_finalize_platega_transaction",
        {
            "p_order_id": order_id,
            "p_external_transaction_id": external_transaction_id,
            "p_status": status,
            "p_amount": int(amount) if amount == amount.to_integral_value() else float(amount),
            "p_currency": currency,
        },
    ).execute()
    data = _rpc_payload(response)
    if data.get("ok") is not True:
        raise RuntimeError("database did not confirm Platega reconciliation")
    return data


async def reconcile_pending_platega_transactions(supabase) -> dict[str, int | bool]:
    """Reconcile one bounded batch of stale local Platega `pending` rows."""
    min_age_seconds = _bounded_env_int(
        "PLATEGA_RECONCILE_MIN_AGE_SECONDS",
        _DEFAULT_MIN_AGE_SECONDS,
        minimum=300,
        maximum=86400,
    )
    batch_limit = _bounded_env_int(
        "PLATEGA_RECONCILE_BATCH_LIMIT",
        _DEFAULT_BATCH_LIMIT,
        minimum=1,
        maximum=_MAX_BATCH_LIMIT,
    )
    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=min_age_seconds)
    ).isoformat()

    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError:
        log_event(
            "payments.platega.reconciliation.disabled",
            level="warning",
            reason="provider_credentials_missing",
        )
        return {"seen": 0, "pending": 0, "finalized": 0, "errors": 0, "disabled": True}

    try:
        rows = await asyncio.to_thread(
            _load_pending_sync,
            supabase,
            cutoff=cutoff,
            limit=batch_limit,
        )
    except asyncio.CancelledError:
        raise
    except Exception as error:
        capture_exception(error, event="payments.platega.reconciliation.load")
        return {"seen": 0, "pending": 0, "finalized": 0, "errors": 1, "disabled": False}

    summary: dict[str, int | bool] = {
        "seen": len(rows),
        "pending": 0,
        "finalized": 0,
        "errors": 0,
        "disabled": False,
    }
    if not rows:
        return summary

    async with PlategaClient(config) as client:
        for row in rows:
            try:
                order_id = _normalize_uuid(row.get("order_id"), field_name="order_id")
                transaction_id = _normalize_uuid(
                    row.get("external_transaction_id"),
                    field_name="external_transaction_id",
                )
                local_amount = _normalize_amount(row.get("amount"))
                local_currency = _normalize_currency(row.get("currency"))

                authoritative = await client.get_transaction(transaction_id)
                provider_status = authoritative.status.upper()

                if authoritative.amount != local_amount or authoritative.currency != local_currency:
                    raise RuntimeError("provider amount/currency does not match local ledger")

                provider_order_id = _normalize_uuid(
                    authoritative.payload,
                    field_name="provider payload",
                )
                if provider_order_id != order_id:
                    raise RuntimeError("provider payload does not match local order")

                if provider_status == "PENDING":
                    summary["pending"] = int(summary["pending"]) + 1
                    continue

                if provider_status not in _TERMINAL_STATUSES:
                    raise RuntimeError("provider returned unsupported reconciliation status")

                result = await asyncio.to_thread(
                    _finalize_sync,
                    supabase,
                    order_id=order_id,
                    external_transaction_id=transaction_id,
                    status=provider_status,
                    amount=authoritative.amount,
                    currency=authoritative.currency,
                )
                summary["finalized"] = int(summary["finalized"]) + 1
                log_event(
                    "payments.platega.reconciliation.finalized",
                    provider_status=provider_status,
                    reused=result.get("reused") is True,
                    applied=result.get("applied") is True,
                )
            except asyncio.CancelledError:
                raise
            except PlategaError as error:
                summary["errors"] = int(summary["errors"]) + 1
                capture_exception(
                    error,
                    event="payments.platega.reconciliation.provider",
                )
            except Exception as error:
                summary["errors"] = int(summary["errors"]) + 1
                capture_exception(
                    error,
                    event="payments.platega.reconciliation.item",
                )

    log_event(
        "payments.platega.reconciliation.batch",
        seen=int(summary["seen"]),
        pending=int(summary["pending"]),
        finalized=int(summary["finalized"]),
        errors=int(summary["errors"]),
    )
    return summary


async def run_platega_reconciliation_loop(supabase) -> None:
    """Run immediately after API readiness, then on a bounded interval."""
    interval_seconds = _bounded_env_int(
        "PLATEGA_RECONCILE_INTERVAL_SECONDS",
        _DEFAULT_INTERVAL_SECONDS,
        minimum=300,
        maximum=86400,
    )
    reset_reconciliation_status()

    while True:
        try:
            summary = await reconcile_pending_platega_transactions(supabase)
            record_reconciliation_summary(summary)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            record_reconciliation_summary(
                {
                    "seen": 0,
                    "pending": 0,
                    "finalized": 0,
                    "errors": 1,
                    "disabled": False,
                }
            )
            capture_exception(error, event="payments.platega.reconciliation.loop")

        await asyncio.sleep(interval_seconds)
