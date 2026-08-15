from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")

def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE16_5_1_REGRESSION: {message}")

seller = text("webapp/js/stage16-5-seller-size-fit.js")
css = text("webapp/css/stage16-5-1-product-editor.css")
bot = text("bot/bot.py")
api = text("bot/api.py")
workflow = text(".github/workflows/nevo-regression.yml")

require("dz_standard" in seller, "automatic DZ size chart source is missing")
require("Автоматически" in seller, "automatic size chart seller copy is missing")
require("dz-color-editor" in seller and "Добавить цвет" in seller, "custom color editor is missing")
require("swp-delete-button" in seller and "isNewProduct" in seller, "new/edit product identity guard is missing")
require("start.addEventListener('click'" in seller and "rebuild?.click();" in seller, "legacy inventory rebuild is not gated by an explicit seller action")
require("dzLegacyPrepared" in seller, "explicit legacy distribution gate is missing")
require("Распределите остаток отдельно по каждому размеру" in seller, "per-size inventory mismatch guard is missing")
require("page') !== 'seller'" in seller, "seller workspace launch intent is missing")
require("seller_view" in seller, "seller workspace target view is missing")

sync_marker = "const sync = () => {"
toggle_marker = "const toggle = value => {"
require(sync_marker in seller and toggle_marker in seller, "color synchronization block is missing")
sync_block = seller.split(sync_marker, 1)[1].split(toggle_marker, 1)[0]
require("const legacy = overlay.querySelector('[data-dz-legacy-inventory]')" in sync_block, "legacy color synchronization is not inventory-aware")
require(sync_block.index("const legacy =") < sync_block.index("new Event('change'"), "legacy state must be checked before color change can rebuild variants")
require("if (legacy)" in sync_block and "else" in sync_block, "legacy and exact-SKU color paths must remain separated")
require(sync_block.count("new Event('change'") == 1, "color changes must trigger exactly one canonical rebuild path")

require(".swp-editor-sheet .swp-section" in css and "background: transparent !important" in css, "Telegram-flat section styling is missing")
require("min-height: 48px" in css, "taller product inputs are missing")
require("min-height: 154px" in css, "taller description editor is missing")
require("dz-color-custom-row" in css, "custom color UI styling is missing")

canonical_order_link = 'build_marketplace_url(page="seller", seller_view="orders")'
require(bot.count(canonical_order_link) >= 3, "seller order notifications are not consistently deep-linked to Seller Workspace orders")

require('GEMINI_MODEL' in api and 'gemini-3.6-flash' in api, "Gemini model is not configurable/current")
require(("Gemini status=" in api or "Gemini Interactions status=" in api) and "provider_code" in api, "safe Gemini provider diagnostics are missing")
require('"AI service error"' not in api, "opaque AI service error is still exposed")

require("Stage 16.5.1 product editor regression repair" in workflow, "CI Stage 16.5.1 step is missing")

print("STAGE16_5_1_REGRESSION_OK")
