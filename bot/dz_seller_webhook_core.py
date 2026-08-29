"""Framework-neutral DZ Seller webhook configuration and checkout wiring.

The Telegram transport differs between aiohttp and FastAPI, but bot identity,
webhook configuration, payment middleware installation order and readiness
semantics must stay identical.
"""

from __future__ import annotations

import os
import re
import urllib.parse
from dataclasses import dataclass
from typing import Any, Callable

from dz_seller_payment_checkout import (
    PaymentCheckoutConfigurationError,
    install_payment_checkout,
)
from dz_seller_payment_selector import install_payment_selector
from dz_seller_stars_checkout import install_stars_checkout
from observability import capture_exception, log_event


WEBHOOK_PATH = "/telegram/dz-seller/webhook"
WEBHOOK_ENABLED_ENV = "DZ_SELLER_WEBHOOK_ENABLED"
WEBHOOK_BASE_URL_ENV = "DZ_SELLER_WEBHOOK_BASE_URL"
WEBHOOK_SECRET_ENV = "DZ_SELLER_WEBHOOK_SECRET"
SELLER_TOKEN_ENV = "DZ_SELLER_BOT_TOKEN"
WEBHOOK_RETRY_SECONDS = (5, 10, 30, 60, 120, 300)
_SECRET_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,256}$")
_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


@dataclass(frozen=True)
class SellerRuntimeBundle:
    seller_runtime: Any
    stars_enabled: bool
    stars_status: str
    platega_enabled: bool
    platega_status: str


def webhook_enabled() -> bool:
    return os.getenv(WEBHOOK_ENABLED_ENV, "").strip().lower() in _TRUE_VALUES


def seller_token() -> str:
    return os.getenv(SELLER_TOKEN_ENV, "").strip()


def normalize_base_url(raw: str) -> str:
    value = str(raw or "").strip().rstrip("/")
    parsed = urllib.parse.urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("DZ Seller webhook base URL must be a clean HTTPS origin")
    normalized_path = parsed.path.rstrip("/")
    return urllib.parse.urlunparse(
        (parsed.scheme, parsed.netloc, normalized_path, "", "", "")
    )


def resolve_webhook_config() -> tuple[str, str]:
    secret = os.getenv(WEBHOOK_SECRET_ENV, "").strip()
    if not _SECRET_PATTERN.fullmatch(secret):
        raise ValueError(
            "DZ_SELLER_WEBHOOK_SECRET must be 16-256 chars using A-Z, a-z, 0-9, _ or -"
        )

    base_url = normalize_base_url(os.getenv(WEBHOOK_BASE_URL_ENV, ""))
    return f"{base_url}{WEBHOOK_PATH}", secret


def _default_runtime_loader() -> Any:
    import dz_seller_bot as seller_runtime

    return seller_runtime


def install_seller_runtime(
    *,
    runtime_loader: Callable[[], Any] = _default_runtime_loader,
) -> SellerRuntimeBundle:
    """Load the trusted seller runtime and install the one canonical payment stack."""

    seller_runtime = runtime_loader()

    # Register Platega before Stars. aiogram executes outer middlewares in
    # registration order, so server-owned dzs_provider_* callbacks are consumed
    # by Platega before the Stars compatibility fallback can see them.
    platega_enabled = False
    platega_status = "disabled"
    try:
        platega_enabled = bool(
            install_payment_checkout(seller_runtime=seller_runtime)
        )
        platega_status = "ready" if platega_enabled else "disabled"
    except PaymentCheckoutConfigurationError as error:
        platega_status = "config_invalid"
        log_event(
            "dz_seller.platega.checkout_config_invalid",
            level="error",
            error_type=type(error).__name__,
        )
    except Exception as error:
        platega_status = "error"
        log_event(
            "dz_seller.platega.checkout_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.platega.checkout_install_failed",
        )

    try:
        install_payment_selector(
            seller_runtime=seller_runtime,
            platega_enabled=platega_enabled,
        )
    except Exception as error:
        log_event(
            "dz_seller.payment.selector_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.payment.selector_install_failed",
        )
        # Fail closed: without the provider selector, do not advertise Platega.
        platega_enabled = False
        platega_status = "selector_error"

    try:
        stars_enabled = bool(
            install_stars_checkout(seller_runtime=seller_runtime)
        )
        stars_status = "ready" if stars_enabled else "disabled"
    except Exception as error:
        stars_enabled = False
        stars_status = "error"
        log_event(
            "dz_seller.stars.checkout_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.stars.checkout_install_failed",
        )

    return SellerRuntimeBundle(
        seller_runtime=seller_runtime,
        stars_enabled=stars_enabled,
        stars_status=stars_status,
        platega_enabled=platega_enabled,
        platega_status=platega_status,
    )
