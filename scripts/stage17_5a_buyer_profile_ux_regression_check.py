from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE_17_5A_BUYER_PROFILE_UX_FAIL: {message}")


start = INDEX.find('<div id="profilePersonalPane">')
end = INDEX.find('<!-- ПРОДАВЕЦ — ОТДЕЛЬНЫЙ TELEGRAM-NATIVE ЭКРАН -->', start)
require(start >= 0 and end > start, "buyer personal profile surface must remain present")
personal = INDEX[start:end]

# Never expose production-looking actions that only toast "in development".
require("openReferencePlaceholder" not in personal, "buyer personal profile must not contain placeholder actions")
require("profileNevoBalance" not in personal, "unbacked buyer balance must not be rendered")
require("Баланс DZ" not in personal, "unbacked buyer balance label must not be rendered")
require("Пополнение баланса" not in personal, "unlaunched balance top-up CTA must not be rendered")
require("Недавно просмотренные" not in personal, "unbacked recently-viewed row must not be rendered")
require("Адреса доставки" not in personal, "unbacked saved-addresses row must not be rendered")
require("Способы оплаты" not in personal, "unbacked saved-payment-methods row must not be rendered")

# Keep the proven, functional buyer profile surface.
for marker, label in (
    ('onclick="openOrders()"', "orders"),
    ('onclick="openFavorites(\'profile\')"', "favorites"),
    ('id="profileSellerEntry"', "seller entry"),
    ('https://t.me/dz_app_bot', "support"),
    ('onclick="setThemeAppearance(\'light\')"', "appearance settings"),
    ('onclick="setThemeAppearance(\'dark\')"', "appearance settings"),
    ('onclick="setThemeAppearance(\'system\')"', "appearance settings"),
):
    require(marker in personal, f"functional {label} entry must remain")

print("STAGE_17_5A_BUYER_PROFILE_UX_OK")
