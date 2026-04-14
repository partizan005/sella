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

async def send_order(request):
    try:
        data = await request.json()
        text = data.get("text", "")
        seller_ids = data.get("seller_ids", [])
        buyer_telegram_id = data.get("buyer_telegram_id", None)

        # Валидация
        if not text or not isinstance(text, str) or len(text) > 4000:
            return web.json_response({"ok": False, "error": "Invalid text"}, status=400)
        if not seller_ids or not isinstance(seller_ids, list):
            return web.json_response({"ok": False, "error": "Invalid seller_ids"}, status=400)
        if len(seller_ids) > 10:
            return web.json_response({"ok": False, "error": "Too many sellers"}, status=400)
        # Проверяем что продавцы реально существуют в базе
        for sid in seller_ids:
            check = supabase.table("sellers").select("id").eq("id", sid).execute()
            if not check.data:
                return web.json_response({"ok": False, "error": "Invalid seller"}, status=400)

        async with aiohttp.ClientSession() as session:
            await session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": text}
            )
            order_id = data.get("order_id", None)
            for seller_id in seller_ids:
                result = supabase.table("sellers").select("telegram_id").eq("id", seller_id).execute()
                if result.data:
                    tg_id = result.data[0]["telegram_id"]
                    if True:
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
                # Получаем telegram_id продавца для кнопки
                seller_tg_id = None
                if seller_ids:
                    seller_info = supabase.table("sellers").select("telegram_id").eq("id", seller_ids[0]).execute()
                    if seller_info.data:
                        seller_tg_id = seller_info.data[0]["telegram_id"]

                inline_keyboard = [[
                    {"text": "📦 Мои заказы", "web_app": {"url": "https://sella-chi.vercel.app?page=profile"}}
                ]]
                if seller_tg_id:
                    inline_keyboard.append([
                        {"text": "💬 Написать продавцу", "url": f"https://t.me/sella_market_bot?start=contact_{seller_tg_id}"}
                    ])

                # Получаем название магазина
                shop_name = "Продавец"
                if seller_ids:
                    shop_info = supabase.table("sellers").select("shop_name").eq("id", seller_ids[0]).execute()
                    if shop_info.data:
                        shop_name = shop_info.data[0]["shop_name"]

                await session.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": buyer_telegram_id,
                        "text": f"✅ Ваш заказ в магазине {shop_name} принят!\n\nПродавец свяжется с вами в ближайшее время.\nСледить за статусом можно в разделе 📦 Мои заказы.",
                        "reply_markup": {
                            "inline_keyboard": inline_keyboard
                        }
                    }
                )

        return web.json_response({"ok": True})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)

app = web.Application(middlewares=[cors_middleware])
app.router.add_post("/send-order", send_order)
app.router.add_route('OPTIONS', '/send-order', lambda r: web.Response())

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    web.run_app(app, port=port)