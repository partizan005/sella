"""FastAPI HTTP policy matching the proven DZ aiohttp boundary.

This module owns only framework-facing request policy during migration:
request correlation, CORS, generic body limits, Telegram-only public access,
legacy subscription tombstones and share-link redirects. Business logic remains
outside the middleware.
"""

from __future__ import annotations

import ipaddress
import os
import re
import time
import urllib.parse
from collections import OrderedDict

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, RedirectResponse, Response

from bot.observability import (
    REQUEST_ID_HEADER,
    capture_exception,
    log_event,
    normalize_request_id,
    sanitize_path,
)

from bot.dz_brand import dz_mini_app_url
from bot.dz_preview_gate import is_allowed_dz_preview_origin
from bot.fastapi_observability import (
    bind_request_context,
    reset_request_context,
)
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_security import parse_and_verify_init_data


DEFAULT_ORIGIN = "https://sella-chi.vercel.app"
ALLOWED_ORIGINS = frozenset({
    DEFAULT_ORIGIN,
    "https://web.telegram.org",
    "null",
})
ALLOWED_METHODS = "GET, POST, OPTIONS"
ALLOWED_HEADERS = (
    "Content-Type, X-Telegram-Init-Data, X-Seller-Id, X-Media-Kind"
)
TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({
    "/public-catalog",
    "/public/home",
    "/public/product-media",
})
LEGACY_SUBSCRIPTION_PATHS = frozenset({
    "/subscription-invoice",
    "/subscription-status",
    "/subscription-renewal",
})
LARGE_REQUEST_BODY_PATHS = frozenset({
    "/media/upload",
    "/control/media/upload",
})
SELLER_BOT_URL = "https://t.me/dz_seller_bot"
DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024
PREAUTH_BODY_REQUESTS_PER_MINUTE = 300
LOCAL_RATE_LIMIT_MAX_BUCKETS = 10_000

_QUIET_PATHS = frozenset({
    "/health/live",
    "/health/ready",
    "/telegram/dz-seller/webhook",
})


def _parse_ip_literal(value):
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.startswith("[") and "]" in raw:
        raw = raw[1:raw.index("]")]
    try:
        return ipaddress.ip_address(raw)
    except ValueError:
        if raw.count(":") == 1 and "." in raw:
            try:
                return ipaddress.ip_address(raw.rsplit(":", 1)[0])
            except ValueError:
                return None
        return None


def _parse_trusted_proxy_networks():
    defaults = [
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    ]
    raw = os.getenv("TRUSTED_PROXY_CIDRS", "").strip()
    values = defaults + [item.strip() for item in raw.split(",") if item.strip()]
    networks = []
    for value in values:
        try:
            networks.append(ipaddress.ip_network(value, strict=False))
        except ValueError:
            log_event(
                "proxy.config_ignored",
                level="warning",
                reason_code="invalid_trusted_proxy_cidr",
            )
    return tuple(networks)


TRUSTED_PROXY_NETWORKS = _parse_trusted_proxy_networks()


def _is_trusted_proxy(address) -> bool:
    return bool(address) and any(
        address in network for network in TRUSTED_PROXY_NETWORKS
    )


def client_ip(request: Request) -> str:
    peer = _parse_ip_literal(
        request.client.host if request.client is not None else ""
    )
    if not peer:
        return "unknown"

    if not _is_trusted_proxy(peer):
        return peer.compressed

    forwarded = request.headers.get("X-Forwarded-For", "")
    chain = []
    for raw_part in forwarded.split(",")[:20]:
        parsed = _parse_ip_literal(raw_part)
        if parsed:
            chain.append(parsed)
    if not chain:
        real_ip = _parse_ip_literal(request.headers.get("X-Real-IP", ""))
        if real_ip:
            chain.append(real_ip)
    chain.append(peer)

    for address in reversed(chain):
        if not _is_trusted_proxy(address):
            return address.compressed
    return chain[0].compressed if chain else peer.compressed


class _LocalBodyRateLimiter:
    def __init__(self) -> None:
        self._buckets: OrderedDict[str, list[float]] = OrderedDict()

    def exceeded(self, key: str, *, max_calls: int, window: int) -> bool:
        now = time.time()
        bucket = [
            stamp
            for stamp in self._buckets.get(key, ())
            if now - stamp < window
        ]
        self._buckets[key] = bucket
        self._buckets.move_to_end(key)
        while len(self._buckets) > LOCAL_RATE_LIMIT_MAX_BUCKETS:
            self._buckets.popitem(last=False)
        if len(bucket) >= max_calls:
            return True
        bucket.append(now)
        return False


_BODY_RATE_LIMITER = _LocalBodyRateLimiter()


def _share_redirect_start_param(path: str):
    raw = str(path or "")
    product_prefix = "/share/product/"
    shop_prefix = "/share/shop/"

    if raw.startswith(product_prefix):
        value = urllib.parse.unquote(raw[len(product_prefix):]).strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{1,120}", value):
            return f"product_{value}"
        return ""

    if raw.startswith(shop_prefix):
        value = urllib.parse.unquote(raw[len(shop_prefix):]).strip().lower()
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", value):
            return f"shop_{value}"
        return ""

    return None


def _legacy_subscription_response() -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": (
                "Тарифы, оплата и статус подписки продавца перенесены "
                "в @dz_seller_bot. Каждый период оформляется заново "
                "через доступный способ оплаты без автопродления."
            ),
            "code": "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER",
            "seller_bot_url": SELLER_BOT_URL,
            "recurring": False,
            "api_version": API_VERSION,
        },
        status_code=410,
    )


def _telegram_only_response() -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": "Open DZ inside Telegram",
            "code": "TELEGRAM_ONLY",
            "api_version": API_VERSION,
        },
        status_code=403,
    )


def _length_required_response() -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": "Content-Length required",
            "code": "LENGTH_REQUIRED",
            "api_version": API_VERSION,
        },
        status_code=411,
    )


def _body_too_large_response() -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": "Request is too large",
            "code": "REQUEST_TOO_LARGE",
            "api_version": API_VERSION,
        },
        status_code=413,
    )


def _body_rate_limit_response() -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": "Слишком много запросов. Повторите немного позже.",
            "code": "RATE_LIMITED",
            "retry_after": 60,
            "api_version": API_VERSION,
        },
        status_code=429,
        headers={"Retry-After": "60"},
    )


def _cors_origin(request: Request) -> str | None:
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        return origin
    if is_allowed_dz_preview_origin(origin):
        return origin
    return None


def _apply_common_headers(
    response: Response,
    *,
    request_id: str,
    allowed_origin: str | None,
) -> Response:
    if allowed_origin is not None:
        response.headers["Access-Control-Allow-Origin"] = allowed_origin
    elif "Access-Control-Allow-Origin" in response.headers:
        del response.headers["Access-Control-Allow-Origin"]

    response.headers["Access-Control-Allow-Methods"] = ALLOWED_METHODS
    response.headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
    response.headers[REQUEST_ID_HEADER] = request_id

    vary = {
        value.strip()
        for value in response.headers.get("Vary", "").split(",")
        if value.strip()
    }
    vary.add("Origin")
    response.headers["Vary"] = ", ".join(sorted(vary))
    return response


class DZFastAPIHTTPPolicyMiddleware(BaseHTTPMiddleware):
    """Match the security and transport policy of the current aiohttp runtime."""

    async def dispatch(self, request: Request, call_next):
        external_id = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = normalize_request_id(external_id)
        request.state.request_id = request_id
        request_context_token = bind_request_context(request_id)
        started_at = time.monotonic()
        path = sanitize_path(request.url.path)
        allowed_origin = _cors_origin(request)
        status = 500

        try:
            if request.method == "OPTIONS":
                response = Response(status_code=200)
            elif request.url.path in LEGACY_SUBSCRIPTION_PATHS:
                log_event(
                    "legacy_subscription_api.blocked",
                    level="warning",
                    component="telegram_stars",
                    path=request.url.path,
                    request_id=request_id,
                )
                response = _legacy_subscription_response()
            else:
                share_start_param = _share_redirect_start_param(request.url.path)
                if share_start_param is not None:
                    response = RedirectResponse(
                        url=dz_mini_app_url(share_start_param),
                        status_code=302,
                    )
                else:
                    if request.url.path in TELEGRAM_ONLY_PUBLIC_PATHS:
                        telegram_id, auth_error = parse_and_verify_init_data(
                            request.headers.get(
                                "X-Telegram-Init-Data",
                                "",
                            )
                        )
                        if auth_error or not telegram_id:
                            response = _telegram_only_response()
                            status = response.status_code
                            return _apply_common_headers(
                                response,
                                request_id=request_id,
                                allowed_origin=allowed_origin,
                            )
                        request.state.dz_telegram_id = str(telegram_id)

                    if (
                        request.method in {"POST", "PUT", "PATCH", "DELETE"}
                        and request.url.path not in LARGE_REQUEST_BODY_PATHS
                    ):
                        raw_length = request.headers.get("Content-Length")
                        if raw_length is None:
                            response = _length_required_response()
                            status = response.status_code
                            return _apply_common_headers(
                                response,
                                request_id=request_id,
                                allowed_origin=allowed_origin,
                            )
                        try:
                            content_length = int(raw_length)
                        except (TypeError, ValueError):
                            content_length = -1
                        if (
                            content_length < 0
                            or content_length > DEFAULT_REQUEST_BODY_MAX_BYTES
                        ):
                            response = _body_too_large_response()
                            status = response.status_code
                            return _apply_common_headers(
                                response,
                                request_id=request_id,
                                allowed_origin=allowed_origin,
                            )
                        if _BODY_RATE_LIMITER.exceeded(
                            f"preauth-body:{client_ip(request)}",
                            max_calls=PREAUTH_BODY_REQUESTS_PER_MINUTE,
                            window=60,
                        ):
                            response = _body_rate_limit_response()
                            status = response.status_code
                            return _apply_common_headers(
                                response,
                                request_id=request_id,
                                allowed_origin=allowed_origin,
                            )

                    response = await call_next(request)

            status = int(response.status_code)
            return _apply_common_headers(
                response,
                request_id=request_id,
                allowed_origin=allowed_origin,
            )
        except Exception as error:
            capture_exception(
                error,
                event="http.request.unhandled_exception",
                method=request.method,
                path=path,
                status=500,
                request_id=request_id,
            )
            log_event(
                "http.request.failed",
                level="error",
                method=request.method,
                path=path,
                status=500,
                error_type=type(error).__name__,
                request_id=request_id,
            )
            response = JSONResponse(
                {
                    "ok": False,
                    "code": "INTERNAL_ERROR",
                    "request_id": request_id,
                },
                status_code=500,
            )
            status = 500
            return _apply_common_headers(
                response,
                request_id=request_id,
                allowed_origin=allowed_origin,
            )
        finally:
            duration_ms = round((time.monotonic() - started_at) * 1000, 1)
            if path not in _QUIET_PATHS or status >= 400 or duration_ms >= 2000:
                log_event(
                    "http.request.completed",
                    level=(
                        "error"
                        if status >= 500
                        else "warning"
                        if status >= 400
                        else "info"
                    ),
                    method=request.method,
                    path=path,
                    status=status,
                    duration_ms=duration_ms,
                    source="external" if external_id == request_id else "generated",
                    request_id=request_id,
                )
            reset_request_context(request_context_token)
