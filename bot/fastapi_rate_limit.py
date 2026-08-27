"""Async-safe distributed rate limiting for the DZ FastAPI runtime.

PostgreSQL remains authoritative through ``nevo_consume_rate_limit``. The
synchronous Supabase SDK call is always executed in a worker thread. A bounded
in-process fallback preserves protection during a transient database outage.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Callable

from bot.fastapi_data import create_server_supabase_client, resolve_supabase_server_key


LOCAL_RATE_LIMIT_MAX_BUCKETS = 10_000


@dataclass(frozen=True)
class RateLimitDecision:
    limited: bool
    retry_after: int


def _rpc_json_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def _rate_limit_hash_secret() -> str:
    server_key, _ = resolve_supabase_server_key()
    return (
        os.getenv("RATE_LIMIT_HASH_SECRET", "").strip()
        or os.getenv("BOT_TOKEN", "").strip()
        or server_key
        or os.getenv("ADMIN_SECRET", "").strip()
        or "nevo-development-rate-limit-secret"
    )


def _normalize_key(key: str, max_calls: int, window: int, cost: int):
    normalized_key = str(key or "").strip()[:512] or "unknown:unknown"
    scope, separator, subject = normalized_key.partition(":")
    if not separator:
        scope, subject = "generic", normalized_key
    scope = re.sub(r"[^a-z0-9._-]+", "-", scope.lower()).strip("-")[:80] or "generic"
    subject = subject[:512] or "unknown"
    max_calls = max(1, min(int(max_calls), 100_000))
    window = max(1, min(int(window), 86_400))
    cost = max(1, min(int(cost), max_calls))
    return normalized_key, scope, subject, max_calls, window, cost


def _subject_hash(scope: str, subject: str) -> str:
    payload = f"{scope}:{subject}".encode("utf-8", errors="ignore")
    return hmac.new(
        _rate_limit_hash_secret().encode("utf-8", errors="ignore"),
        payload,
        hashlib.sha256,
    ).hexdigest()


class FastAPIRateLimiter:
    """Consume distributed limits without blocking the ASGI event loop."""

    def __init__(
        self,
        *,
        supabase_client: Any | None = None,
        client_factory: Callable[[], Any] = create_server_supabase_client,
    ) -> None:
        self._supabase_client = supabase_client
        self._client_factory = client_factory
        self._local: OrderedDict[str, list[float]] = OrderedDict()
        self._local_lock = asyncio.Lock()
        self._last_backend_warning = 0.0

    def _consume_distributed_sync(
        self,
        *,
        scope: str,
        subject: str,
        max_calls: int,
        window: int,
        cost: int,
    ) -> RateLimitDecision:
        # Production creates the client inside this worker thread so the
        # synchronous SDK session is never shared with the ASGI event loop.
        client = self._supabase_client or self._client_factory()
        response = client.rpc(
            "nevo_consume_rate_limit",
            {
                "p_scope": scope,
                "p_subject_hash": _subject_hash(scope, subject),
                "p_limit": max_calls,
                "p_window_seconds": window,
                "p_cost": cost,
            },
        ).execute()
        payload = _rpc_json_payload(response)
        if payload.get("ok") is not True or "allowed" not in payload:
            raise RuntimeError("Invalid rate-limit RPC response")
        retry_after = max(1, int(payload.get("retry_after") or window))
        return RateLimitDecision(
            limited=payload.get("allowed") is not True,
            retry_after=retry_after,
        )

    async def _consume_local(
        self,
        key: str,
        *,
        max_calls: int,
        window: int,
    ) -> RateLimitDecision:
        async with self._local_lock:
            now = time.time()
            bucket = [
                stamp
                for stamp in self._local.get(key, ())
                if now - stamp < window
            ]
            self._local[key] = bucket
            self._local.move_to_end(key)
            while len(self._local) > LOCAL_RATE_LIMIT_MAX_BUCKETS:
                self._local.popitem(last=False)
            if len(bucket) >= max_calls:
                return RateLimitDecision(True, max(1, int(window)))
            bucket.append(now)
            return RateLimitDecision(False, max(1, int(window)))

    async def check(
        self,
        key: str,
        *,
        max_calls: int = 10,
        window: int = 60,
        cost: int = 1,
    ) -> RateLimitDecision:
        normalized_key, scope, subject, max_calls, window, cost = _normalize_key(
            key, max_calls, window, cost
        )
        try:
            return await asyncio.to_thread(
                self._consume_distributed_sync,
                scope=scope,
                subject=subject,
                max_calls=max_calls,
                window=window,
                cost=cost,
            )
        except Exception as error:
            now = time.time()
            if now - self._last_backend_warning >= 60:
                self._last_backend_warning = now
                print(
                    "[fastapi_rate_limit] distributed backend unavailable; "
                    f"local fallback active: {type(error).__name__}",
                    flush=True,
                )
            return await self._consume_local(
                normalized_key,
                max_calls=max_calls,
                window=window,
            )
