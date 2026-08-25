"""Platega callback authority for DZ Seller subscription payments.

P3.3 defines the callback route and processing contract but does not register it
in the production API runtime yet. P3.4 performs that wiring after reviewed SQL
is applied and provider environment variables are present.
"""

from __future__ import annotations

import asyncio
import hmac
from decimal import Decimal, InvalidOperation
from uuid import UUID

from aiohttp import web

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
    pass


def _safe_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(str(left or ""), str(right or ""))


def _authorized_callback(request: web.Request, config: PlategaConfig) -> bool:
    return _safe_equal(request.headers.get("X-MerchantId", ""), config.merchant_id) and _safe_equal(
        request.headers.get("X-Secret", ""), config.secret
    )


def _callback_transaction_id(payload: dict) -> str:
    candidate = str(payload.get("id") or "").strip()
    try:
        return str(UUID(candidate))
    except (ValueError, AttributeError) as error:
        raise PlategaCallbackError("callback transaction id is invalid") from error


def _callback_amount(payload: dict) -> Decimal:
    try:
        amount = Decimal(str(payload.get("amount")))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise PlategaCallbackError("callback amount is invalid") from error
    if not amount.is_finite() or amount <= 0:
        raise PlategaCallbackError("callback amount is invalid")
    if -amount.as_tuple().exponent > 2:
        raise PlategaCallbackError("callback amount precision is invalid")
    return amount.quantize(Decimal("0.01"))


def _callback_currency(payload: dict) -> str:
    currency = str(payload.get("currency") or "").strip().upper()
    if not currency.isascii() or not currency.isalpha() or not 3 <= len(currency) <= 8:
        raise PlategaCallbackError("callback currency is invalid")
    return currency


def _db_amount(amount: Decimal) -> int | float:
    if amount == amount.to_integral_value():
        return int(amount)
    return float(amount)


def _rpc_payload(response):
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    return data


def _finalize_sync(
    supabase,
    *,
    order_id: str,
    external_transaction_id: str,
    status: str,
    amount: Decimal,
    currency: str,
) -> dict:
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


async def _json_payload(request: web.Request) -> dict:
    try:
        data = await request.json()
    except Exception as error:
        raise PlategaCallbackError("callback JSON is invalid") from error
    if not isinstance(data, dict):
        raise PlategaCallbackError("callback JSON must be an object")
    return data


async def platega_callback(request: web.Request) -> web.Response:
    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError as error:
        capture_exception(error, event="payments.platega.callback.configuration")
        return web.Response(status=503)

    if not _authorized_callback(request, config):
        log_event("payments.platega.callback.unauthorized", level="warning")
        return web.Response(status=401)

    try:
        payload = await _json_payload(request)
        transaction_id = _callback_transaction_id(payload)
        callback_amount = _callback_amount(payload)
        callback_currency = _callback_currency(payload)
    except PlategaCallbackError:
        log_event("payments.platega.callback.invalid_payload", level="warning")
        return web.Response(status=400)

    try:
        async with PlategaClient(config) as client:
            authoritative = await client.get_transaction(transaction_id)
    except PlategaError as error:
        capture_exception(error, event="payments.platega.callback.provider_verify")
        return web.Response(status=503)

    if authoritative.amount != callback_amount or authoritative.currency != callback_currency:
        log_event("payments.platega.callback.provider_mismatch", level="error")
        return web.Response(status=409)

    provider_status = authoritative.status.upper()
    if provider_status == "PENDING":
        return web.Response(status=503)
    if provider_status not in _TERMINAL_STATUSES:
        log_event(
            "payments.platega.callback.unknown_status",
            level="error",
            provider_status=provider_status[:32],
        )
        return web.Response(status=422)

    try:
        provider_order_id = str(UUID(str(authoritative.payload or "").strip()))
    except (ValueError, AttributeError):
        log_event("payments.platega.callback.invalid_provider_payload", level="error")
        return web.Response(status=409)

    try:
        result = await asyncio.to_thread(
            _finalize_sync,
            request.app["dz_platega_supabase"],
            order_id=provider_order_id,
            external_transaction_id=authoritative.transaction_id,
            status=provider_status,
            amount=authoritative.amount,
            currency=authoritative.currency,
        )
    except Exception as error:
        capture_exception(error, event="payments.platega.callback.database_finalize")
        return web.Response(status=503)

    log_event(
        "payments.platega.callback.processed",
        provider_status=provider_status,
        applied=result.get("applied") is True,
        reused=result.get("reused") is True,
    )
    return web.Response(status=200)


def register_platega_webhook(app: web.Application, *, supabase) -> None:
    if app.get("dz_platega_webhook_registered"):
        return
    app["dz_platega_supabase"] = supabase
    app.router.add_post(PLATEGA_CALLBACK_PATH, platega_callback)
    app["dz_platega_webhook_registered"] = True
