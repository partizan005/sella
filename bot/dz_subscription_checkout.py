"""Trusted server authority for creating DZ Seller Platega checkout intents.

P3.5D separates the public DZ tariff price from the provider base amount. The
caller supplies only Telegram identity, a public plan key and an allowed payment
method key. Seller identity, product price, Platega method code, provider amount,
fee snapshot and customer charge are all resolved on the trusted backend.

If an older checkout is already open, the service first asks Platega for the
authoritative transaction status. A confirmed payment is finalized, a canceled
payment is closed locally, and only a still-pending transaction may be reused.
This lets P3.5D safely recover the legacy generic test transactions without
blind duplicate creates.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from dz_payment_quotes import PlategaPaymentQuote, get_platega_payment_quote
from dz_seller_plans import (
    SELLER_SUBSCRIPTION_TERMS_VERSION,
    SellerPlanOffer,
    get_seller_plan_offer,
)
from platega_fixed_method import FixedMethodPlategaClient
from platega_provider import PlategaError, PlategaPaymentLink, PlategaTransaction


class SubscriptionCheckoutError(RuntimeError):
    code = "CHECKOUT_ERROR"


class SellerNotEligibleError(SubscriptionCheckoutError):
    code = "SELLER_NOT_ELIGIBLE"


class SellerIdentityAmbiguousError(SubscriptionCheckoutError):
    code = "SELLER_IDENTITY_AMBIGUOUS"


class CheckoutAlreadyPendingError(SubscriptionCheckoutError):
    code = "CHECKOUT_ALREADY_PENDING"


class CheckoutMethodConflictError(SubscriptionCheckoutError):
    code = "CHECKOUT_METHOD_CONFLICT"


class CheckoutAlreadyConfirmedError(SubscriptionCheckoutError):
    code = "CHECKOUT_ALREADY_CONFIRMED"


class CheckoutReconciliationRequiredError(SubscriptionCheckoutError):
    code = "CHECKOUT_RECONCILIATION_REQUIRED"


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
    payment_method: str
    payment_method_title: str
    customer_charge_amount: Decimal
    provider_fee_percent: Decimal
    expires_in: str | None = None
    reused: bool = False


def _normalize_telegram_id(value: int | str) -> str:
    candidate = str(value or "").strip()
    if not candidate.isdigit() or int(candidate) <= 0:
        raise SellerNotEligibleError("Telegram identity is invalid")
    return candidate


def _normalize_uuid(value: Any, *, field_name: str) -> str:
    try:
        return str(UUID(str(value or "").strip()))
    except (ValueError, AttributeError) as error:
        raise CheckoutStorageError(f"{field_name} is invalid") from error


def _decimal_for_db(amount: Decimal) -> int | float:
    if amount == amount.to_integral_value():
        return int(amount)
    return float(amount)


def _decimal_from_row(value: Any, *, field_name: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise CheckoutReconciliationRequiredError(
            f"Stored {field_name} is invalid"
        ) from error
    if not amount.is_finite():
        raise CheckoutReconciliationRequiredError(
            f"Stored {field_name} is invalid"
        )
    return amount.quantize(Decimal("0.01"))


def _https_url(value: Any) -> str:
    candidate = str(value or "").strip()
    parsed = urlsplit(candidate)
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise CheckoutReconciliationRequiredError(
            "Stored payment URL is missing or invalid"
        )
    return candidate


def _rpc_payload(response) -> dict[str, Any]:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        data = data[0] if data else None
    if not isinstance(data, dict):
        raise CheckoutStorageError("Database RPC returned invalid data")
    return data


class SubscriptionCheckoutService:
    def __init__(
        self,
        *,
        supabase,
        platega: FixedMethodPlategaClient,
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

    def _find_open_order_sync(
        self,
        seller_id: int,
        offer: SellerPlanOffer,
    ) -> dict[str, Any] | None:
        response = (
            self._supabase.table("seller_subscription_orders")
            .select("id,status")
            .eq("seller_id", seller_id)
            .eq("provider", "platega")
            .eq("plan", offer.internal_plan)
            .in_("status", ["created", "pending"])
            .limit(2)
            .execute()
        )
        rows = [row for row in (response.data or []) if isinstance(row, dict)]
        if len(rows) > 1:
            raise CheckoutStorageError(
                "Multiple open payment orders violate the checkout invariant"
            )
        return rows[0] if rows else None

    def _pending_transaction_sync(self, order_id: str) -> dict[str, Any]:
        response = (
            self._supabase.table("seller_payment_transactions")
            .select(
                "external_transaction_id,status,metadata,amount,currency,"
                "payment_method,provider_method_code,customer_charge_amount,"
                "provider_fee_percent"
            )
            .eq("order_id", order_id)
            .eq("provider", "platega")
            .eq("status", "pending")
            .limit(2)
            .execute()
        )
        rows = [row for row in (response.data or []) if isinstance(row, dict)]
        if len(rows) != 1:
            raise CheckoutReconciliationRequiredError(
                "Pending order does not have exactly one pending provider transaction"
            )
        return rows[0]

    def _finalize_existing_sync(
        self,
        *,
        order_id: str,
        transaction: PlategaTransaction,
    ) -> dict[str, Any]:
        try:
            response = self._supabase.rpc(
                "dz_finalize_platega_transaction",
                {
                    "p_order_id": order_id,
                    "p_external_transaction_id": transaction.transaction_id,
                    "p_status": transaction.status,
                    "p_amount": _decimal_for_db(transaction.amount),
                    "p_currency": transaction.currency,
                },
            ).execute()
        except Exception as error:
            raise CheckoutStorageError(
                "Could not reconcile existing Platega transaction"
            ) from error
        data = _rpc_payload(response)
        if data.get("ok") is not True:
            raise CheckoutStorageError(
                "Database did not confirm existing Platega reconciliation"
            )
        return data

    def _build_recovered_checkout(
        self,
        *,
        order_id: str,
        transaction: dict[str, Any],
        offer: SellerPlanOffer,
        quote: PlategaPaymentQuote,
    ) -> PlategaCheckoutResult:
        stored_method = str(transaction.get("payment_method") or "").strip().lower()
        if not stored_method:
            raise CheckoutReconciliationRequiredError(
                "Legacy generic checkout remains pending at the provider"
            )
        if stored_method != quote.method:
            raise CheckoutMethodConflictError(
                "Another payment method is already pending for this tariff"
            )

        try:
            stored_method_code = int(transaction.get("provider_method_code"))
        except (TypeError, ValueError) as error:
            raise CheckoutReconciliationRequiredError(
                "Stored provider payment method is invalid"
            ) from error
        if stored_method_code != quote.provider_method_code:
            raise CheckoutReconciliationRequiredError(
                "Stored provider payment method does not match the server quote"
            )

        stored_provider_amount = _decimal_from_row(
            transaction.get("amount"), field_name="provider amount"
        )
        stored_customer_amount = _decimal_from_row(
            transaction.get("customer_charge_amount"), field_name="customer charge"
        )
        try:
            stored_fee = Decimal(str(transaction.get("provider_fee_percent")))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise CheckoutReconciliationRequiredError(
                "Stored provider fee is invalid"
            ) from error

        if (
            stored_provider_amount != quote.provider_amount
            or stored_customer_amount != quote.customer_charge_amount
            or stored_fee != quote.provider_fee_percent
            or str(transaction.get("currency") or "").strip().upper() != offer.currency
        ):
            raise CheckoutReconciliationRequiredError(
                "Stored payment quote does not match current server authority"
            )

        transaction_id = _normalize_uuid(
            transaction.get("external_transaction_id"),
            field_name="Provider transaction id",
        )
        metadata = transaction.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise CheckoutReconciliationRequiredError(
                "Provider transaction metadata is invalid"
            )
        payment_url = _https_url(metadata.get("payment_url"))
        provider_status = (
            str(metadata.get("provider_status") or "PENDING").strip().upper()
            or "PENDING"
        )
        expires_in = str(metadata.get("expires_in") or "").strip() or None

        return PlategaCheckoutResult(
            order_id=order_id,
            transaction_id=transaction_id,
            payment_url=payment_url,
            provider_status=provider_status,
            plan_key=offer.key,
            title=offer.title,
            amount=offer.price_rub,
            currency=offer.currency,
            access_days=offer.access_days,
            payment_method=quote.method,
            payment_method_title=quote.title,
            customer_charge_amount=quote.customer_charge_amount,
            provider_fee_percent=quote.provider_fee_percent,
            expires_in=expires_in,
            reused=True,
        )

    async def _recover_or_reconcile_open_checkout(
        self,
        *,
        seller_id: int,
        offer: SellerPlanOffer,
        quote: PlategaPaymentQuote,
    ) -> PlategaCheckoutResult | None:
        order = await asyncio.to_thread(
            self._find_open_order_sync,
            seller_id,
            offer,
        )
        if not order:
            return None

        order_id = _normalize_uuid(order.get("id"), field_name="Payment order id")
        if str(order.get("status") or "").strip().lower() != "pending":
            raise CheckoutReconciliationRequiredError(
                "An earlier provider-create attempt has no attached transaction"
            )

        transaction = await asyncio.to_thread(
            self._pending_transaction_sync,
            order_id,
        )
        transaction_id = _normalize_uuid(
            transaction.get("external_transaction_id"),
            field_name="Provider transaction id",
        )
        local_amount = _decimal_from_row(
            transaction.get("amount"), field_name="provider amount"
        )
        local_currency = str(transaction.get("currency") or "").strip().upper()

        try:
            authoritative = await self._platega.get_transaction(transaction_id)
        except PlategaError as error:
            raise CheckoutReconciliationRequiredError(
                "Existing provider transaction could not be verified"
            ) from error

        if authoritative.amount != local_amount or authoritative.currency != local_currency:
            raise CheckoutReconciliationRequiredError(
                "Existing provider transaction does not match the local ledger"
            )
        try:
            provider_order_id = str(UUID(str(authoritative.payload or "").strip()))
        except (ValueError, AttributeError) as error:
            raise CheckoutReconciliationRequiredError(
                "Existing provider transaction has invalid order payload"
            ) from error
        if provider_order_id != order_id:
            raise CheckoutReconciliationRequiredError(
                "Existing provider transaction points to another local order"
            )

        provider_status = authoritative.status.upper()
        if provider_status == "CANCELED":
            await asyncio.to_thread(
                self._finalize_existing_sync,
                order_id=order_id,
                transaction=authoritative,
            )
            return None
        if provider_status == "CONFIRMED":
            result = await asyncio.to_thread(
                self._finalize_existing_sync,
                order_id=order_id,
                transaction=authoritative,
            )
            if result.get("applied") is True:
                raise CheckoutAlreadyConfirmedError(
                    "Existing payment was confirmed and subscription was applied"
                )
            raise CheckoutReconciliationRequiredError(
                "Existing payment is confirmed but entitlement needs support"
            )
        if provider_status == "CHARGEBACKED":
            await asyncio.to_thread(
                self._finalize_existing_sync,
                order_id=order_id,
                transaction=authoritative,
            )
            raise CheckoutReconciliationRequiredError(
                "Existing payment was charged back"
            )
        if provider_status != "PENDING":
            raise CheckoutReconciliationRequiredError(
                "Existing provider transaction has an unsupported status"
            )

        return self._build_recovered_checkout(
            order_id=order_id,
            transaction=transaction,
            offer=offer,
            quote=quote,
        )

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
        return _normalize_uuid(rows[0].get("id"), field_name="Payment order id")

    def _attach_transaction_sync(
        self,
        *,
        order_id: str,
        offer: SellerPlanOffer,
        quote: PlategaPaymentQuote,
        link: PlategaPaymentLink,
    ) -> None:
        metadata = {
            "payment_url": link.url,
            "provider_status": link.status,
            "quote_version": "2026-08-26-p3.5d",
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
                    "p_amount": _decimal_for_db(quote.provider_amount),
                    "p_currency": offer.currency,
                    "p_payment_method": quote.method,
                    "p_provider_method_code": quote.provider_method_code,
                    "p_customer_charge_amount": _decimal_for_db(
                        quote.customer_charge_amount
                    ),
                    "p_provider_fee_percent": _decimal_for_db(
                        quote.provider_fee_percent
                    ),
                    "p_metadata": metadata,
                },
            ).execute()
        except Exception as error:
            raise CheckoutStorageError(
                "Could not attach Platega transaction to payment order"
            ) from error

        data = _rpc_payload(response)
        if data.get("ok") is not True:
            raise CheckoutStorageError(
                "Platega transaction attachment was not confirmed by database"
            )

    async def create_platega_checkout(
        self,
        *,
        telegram_id: int | str,
        plan_key: str,
        payment_method: str,
        username: str | None = None,
    ) -> PlategaCheckoutResult:
        normalized_telegram_id = _normalize_telegram_id(telegram_id)
        try:
            offer = get_seller_plan_offer(plan_key)
            quote = get_platega_payment_quote(offer, payment_method)
        except ValueError as error:
            raise SubscriptionCheckoutError(
                "Unsupported seller plan or payment method"
            ) from error

        seller = await asyncio.to_thread(
            self._resolve_active_seller_sync,
            normalized_telegram_id,
        )
        seller_id = int(seller["id"])

        existing = await self._recover_or_reconcile_open_checkout(
            seller_id=seller_id,
            offer=offer,
            quote=quote,
        )
        if existing is not None:
            return existing

        try:
            order_id = await asyncio.to_thread(
                self._create_order_sync,
                seller=seller,
                telegram_id=normalized_telegram_id,
                offer=offer,
            )
        except CheckoutAlreadyPendingError:
            existing = await self._recover_or_reconcile_open_checkout(
                seller_id=seller_id,
                offer=offer,
                quote=quote,
            )
            if existing is not None:
                return existing
            raise CheckoutReconciliationRequiredError(
                "Concurrent checkout creation requires reconciliation"
            )

        # Do not retry this POST automatically. A timeout/disconnect after the
        # provider accepted the request is ambiguous. Keeping the order `created`
        # intentionally blocks a blind second checkout.
        try:
            link = await self._platega.create_fixed_payment(
                amount=quote.provider_amount,
                currency=offer.currency,
                payment_method=quote.provider_method_code,
                description=f"DZ Seller · {offer.title} · 30 дней",
                return_url=self._return_url,
                failed_url=self._failed_url,
                payload=order_id,
                user_id=normalized_telegram_id,
                username=username,
            )
        except PlategaError as error:
            raise CheckoutReconciliationRequiredError(
                "Provider-create outcome is ambiguous; blind retry is blocked"
            ) from error

        try:
            await asyncio.to_thread(
                self._attach_transaction_sync,
                order_id=order_id,
                offer=offer,
                quote=quote,
                link=link,
            )
        except CheckoutStorageError as error:
            raise CheckoutReconciliationRequiredError(
                "Provider transaction exists but local attachment needs reconciliation"
            ) from error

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
            payment_method=quote.method,
            payment_method_title=quote.title,
            customer_charge_amount=quote.customer_charge_amount,
            provider_fee_percent=quote.provider_fee_percent,
            expires_in=link.expires_in,
            reused=False,
        )
