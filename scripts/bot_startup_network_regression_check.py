from pathlib import Path

root = Path(__file__).resolve().parents[1]
bot = (root / "bot" / "bot.py").read_text(encoding="utf-8")

required = [
    "from aiogram.exceptions import TelegramNetworkError",
    'BOT_BUILD = "3C.10.3"',
    "async def clear_webhook_safely():",
    "request_timeout=10",
    "except TelegramNetworkError as error:",
    "await clear_webhook_safely()",
    "starting polling with built-in retry",
]

missing = [item for item in required if item not in bot]
if missing:
    raise SystemExit("Stage 13.14.1.1 FAILED; missing: " + ", ".join(missing))

if "\tawait bot.delete_webhook(drop_pending_updates=True)\n" in bot:
    raise SystemExit("Stage 13.14.1.1 FAILED; fatal startup call still present")

print("Stage 13.14.1.1 startup network hotfix: PASSED")
