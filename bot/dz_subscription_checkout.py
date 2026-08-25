"""Trusted server authority for creating DZ Seller Platega checkout intents.

P3.2 creates the local subscription order before talking to Platega. The caller
supplies only Telegram identity and a public plan key; seller id, internal plan,
price, currency and access duration are resolved on the trusted backend.

This module does not process provider callbacks and does not apply entitlement.
Production checkout stays fail-closed until P3.3/P3.4 are complete.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from dz_seller_plans import (
    SELLER_SUBSCRIPTION_TERMS_VERSION,
    SellerPlanOffer,
    get_seller_plan_offer,
)
from platega_provider import PlategaClient, PlategaError, PlategaPaymentLink


class SubscriptionCheckoutError(RuntimeError):
    code = "CHECKOUT_ERROR"


class SellerNotEligibleError(SubscriptionCheckoutError):
    code = "SELLER_NOT_ELIGIBLE"


class SellerIdentityAmbiguousError(SubscriptionCheckoutError):
    code = "SELLER_IDENTITY_AMBIGUOUS"


class CheckoutAlreadyPendingError(SubscriptionCheckoutError):
    code = "CHECKOUT_ALREADY_PENDING"


class CheckoutStorageError(SubscriptionCheckoutError):
    code = "CHECKOUT_STORAGE_ERROR"


@dataclass(frozen=True)
class PlategaCheckoutResult:
    order_id: str
    transaction_id: str
    payment_url: str
    provider_status: str
    plan_key: str
    title: str
    amount: Decimal
    currency: str
    access_days: int
    expires_in: str | None = None


def _normalize_telegram_id(value: int | str) -> str:
    candidate = str(value or "").strip()
    if not candidate.isdigit() or int(candidate) <= 0:
        raise SellerNotEligibleError("Telegram identity is invalid")
    return candidate


def _normalize_order_id(value: Any) -> str:
    try:
        return str(UUID(str(value or "").strip()))
    except (ValueError, AttributeError) as error:
        raise CheckoutStorageError("Payment order id is invalid") from error


def _decimal_for_db(amount: Decimal) -> int | float:
    if amount == amount.to_integral_value():
        return int(amount)
    return float(amount)


class SubscriptionCheckoutService:
    def __init__(
        self,
        *,
        supabase,
        platega: PlategaClient,
        return_url: str,
        failed_url: str,
    ):
        self._supabase = supabase
        self._platega = platega
        self._return_url = str(return_url or "").strip()
        self._failed_url = str(failed_url or "").strip()

    def _resolve_active_seller_sync(self, telegram_id: str) -> dict[str, Any]:
        response = (
            self._supabase.table("sellers")
            .select("id,telegram_id,status,active,shop_name,name")
            .eq("telegram_id", telegram_id)
            .eq("status", "active")
            .eq("active", True)
            .limit(2)
            .execute()
        )
        rows = [row for row in (response.data or []) if isinstance(row, dict)]
        if not rows:
            raise SellerNotEligibleError("Active seller was not found")
        if len(rows) != 1:
            raise SellerIdentityAmbiguousError(
                "Multiple active seller rows share one Telegram identity"
            )
        return rows[0]

    def _find_open_order_sync(self, seller_id: int, offer: SellerPlanOffer):
        response = (
            self._supabase.table("seller_subscription_orders")
            .select("id,status")
            .eq("seller_id", seller_id)
            .eq("provider", "platega")
            .eq("plan", offer.internal_plan)
            .in_("status", ["created", "pending"])
            .limit(1)
            .execute()
        )
        return (response.data or [None])[0]

    def _create_order_sync(
        self,
        *,
        seller: dict[str, Any],
        telegram_id: str,
        offer: SellerPlanOffer,
    ) -> str:
        seller_id = int(seller["id"])
        if self._find_open_order_sync(seller_id, offer):
            raise CheckoutAlreadyPendingError(
                "A Platega checkout is already open for this seller and plan"
            )

        payload = {
            "seller_id": seller_id,
            "telegram_id": telegram_id,
            "plan": offer.internal_plan,
            "billing_period": offer.billing_period,
            "provider": "platega",
            "price_amount": _decimal_for_db(offer.price_rub),
            "price_currency": offer.currency,
            "access_days": offer.access_days,
            "terms_version": SELLER_SUBSCRIPTION_TERMS_VERSION,
            "status": "created",
        }
        try:
            response = (
                self._supabase.table("seller_subscription_orders")
                .insert(payload)
                .execute()
            )
        except Exception as error:
            if self._find_open_order_sync(seller_id, offer):
                raise CheckoutAlreadyPendingError(
                    "A Platega checkout is already open for this seller and plan"
                ) from error
            raise CheckoutStorageError("Could not create payment order") from error

        rows = [row for row in (response.data or []) if isinstance(row, dict)]
        if len(rows) != 1:
            raise CheckoutStorageError("Payment order insert returned no row")
        return _normalize_order_id(rows[0].get("id"))

    def _mark_created_order_failed_sync(self, order_id: str) -> None:
        try:
            (
                self._supabase.table("seller_subscription_orders")
                .update({"status": "failed"})
                .eq("id", order_id)
                .eq("status", "created")
                .execute()
            )
        except Exception:
            return

    def _attach_transaction_sync(
        self,
        *,
        order_id: str,
        offer: SellerPlanOffer,
        link: PlategaPaymentLink,
    ) -> None:
        metadata = {
            "payment_url": link.url,
            "provider_status": link.status,
        }
        if link.expires_in:
            metadata["expires_in"] = link.expires_in
        if link.rate is not None:
            metadata["rate"] = str(link.rate)

        try:
            response = self._supabase.rpc(
                "dz_attach_platega_transaction",
                {
                    "p_order_id": order_id,
                    "p_external_transaction_id": link.transaction_id,
                    "p_amount": _decimal_for_db(offer.price_rub),
                    "p_currency": offer.currency,
                    "p_metadata": metadata,
                },
            ).execute()
        except Exception as error:
            raise CheckoutStorageError(
                "Could not attach Platega transaction to payment order"
            ) from error

        data = response.data
        if isinstance(data, list):
            data = data[0] if data else None
        if not isinstance(data, dict) or data.get("ok") is not True:
            raise CheckoutStorageError(
                "Platega transaction attachment was not confirmed by database"
            )

    async def create_platega_checkout(
        self,
        *,
        telegram_id: int | str,
        plan_key: str,
        username: str | None = None,
    ) -> PlategaCheckoutResult:
        normalized_telegram_id = _normalize_telegram_id(telegram_id)
        try:
            offer = get_seller_plan_offer(plan_key)
        except ValueError as error:
            raise SubscriptionCheckoutError("Unsupported seller plan") from error

        seller = await asyncio.to_thread(
            self._resolve_active_seller_sync,
            normalized_telegram_id,
        )
        order_id = await asyncio.to_thread(
            self._create_order_sync,
            seller=seller,
            telegram_id=normalized_telegram_id,
            offer=offer,
        )

        try:
            link = await self._platega.create_payment(
                amount=offer.price_rub,
                currency=offer.currency,
                description=f"DZ Seller · {offer.title} · 30 дней",
                return_url=self._return_url,
                failed_url=self._failed_url,
                payload=order_id,
                user_id=normalized_telegram_id,
                username=username,
            )
        except PlategaError:
            await asyncio.to_thread(self._mark_created_order_failed_sync, order_id)
            raise
        except Exception:
            await asyncio.to_thread(self._mark_created_order_failed_sync, order_id)
            raise

        try:
            await asyncio.to_thread(
                self._attach_transaction_sync,
                order_id=order_id,
                offer=offer,
                link=link,
            )
        except Exception:
            await asyncio.to_thread(self._mark_created_order_failed_sync, order_id)
            raise

        return PlategaCheckoutResult(
            order_id=order_id,
            transaction_id=link.transaction_id,
            payment_url=link.url,
            provider_status=link.status,
            plan_key=offer.key,
            title=offer.title,
            amount=offer.price_rub,
            currency=offer.currency,
            access_days=offer.access_days,
            expires_in=link.expires_in,
        )
