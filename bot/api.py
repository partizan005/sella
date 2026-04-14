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

        async with aiohttp.ClientSession() as session:
            await session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": text}
            )
            for seller_id in seller_ids:
                result = supabase.table("sellers").select("telegram_id").eq("id", seller_id).execute()
                if result.data:
                    tg_id = result.data[0]["telegram_id"]
                    if tg_id != ADMIN_CHAT_ID:
                        await session.post(
                            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                            json={"chat_id": tg_id, "text": text}
                        )

            # Уведомление покупателю
            if buyer_telegram_id:
                await session.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": buyer_telegram_id,
                        "text": "✅ Ваш заказ принят!\n\nПродавец свяжется с вами в ближайшее время.\nСледить за статусом можно в разделе 📦 Мои заказы.",
                        "reply_markup": {
                            "inline_keyboard": [[
                                {"text": "📦 Открыть Nevo", "web_app": {"url": "https://sella-chi.vercel.app"}}
                            ]]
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