"""DZ P2.12A — privacy-safe buyer merchandising.

This module adds a read-only public ranking endpoint and a narrow compatibility
boundary for the `share` product event that the browser already emits but the
legacy handler does not currently accept.

No buyer identity, raw event count, seller authority, or payment state is
serialized to the browser. Ranking is presentation-only; the trusted
/public-catalog response remains product and inventory authority.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import re
import time

from aiohttp import web


MERCHANDISING_ROUTE = "/public/merchandising"
MERCHANDISING_VERSION = "P2.12A.0"
EVENT_WINDOW_DAYS = 30
ORDER_WINDOW_DAYS = 90
CACHE_SECONDS = 120
PAGE_SIZE = 1000
MAX_EVENT_ROWS = 20_000
MAX_ORDER_ROWS = 5_000
MAX_RANKED_PRODUCTS = 16

EVENT_WEIGHTS = {
    "view": 1.0,
    "favorite": 4.0,
    "cart": 6.0,
    "share": 3.0,
}

_CACHE = {
    "expires_at": 0.0,
    "payload": None,
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _product_id(value) -> str:
    candidate = str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", candidate):
        return ""
    return candidate


def _completed_order_status(value) -> bool:
    normalized = str(value or "").strip().lower()
    return any(token in normalized for token in (
        "выполн",
        "заверш",
        "completed",
        "done",
        "delivered",
    ))


def _paged_rows(query_factory, *, max_rows: int) -> list[dict]:
    rows: list[dict] = []
    start = 0
    while start < max_rows:
        end = min(start + PAGE_SIZE - 1, max_rows - 1)
        response = query_factory().range(start, end).execute()
        page = [row for row in (response.data or []) if isinstance(row, dict)]
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return rows[:max_rows]


def _recent_event_rows(supabase, now: datetime) -> list[dict]:
    cutoff = (now - timedelta(days=EVENT_WINDOW_DAYS)).isoformat()
    return _paged_rows(
        lambda: (
            supabase.table("product_events")
            .select("product_id,event_type,telegram_id,created_at")
            .gte("created_at", cutoff)
            .order("created_at", desc=True)
        ),
        max_rows=MAX_EVENT_ROWS,
    )


def _recent_completed_orders(supabase, now: datetime) -> list[dict]:
    cutoff = (now - timedelta(days=ORDER_WINDOW_DAYS)).isoformat()
    rows = _paged_rows(
        lambda: (
            supabase.table("orders")
            .select("id,items,status,created_at")
            .gte("created_at", cutoff)
            .order("created_at", desc=True)
        ),
        max_rows=MAX_ORDER_ROWS,
    )
    return [row for row in rows if _completed_order_status(row.get("status"))]


def _score_products(event_rows: list[dict], order_rows: list[dict], now: datetime) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    signal_types: dict[str, set[str]] = defaultdict(set)

    # A buyer can contribute only once per product/event/window bucket. This
    # prevents repeated taps from becoming unlimited ranking authority while
    # still allowing genuinely recent activity to outweigh older activity.
    seen_event_signals: set[tuple[str, str, str, str]] = set()
    for row in event_rows:
        product_id = _product_id(row.get("product_id"))
        event_type = str(row.get("event_type") or "").strip().lower()
        telegram_id = str(row.get("telegram_id") or "").strip()
        created_at = _parse_datetime(row.get("created_at"))
        if (
            not product_id
            or event_type not in EVENT_WEIGHTS
            or not telegram_id
            or created_at is None
        ):
            continue

        age = now - created_at
        if age < timedelta(0) or age > timedelta(days=EVENT_WINDOW_DAYS):
            continue
        bucket = "7d" if age <= timedelta(days=7) else "30d"
        uniqueness_key = (product_id, event_type, telegram_id, bucket)
        if uniqueness_key in seen_event_signals:
            continue
        seen_event_signals.add(uniqueness_key)

        recency = 1.0 if bucket == "7d" else 0.35
        scores[product_id] += EVENT_WEIGHTS[event_type] * recency
        signal_types[product_id].add(event_type)

    # Completed orders are the strongest intent signal. Each order contributes
    # at most once per product regardless of quantity to avoid large baskets
    # overwhelming discovery.
    for row in order_rows:
        created_at = _parse_datetime(row.get("created_at"))
        if created_at is None:
            continue
        age = now - created_at
        if age < timedelta(0) or age > timedelta(days=ORDER_WINDOW_DAYS):
            continue
        order_weight = 12.0 if age <= timedelta(days=30) else 4.0
        items = row.get("items") if isinstance(row.get("items"), list) else []
        seen_in_order: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            product_id = _product_id(item.get("product_id") or item.get("id"))
            if not product_id or product_id in seen_in_order:
                continue
            seen_in_order.add(product_id)
            scores[product_id] += order_weight
            signal_types[product_id].add("order")

    candidates = []
    for product_id, score in scores.items():
        signals = signal_types.get(product_id, set())
        # Avoid promoting a product from one weak isolated view. Any stronger
        # signal, two signal types, or several unique recent views is enough.
        if score < 2.0:
            continue
        if signals == {"view"} and score < 3.0:
            continue
        candidates.append((product_id, score, len(signals)))

    candidates.sort(key=lambda item: (-item[1], -item[2], item[0]))
    return [item[0] for item in candidates[:MAX_RANKED_PRODUCTS]]


def _build_payload(supabase) -> dict:
    now = _utc_now()
    try:
        event_rows = _recent_event_rows(supabase, now)
    except Exception as error:
        print(f"[buyer_merchandising] events unavailable: {type(error).__name__}", flush=True)
        event_rows = []

    try:
        order_rows = _recent_completed_orders(supabase, now)
    except Exception as error:
        print(f"[buyer_merchandising] orders unavailable: {type(error).__name__}", flush=True)
        order_rows = []

    return {
        "ok": True,
        "trending_product_ids": _score_products(event_rows, order_rows, now),
        "ranking": "unique-engagement+completed-orders+recency-v1",
        "generated_at": now.isoformat(),
        "window_days": EVENT_WINDOW_DAYS,
        "read_only": True,
        "merchandising_version": MERCHANDISING_VERSION,
    }


def _cached_payload(supabase) -> dict:
    now = time.monotonic()
    payload = _CACHE.get("payload")
    if payload is not None and now < float(_CACHE.get("expires_at") or 0):
        return payload
    payload = _build_payload(supabase)
    _CACHE["payload"] = payload
    _CACHE["expires_at"] = now + CACHE_SECONDS
    return payload


def _invalidate_cache() -> None:
    _CACHE["payload"] = None
    _CACHE["expires_at"] = 0.0


def register_buyer_merchandising(
    app: web.Application,
    *,
    supabase,
    check_rate_limit,
    rate_limit_response,
    api_version: str,
) -> None:
    async def public_merchandising(request: web.Request) -> web.Response:
        # Telegram-only middleware verifies this route first. Use the verified
        # request identity only for rate limiting; never serialize it.
        subject = str(request.get("nevo_telegram_id") or "anonymous").strip()
        if check_rate_limit(
            f"buyer-merchandising:{subject}",
            max_calls=60,
            window=60,
        ):
            return rate_limit_response()
        try:
            return web.json_response({
                **_cached_payload(supabase),
                "api_version": api_version,
            })
        except Exception as error:
            print(f"[buyer_merchandising] error: {type(error).__name__}", flush=True)
            return web.json_response(
                {
                    "ok": False,
                    "error": "Merchandising temporarily unavailable",
                    "api_version": api_version,
                },
                status=503,
            )

    app.router.add_get(MERCHANDISING_ROUTE, public_merchandising)
    app.router.add_route("OPTIONS", MERCHANDISING_ROUTE, lambda request: web.Response())


def build_share_event_compatibility_middleware(
    *,
    supabase,
    parse_and_verify_init_data,
    check_rate_limit,
    rate_limit_response,
    api_version: str,
):
    """Accept only the missing `share` event; legacy events fall through."""

    @web.middleware
    async def share_event_middleware(request: web.Request, handler):
        if request.method != "POST" or request.path != "/track-event":
            return await handler(request)

        try:
            data = await request.json()
        except Exception:
            return await handler(request)

        if str(data.get("event_type") or "").strip().lower() != "share":
            return await handler(request)

        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return web.json_response({"ok": False, "error": "Auth required"}, status=403)

        product_id = _product_id(data.get("product_id"))
        if not product_id:
            return web.json_response({"ok": False, "error": "Invalid product"}, status=400)

        if check_rate_limit(
            f"event-user:{telegram_id}",
            max_calls=120,
            window=60,
        ):
            return rate_limit_response()

        # Sharing is a strong signal, so one user contributes at most once per
        # product every five minutes at ingestion time. Ranking also dedupes by
        # user/window, providing a second anti-gaming boundary.
        if check_rate_limit(
            f"event:{telegram_id}:{product_id}:share",
            max_calls=1,
            window=300,
        ):
            return web.json_response({"ok": True, "deduplicated": True})

        try:
            product_result = (
                supabase.table("products")
                .select("id")
                .eq("id", product_id)
                .limit(1)
                .execute()
            )
            if not product_result.data:
                return web.json_response({"ok": False, "error": "Product not found"}, status=404)

            supabase.table("product_events").insert({
                "product_id": product_id,
                "event_type": "share",
                "telegram_id": str(telegram_id),
            }).execute()
            _invalidate_cache()
            return web.json_response({
                "ok": True,
                "api_version": api_version,
            })
        except Exception as error:
            print(f"[buyer_merchandising] share event failed: {type(error).__name__}", flush=True)
            return web.json_response({"ok": False, "error": "Event was not saved"}, status=500)

    return share_event_middleware
