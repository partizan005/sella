"""Server-only Platega API adapter for DZ Seller subscriptions.

Stage P3.1 intentionally contains no seller entitlement business logic and no
Telegram UI integration. Callers provide server-authoritative amount/reference
values; later stages persist the local order, reconcile provider callbacks, and
apply access through the existing DZ payment core.

Security / reliability invariants:
- credentials are read lazily from backend environment variables;
- secrets are never included in repr/error strings;
- payment creation has no automatic retry because the provider does not
  document an idempotency key for POST /v2/transaction/process;
- returned payment URLs must be HTTPS;
- status reads are server-to-server through authenticated Platega API calls.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping
from urllib.parse import urlsplit
from uuid import UUID

import aiohttp


PLATEGA_BASE_URL = "https://app.platega.io"
PLATEGA_CREATE_PATH = "/v2/transaction/process"
PLATEGA_STATUS_PATH_PREFIX = "/transaction/"
PLATEGA_MERCHANT_ENV = "PLATEGA_MERCHANT_ID"
PLATEGA_SECRET_ENV = "PLATEGA_SECRET"

_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20, connect=8, sock_read=15)
_SAFE_CURRENCY = re.compile(r"^[A-Z]{3,8}$")


class PlategaError(RuntimeError):
    """Base class for safe provider-adapter failures."""


class PlategaConfigurationError(PlategaError):
    """Required server configuration is missing or invalid."""


class PlategaRequestError(PlategaError):
    """Network, timeout, or non-success HTTP response from Platega."""

    def __init__(self, message: str, *, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


class PlategaProtocolError(PlategaError):
    """Provider response is syntactically valid HTTP but violates our contract."""


@dataclass(frozen=True)
class PlategaConfig:
    merchant_id: str
    secret: str = field(repr=False)
    base_url: str = PLATEGA_BASE_URL

    @classmethod
    def from_env(cls) -> "PlategaConfig":
        merchant_id = os.getenv(PLATEGA_MERCHANT_ENV, "").strip()
        secret = os.getenv(PLATEGA_SECRET_ENV, "").strip()
        if not merchant_id:
            raise PlategaConfigurationError(
                f"{PLATEGA_MERCHANT_ENV} is required on the trusted backend"
            )
        if not secret:
            raise PlategaConfigurationError(
                f"{PLATEGA_SECRET_ENV} is required on the trusted backend"
            )
        _validate_merchant_id(merchant_id)
        _validate_https_url(PLATEGA_BASE_URL, field_name="Platega base URL")
        return cls(merchant_id=merchant_id, secret=secret)


@dataclass(frozen=True)
class PlategaPaymentLink:
    transaction_id: str
    status: str
    url: str
    expires_in: str | None = None
    rate: Decimal | None = None


@dataclass(frozen=True)
class PlategaTransaction:
    transaction_id: str
    status: str
    amount: Decimal
    currency: str
    payment_method: str | int | None = None
    payload: str | None = None
    description: str | None = None


def _validate_merchant_id(value: str) -> None:
    try:
        UUID(value)
    except (ValueError, AttributeError) as error:
        raise PlategaConfigurationError(
            f"{PLATEGA_MERCHANT_ENV} must be a UUID"
        ) from error


def _validate_https_url(value: str, *, field_name: str) -> str:
    candidate = str(value or "").strip()
    parsed = urlsplit(candidate)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError(f"{field_name} must be an absolute HTTPS URL")
    if parsed.username or parsed.password:
        raise ValueError(f"{field_name} must not contain URL credentials")
    return candidate


def _normalize_uuid(value: Any, *, field_name: str) -> str:
    candidate = str(value or "").strip()
    try:
        return str(UUID(candidate))
    except (ValueError, AttributeError) as error:
        raise ValueError(f"{field_name} must be a UUID") from error


def _normalize_amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValueError("amount must be a decimal number") from error
    if not amount.is_finite() or amount <= 0:
        raise ValueError("amount must be greater than zero")
    exponent = -amount.as_tuple().exponent
    if exponent > 2:
        raise ValueError("amount must have at most 2 decimal places")
    return amount.quantize(Decimal("0.01"))


def _amount_for_json(amount: Decimal) -> int | float:
    if amount == amount.to_integral_value():
        return int(amount)
    return float(amount)


def _normalize_currency(value: Any) -> str:
    currency = str(value or "").strip().upper()
    if not _SAFE_CURRENCY.fullmatch(currency):
        raise ValueError("currency must be 3-8 uppercase ASCII letters")
    return currency


def _normalize_status(value: Any) -> str:
    status = str(value or "").strip().upper()
    if not status or len(status) > 32:
        raise PlategaProtocolError("Platega response contains invalid status")
    return status


def _optional_text(value: Any, *, max_length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:max_length]


def _metadata(
    *,
    user_id: str | int,
    username: str | None = None,
    client_ip: str | None = None,
) -> dict[str, str]:
    normalized_user_id = str(user_id or "").strip()
    if not normalized_user_id or len(normalized_user_id) > 128:
        raise ValueError("user_id is required and must be at most 128 characters")

    result = {"userId": normalized_user_id}

    normalized_username = str(username or "").strip()
    if normalized_username:
        result["userName"] = normalized_username[:128]

    normalized_ip = str(client_ip or "").strip()
    if normalized_ip:
        try:
            result["clientIp"] = str(ipaddress.ip_address(normalized_ip))
        except ValueError as error:
            raise ValueError("client_ip must be a valid IP address") from error

    return result


def _build_create_payload(
    *,
    amount: Any,
    currency: str,
    description: str,
    return_url: str,
    failed_url: str,
    payload: str,
    user_id: str | int,
    username: str | None = None,
    client_ip: str | None = None,
) -> dict[str, Any]:
    normalized_amount = _normalize_amount(amount)
    normalized_currency = _normalize_currency(currency)
    normalized_description = str(description or "").strip()
    normalized_payload = str(payload or "").strip()

    if not normalized_description or len(normalized_description) > 200:
        raise ValueError("description is required and must be at most 200 characters")
    if not normalized_payload or len(normalized_payload) > 500:
        raise ValueError("payload is required and must be at most 500 characters")

    return {
        "paymentDetails": {
            "amount": _amount_for_json(normalized_amount),
            "currency": normalized_currency,
        },
        "description": normalized_description,
        "return": _validate_https_url(return_url, field_name="return_url"),
        "failedUrl": _validate_https_url(failed_url, field_name="failed_url"),
        "payload": normalized_payload,
        "metadata": _metadata(
            user_id=user_id,
            username=username,
            client_ip=client_ip,
        ),
    }


class PlategaClient:
    """Minimal async client for Platega payment creation and status reads."""

    def __init__(
        self,
        config: PlategaConfig,
        *,
        session: aiohttp.ClientSession | None = None,
    ):
        self._config = config
        self._session = session
        self._owns_session = session is None

    @classmethod
    def from_env(
        cls,
        *,
        session: aiohttp.ClientSession | None = None,
    ) -> "PlategaClient":
        return cls(PlategaConfig.from_env(), session=session)

    @property
    def merchant_id(self) -> str:
        return self._config.merchant_id

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-MerchantId": self._config.merchant_id,
            "X-Secret": self._config.secret,
        }

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=_REQUEST_TIMEOUT)
            self._owns_session = True
        return self._session

    async def close(self) -> None:
        if self._owns_session and self._session is not None and not self._session.closed:
            await self._session.close()

    async def __aenter__(self) -> "PlategaClient":
        await self._get_session()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        session = await self._get_session()
        url = f"{self._config.base_url.rstrip('/')}{path}"

        try:
            async with session.request(
                method,
                url,
                headers=self._headers(),
                json=dict(json_body) if json_body is not None else None,
                allow_redirects=False,
            ) as response:
                if not 200 <= response.status < 300:
                    await response.read()
                    raise PlategaRequestError(
                        f"Platega API returned HTTP {response.status}",
                        http_status=response.status,
                    )
                try:
                    data = await response.json(content_type=None)
                except (json.JSONDecodeError, aiohttp.ContentTypeError, UnicodeError) as error:
                    raise PlategaProtocolError(
                        "Platega API returned invalid JSON"
                    ) from error
        except asyncio.TimeoutError as error:
            raise PlategaRequestError("Platega API request timed out") from error
        except PlategaError:
            raise
        except aiohttp.ClientError as error:
            raise PlategaRequestError("Platega API network request failed") from error

        if not isinstance(data, dict):
            raise PlategaProtocolError("Platega API response must be a JSON object")
        return data

    async def create_payment(
        self,
        *,
        amount: Any,
        currency: str,
        description: str,
        return_url: str,
        failed_url: str,
        payload: str,
        user_id: str | int,
        username: str | None = None,
        client_ip: str | None = None,
    ) -> PlategaPaymentLink:
        """Create one payment link.

        IMPORTANT: this method intentionally performs exactly one POST attempt.
        A timeout after provider-side creation is ambiguous; callers must not
        blindly retry and create a second chargeable transaction.
        """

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
        data = await self._request_json(
            "POST",
            PLATEGA_CREATE_PATH,
            json_body=body,
        )

        try:
            transaction_id = _normalize_uuid(
                data.get("transactionId"),
                field_name="transactionId",
            )
            payment_url = _validate_https_url(
                data.get("url"),
                field_name="Platega payment URL",
            )
        except ValueError as error:
            raise PlategaProtocolError(
                "Platega create response contains invalid transaction data"
            ) from error
        status = _normalize_status(data.get("status"))

        rate_raw = data.get("rate")
        rate = None
        if rate_raw not in (None, ""):
            try:
                rate = Decimal(str(rate_raw))
            except (InvalidOperation, ValueError, TypeError) as error:
                raise PlategaProtocolError("Platega response contains invalid rate") from error

        return PlategaPaymentLink(
            transaction_id=transaction_id,
            status=status,
            url=payment_url,
            expires_in=_optional_text(data.get("expiresIn"), max_length=64),
            rate=rate,
        )

    async def get_transaction(self, transaction_id: str) -> PlategaTransaction:
        try:
            normalized_id = _normalize_uuid(
                transaction_id,
                field_name="transaction_id",
            )
        except ValueError as error:
            raise PlategaProtocolError("Invalid Platega transaction id") from error

        data = await self._request_json(
            "GET",
            f"{PLATEGA_STATUS_PATH_PREFIX}{normalized_id}",
        )

        try:
            response_id = _normalize_uuid(
                data.get("id"),
                field_name="id",
            )
        except ValueError as error:
            raise PlategaProtocolError(
                "Platega transaction response contains invalid id"
            ) from error
        if response_id != normalized_id:
            raise PlategaProtocolError(
                "Platega transaction id does not match the requested transaction"
            )

        payment_details = data.get("paymentDetails")
        if not isinstance(payment_details, dict):
            raise PlategaProtocolError(
                "Platega transaction response is missing paymentDetails"
            )

        try:
            amount = _normalize_amount(payment_details.get("amount"))
            currency = _normalize_currency(payment_details.get("currency"))
        except ValueError as error:
            raise PlategaProtocolError(
                "Platega transaction response contains invalid payment details"
            ) from error

        return PlategaTransaction(
            transaction_id=response_id,
            status=_normalize_status(data.get("status")),
            amount=amount,
            currency=currency,
            payment_method=data.get("paymentMethod"),
            payload=_optional_text(data.get("payload"), max_length=500),
            description=_optional_text(data.get("description"), max_length=500),
        )
