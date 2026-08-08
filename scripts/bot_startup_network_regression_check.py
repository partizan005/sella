import ast
from pathlib import Path

root = Path(__file__).resolve().parents[1]
bot_path = root / "bot" / "bot.py"
bot = bot_path.read_text(encoding="utf-8")
tree = ast.parse(bot, filename=str(bot_path))

has_network_error_import = any(
    isinstance(node, ast.ImportFrom)
    and node.module == "aiogram.exceptions"
    and any(alias.name == "TelegramNetworkError" for alias in node.names)
    for node in ast.walk(tree)
)

if not has_network_error_import:
    raise SystemExit(
        "Stage 13.14.1.1 FAILED; "
        "TelegramNetworkError is not imported from aiogram.exceptions"
    )

required = [
    'BOT_BUILD = "3C.10.3"',
    "async def clear_webhook_safely():",
    "request_timeout=10",
    "except TelegramNetworkError as error:",
    "await clear_webhook_safely()",
    "starting polling with built-in retry",
]

missing = [item for item in required if item not in bot]

if missing:
    raise SystemExit(
        "Stage 13.14.1.1 FAILED; missing: " + ", ".join(missing)
    )

if "\tawait bot.delete_webhook(drop_pending_updates=True)\n" in bot:
    raise SystemExit(
        "Stage 13.14.1.1 FAILED; fatal startup call still present"
    )

print("Stage 13.14.1.1 startup network hotfix: PASSED")