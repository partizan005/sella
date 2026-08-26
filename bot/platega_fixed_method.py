"""Fixed-payment-method Platega adapter used by DZ Seller P3.5D.

Platega's generic /v2/transaction/process endpoint lets the payer change the
payment method on the hosted page, which makes a fixed customer price
impossible when methods have different fees. P3.5D therefore uses the provider
confirmed POST /transaction/process contract and passes paymentMethod from a
server-owned quote.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from platega_provider import (
    PlategaClient,
    PlategaPaymentLink,
    PlategaProtocolError,
    _build_create_payload,
    _normalize_status,
    _normalize_uuid,
    _optional_text,
    _validate_https_url,
)


PLATEGA_FIXED_CREATE_PATH = "/transaction/process"


class FixedMethodPlategaClient(PlategaClient):
    async def create_fixed_payment(
        self,
        *,
        amount: Any,
        currency: str,
        payment_method: int,
        description: str,
        return_url: str,
        failed_url: str,
        payload: str,
        user_id: str | int,
        username: str | None = None,
        client_ip: str | None = None,
    ) -> PlategaPaymentLink:
        """Create exactly one Platega transaction for one server-owned method.

        This call intentionally inherits the no-retry rule from PlategaClient:
        if provider creation succeeds but the response is lost, callers must
        reconcile instead of blindly issuing a second POST.
        """

        try:
            normalized_method = int(payment_method)
        except (TypeError, ValueError) as error:
            raise ValueError("payment_method must be a positive integer") from error
        if normalized_method <= 0:
            raise ValueError("payment_method must be a positive integer")

        body = _build_create_payload(
            amount=amount,
            currency=currency,
            description=description,
            return_url=return_url,
            failed_url=failed_url,
            payload=payload,
            user_id=user_id,
            username=username,
            client_ip=client_ip,
        )
        body["paymentMethod"] = normalized_method

        data = await self._request_json(
            "POST",
            PLATEGA_FIXED_CREATE_PATH,
            json_body=body,
        )

        try:
            transaction_id = _normalize_uuid(
                data.get("transactionId"),
                field_name="transactionId",
            )
            payment_url = _validate_https_url(
                data.get("redirect"),
                field_name="Platega payment redirect",
            )
        except ValueError as error:
            raise PlategaProtocolError(
                "Platega fixed-method response contains invalid transaction data"
            ) from error

        status = _normalize_status(data.get("status"))
        rate_raw = data.get("usdtRate")
        rate = None
        if rate_raw not in (None, ""):
            try:
                rate = Decimal(str(rate_raw))
            except (InvalidOperation, ValueError, TypeError) as error:
                raise PlategaProtocolError(
                    "Platega fixed-method response contains invalid usdtRate"
                ) from error

        return PlategaPaymentLink(
            transaction_id=transaction_id,
            status=status,
            url=payment_url,
            expires_in=_optional_text(data.get("expiresIn"), max_length=64),
            rate=rate,
        )
