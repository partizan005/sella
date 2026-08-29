"""Framework-neutral Platega callback authority for DZ subscription payments.

Both the legacy aiohttp runtime and the FastAPI migration adapter delegate here.
The provider remains authoritative: callback fields are authenticated, then the
transaction is re-read from Platega before the trusted database finalizer runs.
"""

from __future__ import annotations

import asyncio
import hmac
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping
from uuid import UUID

from observability import capture_exception, log_event
from platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)


PLATEGA_CALLBACK_PATH = "/payments/platega/callback"
_TERMINAL_STATUSES = frozenset({"CONFIRMED", "CANCELED", "CHARGEBACKED"})


class PlategaCallbackError(ValueError):
    """Callback input failed local structural validation."""


def _header(headers: Mapping[str, str] | Any, name: str) -> str:
    try:
        return str(headers.get(name, "") or "")
    except Exception:
        return ""


def _safe_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(str(left or ""), str(right or ""))


def _authorized_headers(headers: Mapping[str, str] | Any, config: PlategaConfig) -> bool:
    return _safe_equal(_header(headers, "X-MerchantId"), config.merchant_id) and _safe_equal(
        _header(headers, "X-Secret"), config.secret
    )


def _callback_transaction_id(payload: dict[str, Any]) -> str:
    candidate = str(payload.get("id") or "").strip()
    try:
        return str(UUID(candidate))
    except (ValueError, AttributeError) as error:
        raise PlategaCallbackError("callback transaction id is invalid") from error


def _callback_amount(payload: dict[str, Any]) -> Decimal:
    try:
        amount = Decimal(str(payload.get("amount")))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise PlategaCallbackError("callback amount is invalid") from error
    if not amount.is_finite() or amount <= 0:
        raise PlategaCallbackError("callback amount is invalid")
    if -amount.as_tuple().exponent > 2:
        raise PlategaCallbackError("callback amount precision is invalid")
    return amount.quantize(Decimal("0.01"))


def _callback_currency(payload: dict[str, Any]) -> str:
    currency = str(payload.get("currency") or "").strip().upper()
    if not currency.isascii() or not currency.isalpha() or not 3 <= len(currency) <= 8:
        raise PlategaCallbackError("callback currency is invalid")
    return currency


def _db_amount(amount: Decimal) -> int | float:
    if amount == amount.to_integral_value():
        return int(amount)
    return float(amount)


def _rpc_payload(response: Any) -> Any:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    return data


def _finalize_sync(
    supabase: Any,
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
            "p_amount": _db_amount(amount),
            "p_currency": currency,
        },
    ).execute()
    data = _rpc_payload(response)
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise RuntimeError("Database did not confirm Platega finalization")
    return data


async def process_platega_callback(
    *,
    headers: Mapping[str, str] | Any,
    payload: Any,
    supabase: Any,
) -> int:
    """Validate and finalize one Platega callback, returning the HTTP status."""

    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError as error:
        capture_exception(error, event="payments.platega.callback.configuration")
        return 503

    if not _authorized_headers(headers, config):
        log_event("payments.platega.callback.unauthorized", level="warning")
        return 401

    if not isinstance(payload, dict):
        log_event("payments.platega.callback.invalid_payload", level="warning")
        return 400

    try:
        transaction_id = _callback_transaction_id(payload)
        callback_amount = _callback_amount(payload)
        callback_currency = _callback_currency(payload)
    except PlategaCallbackError:
        log_event("payments.platega.callback.invalid_payload", level="warning")
        return 400

    try:
        async with PlategaClient(config) as client:
            authoritative = await client.get_transaction(transaction_id)
    except PlategaError as error:
        capture_exception(error, event="payments.platega.callback.provider_verify")
        return 503

    if (
        authoritative.amount != callback_amount
        or authoritative.currency != callback_currency
    ):
        log_event("payments.platega.callback.provider_mismatch", level="error")
        return 409

    provider_status = authoritative.status.upper()
    if provider_status == "PENDING":
        return 503
    if provider_status not in _TERMINAL_STATUSES:
        log_event(
            "payments.platega.callback.unknown_status",
            level="error",
            provider_status=provider_status[:32],
        )
        return 422

    try:
        provider_order_id = str(UUID(str(authoritative.payload or "").strip()))
    except (ValueError, AttributeError):
        log_event(
            "payments.platega.callback.invalid_provider_payload",
            level="error",
        )
        return 409

    try:
        result = await asyncio.to_thread(
            _finalize_sync,
            supabase,
            order_id=provider_order_id,
            external_transaction_id=authoritative.transaction_id,
            status=provider_status,
            amount=authoritative.amount,
            currency=authoritative.currency,
        )
    except Exception as error:
        capture_exception(
            error,
            event="payments.platega.callback.database_finalize",
        )
        return 503

    log_event(
        "payments.platega.callback.processed",
        provider_status=provider_status,
        applied=result.get("applied") is True,
        reused=result.get("reused") is True,
    )
    return 200
