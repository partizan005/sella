"""Internal payment API boundary for DZ Seller Platega checkout.

P3.4 keeps Platega credentials inside the canonical API runtime. The seller bot
calls this route with a dedicated server-to-server token and never receives
merchant credentials.
"""

from __future__ import annotations

import asyncio
import hmac
import os
from decimal import Decimal
from urllib.parse import urlsplit

from aiohttp import web

from dz_seller_plans import get_seller_plan_offer
from dz_subscription_checkout import (
    CheckoutAlreadyPendingError,
    CheckoutStorageError,
    SellerIdentityAmbiguousError,
    SellerNotEligibleError,
    SubscriptionCheckoutError,
    SubscriptionCheckoutService,
)
from observability import capture_exception, log_event
from platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)

DZ_PAYMENT_INTERNAL_PATH = "/internal/dz-seller/payments/platega/checkout"
DZ_PAYMENT_INTERNAL_TOKEN_ENV = "DZ_SELLER_PAYMENT_INTERNAL_TOKEN"
DZ_PLATEGA_RETURN_URL_ENV = "DZ_PLATEGA_RETURN_URL"
DZ_PLATEGA_FAILED_URL_ENV = "DZ_PLATEGA_FAILED_URL"
DZ_INTERNAL_TOKEN_HEADER = "X-DZ-Internal-Token"


def _is_https_url(value: str) -> bool:
    parsed = urlsplit(str(value or "").strip())
    return (
        parsed.scheme.lower() == "https"
        and bool(parsed.hostname)
        and not parsed.username
        and not parsed.password
    )


def validate_payment_api_runtime_config() -> None:
    token = os.getenv(DZ_PAYMENT_INTERNAL_TOKEN_ENV, "").strip()
    if len(token) < 32:
        raise RuntimeError(
            f"{DZ_PAYMENT_INTERNAL_TOKEN_ENV} must contain at least 32 characters"
        )

    return_url = os.getenv(DZ_PLATEGA_RETURN_URL_ENV, "").strip()
    failed_url = os.getenv(DZ_PLATEGA_FAILED_URL_ENV, "").strip()
    if not _is_https_url(return_url):
        raise RuntimeError(f"{DZ_PLATEGA_RETURN_URL_ENV} must be an HTTPS URL")
    if not _is_https_url(failed_url):
        raise RuntimeError(f"{DZ_PLATEGA_FAILED_URL_ENV} must be an HTTPS URL")

    PlategaConfig.from_env()


def _authorized_internal_request(request: web.Request) -> bool:
    configured = os.getenv(DZ_PAYMENT_INTERNAL_TOKEN_ENV, "").strip()
    supplied = request.headers.get(DZ_INTERNAL_TOKEN_HEADER, "")
    return bool(configured) and hmac.compare_digest(configured, supplied)


def _decimal_json(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


async def _read_json_object(request: web.Request) -> dict:
    try:
        payload = await request.json()
    except Exception as error:
        raise ValueError("Request JSON is invalid") from error
    if not isinstance(payload, dict):
        raise ValueError("Request JSON must be an object")
    return payload


def _existing_checkout_sync(supabase, *, telegram_id: str, plan_key: str) -> dict | None:
    offer = get_seller_plan_offer(plan_key)

    sellers = (
        supabase.table("sellers")
        .select("id")
        .eq("telegram_id", telegram_id)
        .eq("status", "active")
        .eq("active", True)
        .limit(2)
        .execute()
    )
    seller_rows = [row for row in (sellers.data or []) if isinstance(row, dict)]
    if len(seller_rows) != 1:
        return None

    orders = (
        supabase.table("seller_subscription_orders")
        .select("id,status")
        .eq("seller_id", seller_rows[0]["id"])
        .eq("provider", "platega")
        .eq("plan", offer.internal_plan)
        .in_("status", ["created", "pending"])
        .limit(1)
        .execute()
    )
    order_rows = [row for row in (orders.data or []) if isinstance(row, dict)]
    if len(order_rows) != 1:
        return None

    order = order_rows[0]
    if order.get("status") != "pending":
        return {"reconciliation_required": True, "order_id": str(order.get("id") or "")}

    transactions = (
        supabase.table("seller_payment_transactions")
        .select("external_transaction_id,status,metadata")
        .eq("order_id", order["id"])
        .eq("provider", "platega")
        .eq("status", "pending")
        .limit(1)
        .execute()
    )
    tx_rows = [row for row in (transactions.data or []) if isinstance(row, dict)]
    if len(tx_rows) != 1:
        return {"reconciliation_required": True, "order_id": str(order.get("id") or "")}

    metadata = tx_rows[0].get("metadata") or {}
    if not isinstance(metadata, dict):
        metadata = {}
    payment_url = str(metadata.get("payment_url") or "").strip()
    if not _is_https_url(payment_url):
        return {"reconciliation_required": True, "order_id": str(order.get("id") or "")}

    return {
        "reconciliation_required": False,
        "order_id": str(order.get("id") or ""),
        "transaction_id": str(tx_rows[0].get("external_transaction_id") or ""),
        "payment_url": payment_url,
        "title": offer.title,
        "amount": _decimal_json(offer.price_rub),
        "currency": offer.currency,
        "access_days": offer.access_days,
    }


async def create_platega_checkout_route(request: web.Request) -> web.Response:
    if not _authorized_internal_request(request):
        log_event("payments.internal.unauthorized", level="warning")
        return web.json_response({"ok": False, "code": "UNAUTHORIZED"}, status=401)

    try:
        payload = await _read_json_object(request)
        telegram_id = str(payload.get("telegram_id") or "").strip()
        plan_key = str(payload.get("plan_key") or "").strip().lower()
        username = str(payload.get("username") or "").strip() or None
        if not telegram_id.isdigit() or int(telegram_id) <= 0:
            raise ValueError("telegram_id is invalid")
        get_seller_plan_offer(plan_key)
        if username is not None and len(username) > 128:
            raise ValueError("username is too long")
    except (ValueError, TypeError):
        return web.json_response({"ok": False, "code": "INVALID_REQUEST"}, status=400)

    supabase = request.app["dz_payment_supabase"]

    try:
        config = PlategaConfig.from_env()
        async with PlategaClient(config) as client:
            service = SubscriptionCheckoutService(
                supabase=supabase,
                platega=client,
                return_url=os.getenv(DZ_PLATEGA_RETURN_URL_ENV, "").strip(),
                failed_url=os.getenv(DZ_PLATEGA_FAILED_URL_ENV, "").strip(),
            )
            result = await service.create_platega_checkout(
                telegram_id=telegram_id,
                plan_key=plan_key,
                username=username,
            )
    except CheckoutAlreadyPendingError:
        try:
            existing = await asyncio.to_thread(
                _existing_checkout_sync,
                supabase,
                telegram_id=telegram_id,
                plan_key=plan_key,
            )
        except Exception as error:
            capture_exception(error, event="payments.checkout.reuse_lookup")
            return web.json_response({"ok": False, "code": "PAYMENT_TEMPORARILY_UNAVAILABLE"}, status=503)

        if existing and existing.get("reconciliation_required") is False:
            return web.json_response({"ok": True, "reused": True, **existing})
        return web.json_response({"ok": False, "code": "CHECKOUT_RECONCILIATION_REQUIRED"}, status=409)
    except SellerNotEligibleError:
        return web.json_response({"ok": False, "code": "SELLER_NOT_ELIGIBLE"}, status=403)
    except SellerIdentityAmbiguousError:
        return web.json_response({"ok": False, "code": "SELLER_IDENTITY_AMBIGUOUS"}, status=409)
    except (PlategaConfigurationError, PlategaError, CheckoutStorageError) as error:
        capture_exception(error, event="payments.checkout.provider_or_storage")
        return web.json_response({"ok": False, "code": "PAYMENT_TEMPORARILY_UNAVAILABLE"}, status=503)
    except SubscriptionCheckoutError:
        return web.json_response({"ok": False, "code": "INVALID_REQUEST"}, status=400)
    except Exception as error:
        capture_exception(error, event="payments.checkout.unexpected")
        return web.json_response({"ok": False, "code": "PAYMENT_TEMPORARILY_UNAVAILABLE"}, status=503)

    log_event("payments.checkout.created", provider="platega", reused=False)
    return web.json_response(
        {
            "ok": True,
            "reused": False,
            "order_id": result.order_id,
            "transaction_id": result.transaction_id,
            "payment_url": result.payment_url,
            "title": result.title,
            "amount": _decimal_json(result.amount),
            "currency": result.currency,
            "access_days": result.access_days,
        }
    )


def register_dz_payment_api(app: web.Application, *, supabase) -> None:
    if app.get("dz_payment_api_registered"):
        return
    app["dz_payment_supabase"] = supabase
    app.router.add_post(DZ_PAYMENT_INTERNAL_PATH, create_platega_checkout_route)
    app["dz_payment_api_registered"] = True
