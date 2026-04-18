from aiohttp import web
from aiohttp.web_middlewares import middleware
import os
import aiohttp
from supabase import create_client

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
ADMIN_CHAT_ID = "1459174454"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

@middleware
async def cors_middleware(request, handler):
    if request.method == 'OPTIONS':
        response = web.Response()
    else:
        response = await handler(request)
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response

from collections import defaultdict
import time
import hmac
import hashlib
import json
import urllib.parse

# Rate limiting
_rate_limit = defaultdict(list)

async def send_order(request):
    try:
        # Rate limiting — не более 5 запросов в минуту с одного IP
        ip = request.remote
        now = time.time()
        _rate_limit[ip] = [t for t in _rate_limit[ip] if now - t < 60]
        if len(_rate_limit[ip]) >= 5:
            return web.json_response({"ok": False, "error": "Too many requests"}, status=429)
        _rate_limit[ip].append(now)

        data = await request.json()
        # Проверка подписи Telegram initData
        init_data = data.get("init_data", "")
        if not init_data:
            return web.json_response({"ok": False, "error": "Missing Telegram signature"}, status=403)
        try:
            parsed = dict(urllib.parse.parse_qsl(init_data, strict_parsing=True))
            received_hash = parsed.pop("hash", "")
            data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
            secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
            expected_hash = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
            if received_hash != expected_hash:
                return web.json_response({"ok": False, "error": "Invalid Telegram signature"}, status=403)
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid Telegram signature"}, status=403)

        text = data.get("text", "")
        seller_ids = data.get("seller_ids", [])
        buyer_telegram_id = data.get("buyer_telegram_id", None)
        order_id = data.get("order_id", None)
        buyer_name = data.get("buyer_name", "")
        buyer_phone = data.get("buyer_phone", "")
        buyer_address = data.get("buyer_address", "")
        items = data.get("items", [])
        total = data.get("total", 0)

        # Валидация
        if not text or not isinstance(text, str) or len(text) > 4000:
            return web.json_response({"ok": False, "error": "Invalid text"}, status=400)
        if not seller_ids or not isinstance(seller_ids, list):
            return web.json_response({"ok": False, "error": "Invalid seller_ids"}, status=400)
        if len(seller_ids) > 10:
            return web.json_response({"ok": False, "error": "Too many sellers"}, status=400)
        if not buyer_name or not buyer_phone or not buyer_address:
            return web.json_response({"ok": False, "error": "Missing buyer info"}, status=400)
        if not order_id or not isinstance(order_id, str):
            return web.json_response({"ok": False, "error": "Invalid order_id"}, status=400)

        # Проверяем что продавцы реально существуют в базе
        from datetime import datetime, timezone
        valid_seller_id = None
        for sid in seller_ids:
            check = supabase.table("sellers").select("id, active, plan_expires_at").eq("id", sid).execute()
            if not check.data:
                return web.json_response({"ok": False, "error": "Invalid seller"}, status=400)
            seller = check.data[0]
            if not seller.get("active"):
                return web.json_response({"ok": False, "error": "Seller inactive"}, status=403)
            expires = seller.get("plan_expires_at")
            if expires:
                exp_dt = datetime.fromisoformat(expires.replace("Z", "+00:00"))
                if exp_dt < datetime.now(timezone.utc):
                    return web.json_response({"ok": False, "error": "Seller subscription expired"}, status=403)
            if valid_seller_id is None:
                valid_seller_id = sid

        # Сохраняем заказ в Supabase на бэкенде
        supabase.table("orders").insert({
            "id": order_id,
            "buyer_telegram_id": str(buyer_telegram_id) if buyer_telegram_id else None,
            "buyer_name": buyer_name,
            "buyer_phone": buyer_phone,
            "buyer_address": buyer_address,
            "items": items,
            "total": int(total),
            "status": "pending",
            "seller_id": valid_seller_id
        }).execute()

        async with aiohttp.ClientSession() as session:
            await session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": text}
            )
            for seller_id in seller_ids:
                result = supabase.table("sellers").select("telegram_id").eq("id", seller_id).execute()
                if result.data:
                    tg_id = result.data[0]["telegram_id"]
                    seller_keyboard = None
                    if order_id:
                        seller_keyboard = {
                            "inline_keyboard": [
                                [
                                    {"text": "📦 В сборке", "callback_data": f"order_status_{order_id}_assembly"},
                                    {"text": "🚚 Отправлен", "callback_data": f"order_status_{order_id}_shipped"}
                                ],
                                [
                                    {"text": "✔️ Выполнен", "callback_data": f"order_status_{order_id}_done"}
                                ]
                            ]
                        }
                    msg = {"chat_id": tg_id, "text": text}
                    if seller_keyboard:
                        msg["reply_markup"] = seller_keyboard
                    await session.post(
                        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                        json=msg
                    )

            # Уведомление покупателю
            if buyer_telegram_id:
                seller_tg_id = None
                shop_name = "Продавец"
                if seller_ids:
                    seller_info = supabase.table("sellers").select("telegram_id", "shop_name").eq("id", seller_ids[0]).execute()
                    if seller_info.data:
                        seller_tg_id = seller_info.data[0]["telegram_id"]
                        shop_name = seller_info.data[0]["shop_name"]

                inline_keyboard = [[
                    {"text": "📦 Мои заказы", "web_app": {"url": "https://sella-chi.vercel.app?page=profile"}}
                ]]
                if seller_tg_id:
                    inline_keyboard.append([
                        {"text": "💬 Написать продавцу", "url": f"https://t.me/sella_market_bot?start=contact_{seller_tg_id}"}
                    ])

                await session.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": buyer_telegram_id,
                        "text": f"✅ Ваш заказ в магазине {shop_name} принят!\n\nПродавец свяжется с вами в ближайшее время.\nСледить за статусом можно в разделе 📦 Мои заказы.",
                        "reply_markup": {"inline_keyboard": inline_keyboard}
                    }
                )

        return web.json_response({"ok": True})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)

ADMIN_SECRET = os.getenv("ADMIN_SECRET", "")

async def verify_admin(request):
    try:
        data = await request.json()
        token = data.get("token", "")
        admin_id = data.get("admin_id", "")
        if token == ADMIN_SECRET and admin_id == ADMIN_CHAT_ID:
            return web.json_response({"ok": True})
        return web.json_response({"ok": False}, status=403)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)
async def verify_seller(request):
    try:
        data = await request.json()
        init_data = data.get("init_data", "")
        if not init_data:
            return web.json_response({"ok": False, "error": "Missing init_data"}, status=403)
        parsed = dict(urllib.parse.parse_qsl(init_data, strict_parsing=True))
        received_hash = parsed.pop("hash", "")
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        expected_hash = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
        if received_hash != expected_hash:
            return web.json_response({"ok": False, "error": "Invalid signature"}, status=403)
        user_param = parsed.get("user", "{}")
        user = json.loads(user_param)
        telegram_id = str(user.get("id", ""))
        if not telegram_id:
            return web.json_response({"ok": False, "error": "No user id"}, status=403)
        return web.json_response({"ok": True, "telegram_id": telegram_id})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)
        
app = web.Application(middlewares=[cors_middleware])
app.router.add_post("/send-order", send_order)
app.router.add_post("/verify-admin", verify_admin)
app.router.add_post("/verify-seller", verify_seller)
app.router.add_route('OPTIONS', '/verify-seller', lambda r: web.Response())
app.router.add_route('OPTIONS', '/send-order', lambda r: web.Response())
app.router.add_route('OPTIONS', '/verify-admin', lambda r: web.Response())

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    web.run_app(app, port=port)