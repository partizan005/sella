from aiohttp import web
import os
import aiohttp
from supabase import create_client

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
ADMIN_CHAT_ID = "1459174454"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

async def send_order(request):
    try:
        data = await request.json()
        text = data.get("text", "")
        seller_ids = data.get("seller_ids", [])

        async with aiohttp.ClientSession() as session:
            # Отправляем тебе
            await session.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": text}
            )

            # Отправляем продавцам
            for seller_id in seller_ids:
                result = supabase.table("sellers").select("telegram_id").eq("id", seller_id).execute()
                if result.data:
                    tg_id = result.data[0]["telegram_id"]
                    if tg_id != ADMIN_CHAT_ID:
                        await session.post(
                            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                            json={"chat_id": tg_id, "text": text}
                        )

        return web.json_response({"ok": True})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)

app = web.Application()
app.router.add_post("/send-order", send_order)

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    web.run_app(app, port=port)