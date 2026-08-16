from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LEGACY_BRAND = re.compile(r"(?<![A-Za-z0-9_])(?:NEVO|Nevo|NEVŌ)(?![A-Za-z0-9_])")


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def write(relative: str, content: str) -> None:
    (ROOT / relative).write_text(content, encoding="utf-8")


def replace_once(content: str, old: str, new: str, label: str) -> str:
    count = content.count(old)
    if count != 1:
        raise SystemExit(f"STAGE_17_4_1_PATCH_FAIL: {label}: expected 1 match, found {count}")
    return content.replace(old, new, 1)


def canonicalize_surface(relative: str) -> None:
    source = read(relative)
    updated, count = LEGACY_BRAND.subn("DZ", source)
    if count < 1:
        raise SystemExit(f"STAGE_17_4_1_PATCH_FAIL: {relative}: no standalone legacy brand found")
    write(relative, updated)
    print(f"brand_surface={relative} replacements={count}")


def main() -> None:
    surfaces = (
        "webapp/js/api-client.js",
        "webapp/js/seller-workspace-runtime.js",
        "webapp/js/seller-workspace-telegram.js",
        "webapp/js/seller-navigation-stability.js",
    )
    for relative in surfaces:
        canonicalize_surface(relative)

    seller_telegram = read("webapp/js/seller-workspace-telegram.js")
    seller_telegram = replace_once(
        seller_telegram,
        "const base = 'https://t.me/nevo_app_bot/nevo';",
        "const base = 'https://t.me/dz_app_bot';",
        "seller Telegram share base",
    )
    write("webapp/js/seller-workspace-telegram.js", seller_telegram)

    seller_navigation = read("webapp/js/seller-navigation-stability.js")
    seller_navigation = replace_once(
        seller_navigation,
        "const BOT_USERNAME = 'nevo_app_bot';",
        "const BOT_USERNAME = 'dz_app_bot';",
        "seller navigation bot username",
    )
    seller_navigation = replace_once(
        seller_navigation,
        "    const MINI_APP_SHORT_NAME = 'nevo';\n",
        "",
        "seller navigation legacy Mini App short name",
    )
    seller_navigation = replace_once(
        seller_navigation,
        "const base = `https://t.me/${BOT_USERNAME}/${MINI_APP_SHORT_NAME}`;",
        "const base = `https://t.me/${BOT_USERNAME}`;",
        "seller navigation Telegram launch base",
    )
    write("webapp/js/seller-navigation-stability.js", seller_navigation)

    regression = read("scripts/dz_brand_cutover_regression_check.py")
    old_tuple = '''    canonical_surfaces = (\n        "webapp/index.html",\n        "webapp/admin.html",\n        "webapp/superadmin.html",\n        "webapp/js/marketplace-app.js",\n        "bot/bot.py",\n        "bot/api.py",\n    )'''
    new_tuple = '''    canonical_surfaces = (\n        "webapp/index.html",\n        "webapp/admin.html",\n        "webapp/superadmin.html",\n        "webapp/js/marketplace-app.js",\n        "webapp/js/api-client.js",\n        "webapp/js/seller-workspace-runtime.js",\n        "webapp/js/seller-workspace-telegram.js",\n        "webapp/js/seller-navigation-stability.js",\n        "bot/bot.py",\n        "bot/api.py",\n    )'''
    regression = replace_once(regression, old_tuple, new_tuple, "canonical surface coverage")

    anchor = '    bot_source = text(BOT / "bot.py")\n'
    assertions = '''    api_client_source = text(WEBAPP / "js" / "api-client.js")\n    require("Открываем DZ в Telegram" in api_client_source, "Telegram-only gate heading must expose DZ")\n    require("Откройте DZ из бота Telegram." in api_client_source, "Telegram-only blocked state must expose DZ")\n\n    seller_runtime_source = text(WEBAPP / "js" / "seller-workspace-runtime.js")\n    require("Откройте DZ через Telegram, чтобы управлять магазином" in seller_runtime_source, "seller fallback session copy must expose DZ")\n    require("Каталог уже внутри DZ" in seller_runtime_source, "seller fallback catalog copy must expose DZ")\n\n    seller_telegram_source = text(WEBAPP / "js" / "seller-workspace-telegram.js")\n    require("https://t.me/nevo_app_bot" not in seller_telegram_source, "seller native share must not use retired Telegram bot")\n    require("const base = 'https://t.me/dz_app_bot';" in seller_telegram_source, "seller native share must use DZ Main Mini App base")\n    require("Магазин DZ" in seller_telegram_source, "seller native share title must expose DZ")\n\n    seller_navigation_source = text(WEBAPP / "js" / "seller-navigation-stability.js")\n    require("const BOT_USERNAME = 'dz_app_bot';" in seller_navigation_source, "seller navigation must use DZ bot username")\n    require("MINI_APP_SHORT_NAME" not in seller_navigation_source, "seller navigation must not restore legacy Mini App short name")\n    require("const base = `https://t.me/${BOT_USERNAME}`;" in seller_navigation_source, "seller navigation share must use Main Mini App startapp format")\n    require("Магазин DZ" in seller_navigation_source, "seller navigation share title must expose DZ")\n    require("nevo_app_bot" not in seller_navigation_source, "seller navigation must not use retired Telegram bot")\n\n'''
    regression = replace_once(regression, anchor, assertions + anchor, "brand regression assertions")
    write("scripts/dz_brand_cutover_regression_check.py", regression)

    for relative in surfaces:
        source = read(relative)
        if LEGACY_BRAND.search(source):
            raise SystemExit(f"STAGE_17_4_1_PATCH_FAIL: {relative}: standalone legacy brand remains")

    print("STAGE_17_4_1_PATCH_OK")


if __name__ == "__main__":
    main()
