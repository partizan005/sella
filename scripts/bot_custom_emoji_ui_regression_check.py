from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot" / "bot.py"
API = ROOT / "bot" / "api.py"
REQ = ROOT / "requirements.txt"
SQL = ROOT / "sql" / "20260806_stage13_14_1_bot_custom_emoji_ui.sql"


def fail(message: str) -> None:
    print(f"FAILED: {message}")
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


for path in (BOT, API, REQ, SQL):
    require(path.is_file(), f"missing required file: {path.relative_to(ROOT)}")

bot_text = BOT.read_text(encoding="utf-8")
api_text = API.read_text(encoding="utf-8")
req_text = REQ.read_text(encoding="utf-8")
sql_text = SQL.read_text(encoding="utf-8")

# Syntax checks without importing production dependencies.
ast.parse(bot_text, filename=str(BOT))
ast.parse(api_text, filename=str(API))

require("aiogram==3.30.0" in req_text, "aiogram must be pinned to 3.30.0")
require('BOT_BUILD = "3C.10.2"' in bot_text, "bot build must be 3C.10.2")
require('API_VERSION = "3C.20.2"' in api_text, "API build must be 3C.20.2")

for token in (
    "BOT_UI_EMOJI_SLOTS",
    "icon_custom_emoji_id",
    'style="primary"',
    'style="success"',
    'style="danger"',
    'Command("emoji_setup")',
    'Command("emoji_cancel")',
    'callback_data="emoji_setup_start"',
    'BOT_UI_SETTINGS_TABLE = "nevo_bot_ui_settings"',
    "remove_legacy_reply_keyboard",
):
    require(token in bot_text, f"bot feature missing: {token}")

for token in (
    "_telegram_inline_button",
    'emoji_key="assembly"',
    'emoji_key="orders"',
    'style="primary"',
    'BOT_UI_SETTINGS_TABLE = "nevo_bot_ui_settings"',
):
    require(token in api_text, f"API feature missing: {token}")

# Menus must be inline; the old persistent reply keyboard should no longer be built.
menu_slice = bot_text[
    bot_text.index("# ===== МЕНЮ =====") : bot_text.index("async def send_subscription_menu")
]
require("InlineKeyboardMarkup" in menu_slice, "main menus are not inline")
require("ReplyKeyboardMarkup(" not in menu_slice, "legacy reply menu is still constructed")

# Button labels should not embed standard emoji when custom emoji icons are enabled.
for match in re.finditer(r"nevo_button\((?:(?!\)\]).){0,600}?text=(f?[\"\'][^\"\']+[\"\'])", bot_text, re.S):
    label = match.group(1)
    require(
        not any(ord(char) >= 0x1F000 for char in label),
        f"static emoji remains in button text: {label}",
    )

# SQL must be service-only and idempotent.
for token in (
    "create table if not exists public.nevo_bot_ui_settings",
    "enable row level security",
    "revoke all on table public.nevo_bot_ui_settings from anon",
    "revoke all on table public.nevo_bot_ui_settings from authenticated",
    "grant select, insert, update, delete on table public.nevo_bot_ui_settings to service_role",
    "on conflict (id) do nothing",
):
    require(token in sql_text.lower(), f"SQL protection missing: {token}")

# Confirm all semantic slots exist in both bot and API configuration.
expected_slots = {
    "brand",
    "open",
    "orders",
    "store",
    "admin",
    "link",
    "support",
    "assembly",
    "shipping",
    "pickup",
    "done",
    "cancel",
}
for slot in expected_slots:
    require(f'("{slot}",' in bot_text, f"bot emoji slot missing: {slot}")
    require(f'"{slot}"' in api_text, f"API emoji slot missing: {slot}")

print("Stage 13.14.1 bot custom emoji UI: PASSED")
print(json.dumps({
    "bot_build": "3C.10.2",
    "api_build": "3C.20.2",
    "aiogram": "3.30.0",
    "emoji_slots": len(expected_slots),
    "menus": "inline",
    "styles": ["primary", "success", "danger"],
}, ensure_ascii=False))
