"""Stage P2.8B — trusted seller approval -> first-product handoff.

The legacy /notify-seller endpoint remains the public route used by the embedded
Control Plane. This middleware intercepts only the approved notification for an
active seller that still has zero products. It adds Telegram-native Web App
actions without changing seller/moderation authority or writing to Supabase.

The URL carries navigation intent only. Seller identity and product-write
authority remain resolved by the existing Telegram initData/backend boundary.
"""

from __future__ import annotations

import re

import aiohttp
from aiohttp import web


NOTIFY_PATH = "/notify-seller"
FIRST_PRODUCT_URL = "https://sella-chi.vercel.app/admin.html?action=first-product"
STOREFRONT_URL = "https://sella-chi.vercel.app"
_INSTALLED_KEY = "dz_seller_approval_handoff_installed"
_TELEGRAM_ID_RE = re.compile(r"^\d{1,20}$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,119}$")


def install(
    app: web.Application,
    *,
    api_module,
    supabase,
    parse_and_verify_init_data,
    admin_chat_id,
    check_rate_limit,
    rate_limit_response,
) -> None:
    """Install once before aiohttp freezes the middleware chain."""
    if app.get(_INSTALLED_KEY):
        return

    bot_token = str(getattr(api_module, "BOT_TOKEN", "") or "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required for seller approval handoff")

    @web.middleware
    async def seller_approval_handoff_middleware(request, handler):
        if request.method != "POST" or request.path != NOTIFY_PATH:
            return await handler(request)

        try:
            data = await request.json()
        except Exception:
            return await handler(request)

        if (
            not isinstance(data, dict)
            or str(data.get("type") or "").strip().lower() != "approved"
        ):
            return await handler(request)

        caller_telegram_id, auth_error = parse_and_verify_init_data(
            str(data.get("init_data") or "")
        )
        if auth_error or str(caller_telegram_id) != str(admin_chat_id):
            return web.json_response(
                {"ok": False, "error": "Forbidden"},
                status=403,
            )

        if check_rate_limit(
            f"seller-approval-handoff:{caller_telegram_id}",
            max_calls=10,
            window=60,
        ):
            return rate_limit_response()

        target_telegram_id = str(data.get("telegram_id") or "").strip()
        if not _TELEGRAM_ID_RE.fullmatch(target_telegram_id):
            return web.json_response(
                {"ok": False, "error": "Invalid seller"},
                status=400,
            )

        try:
            seller_result = (
                supabase.table("sellers")
                .select("id,slug,shop_name,status,active")
                .eq("telegram_id", target_telegram_id)
                .limit(1)
                .execute()
            )
            seller = seller_result.data[0] if seller_result.data else None
            if (
                not isinstance(seller, dict)
                or seller.get("active") is not True
                or str(seller.get("status") or "").strip().lower() != "active"
            ):
                return web.json_response(
                    {"ok": False, "error": "Seller is not active"},
                    status=409,
                )

            product_result = (
                supabase.table("products")
                .select("id")
                .eq("seller_id", seller.get("id"))
                .limit(1)
                .execute()
            )
            if product_result.data:
                # Existing sellers/unblocks keep the established legacy
                # notification instead of receiving a misleading first-product CTA.
                return await handler(request)
        except Exception as error:
            print(
                "[seller_approval_handoff] eligibility lookup failed "
                f"error_type={type(error).__name__}",
                flush=True,
            )
            return web.json_response(
                {"ok": False, "error": "Seller notification unavailable"},
                status=503,
            )

        slug = str(seller.get("slug") or "").strip().lower()
        shop_url = (
            f"{STOREFRONT_URL}?shop={slug}"
            if _SLUG_RE.fullmatch(slug)
            else STOREFRONT_URL
        )

        payload = {
            "chat_id": target_telegram_id,
            "text": (
                "🎉 Ваш магазин одобрен!\n\n"
                "Магазин готов к запуску. Добавьте первый товар — "
                "после публикации он появится в витрине DZ.\n\n"
                "Кнопка ниже откроет форму товара прямо в Telegram."
            ),
            "disable_web_page_preview": True,
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {
                            "text": "Добавить первый товар",
                            "web_app": {"url": FIRST_PRODUCT_URL},
                        }
                    ],
                    [
                        {
                            "text": "Открыть магазин",
                            "web_app": {"url": shop_url},
                        }
                    ],
                ]
            },
        }

        timeout = aiohttp.ClientTimeout(total=8)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    f"https://api.telegram.org/bot{bot_token}/sendMessage",
                    json=payload,
                ) as response:
                    try:
                        telegram_result = await response.json(content_type=None)
                    except Exception:
                        telegram_result = {}
                    if response.status != 200 or telegram_result.get("ok") is not True:
                        print(
                            "[seller_approval_handoff] Telegram send failed "
                            f"status={response.status}",
                            flush=True,
                        )
                        return web.json_response(
                            {"ok": False, "error": "Seller notification failed"},
                            status=502,
                        )
        except Exception as error:
            print(
                "[seller_approval_handoff] Telegram send failed "
                f"error_type={type(error).__name__}",
                flush=True,
            )
            return web.json_response(
                {"ok": False, "error": "Seller notification failed"},
                status=502,
            )

        return web.json_response(
            {
                "ok": True,
                "handoff": "first-product",
                "api_version": getattr(api_module, "API_VERSION", ""),
            }
        )

    app.middlewares.append(seller_approval_handoff_middleware)
    app[_INSTALLED_KEY] = True
