"""NEVO unified Seller Workspace backend helpers.

Stage 16.2 keeps seller ownership authoritative on the backend. The browser may
send a seller_id only as a routing hint; Telegram initData is verified and the
owned seller is resolved server-side before any data is returned.
"""

from __future__ import annotations

from aiohttp import web

import api


SELLER_WORKSPACE_VERSION = "16.2.0"


def _response(payload: dict, *, status: int = 200) -> web.Response:
    return web.json_response(
        {
            **payload,
            "api_version": api.API_VERSION,
            "seller_workspace_version": SELLER_WORKSPACE_VERSION,
        },
        status=status,
    )


def _bounded_int(value, *, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(parsed, maximum))


async def seller_products(request: web.Request) -> web.Response:
    """Return every product owned by the Telegram-authenticated seller.

    Unlike /public-catalog this endpoint intentionally includes inactive own
    products, because the Seller Workspace must be able to manage drafts and
    temporarily hidden inventory without exposing them to buyers.
    """
    try:
        data = await request.json()
        telegram_id, auth_error = api.parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error:
            return _response({"ok": False, "error": "Auth required"}, status=403)

        if api.check_rate_limit(
            f"seller-products:{telegram_id}",
            max_calls=60,
            window=60,
        ):
            retry_after = max(1, int(api._RATE_LIMIT_RETRY_AFTER.get()))
            response = _response(
                {
                    "ok": False,
                    "error": "Too many requests",
                    "retry_after": retry_after,
                },
                status=429,
            )
            response.headers["Retry-After"] = str(retry_after)
            return response

        seller, _ = api.resolve_seller_for_user(
            telegram_id,
            data.get("seller_id"),
        )
        if not seller:
            return _response({"ok": False, "error": "Seller not found"}, status=403)

        limit = _bounded_int(data.get("limit"), default=100, minimum=1, maximum=200)
        offset = _bounded_int(data.get("offset"), default=0, minimum=0, maximum=10000)

        result = (
            api.supabase.table("products")
            .select("*")
            .eq("seller_id", seller["id"])
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        rows = result.data or []

        return _response(
            {
                "ok": True,
                "seller_id": str(seller["id"]),
                "products": rows,
                "pagination": {
                    "limit": limit,
                    "offset": offset,
                    "has_more": len(rows) == limit,
                },
            }
        )
    except Exception as error:
        print(f"[seller_workspace] seller-products failed: {error}", flush=True)
        return _response({"ok": False, "error": "Internal error"}, status=500)


def register_seller_workspace(app: web.Application) -> None:
    """Register Stage 16.2 routes before aiohttp freezes the router."""
    # The unified api.py now owns this route and returns the exact SKU matrix.
    # Keep this compatibility module idempotent so api_server.py can import it
    # across rolling deployments without aiohttp rejecting a duplicate method.
    for route in app.router.routes():
        resource = getattr(route, "resource", None)
        if (
            route.method == "POST"
            and getattr(resource, "canonical", None) == "/seller-products"
        ):
            return
    app.router.add_post("/seller-products", seller_products)
    app.router.add_route("OPTIONS", "/seller-products", lambda _request: web.Response())
