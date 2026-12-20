from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")
REF_CSS = (ROOT / "webapp" / "css" / "nevo-reference-final.css").read_text(encoding="utf-8")
SELLER = (ROOT / "webapp" / "js" / "seller-workspace-telegram.js").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE_17_5B_VISUAL_FAIL: {message}")


start = INDEX.find('<section class="nevo-ref-profile-identity"')
end = INDEX.find('</section>', start)
require(start >= 0 and end > start, "buyer identity section must remain")
identity = INDEX[start:end]
require('nevo-ref-chevron' not in identity, "non-interactive buyer identity must not render a navigation chevron")
require(
    '.nevo-ref-profile-identity{display:grid;grid-template-columns:60px minmax(0,1fr);' in REF_CSS,
    "buyer identity grid must use two columns after chevron removal",
)

require("function sellerStatusLabel(value)" in SELLER, "seller status must have a presentation mapper")
for source, label in (
    ("active: 'Активен'", "active status"),
    ("pending: 'На модерации'", "pending status"),
    ("inactive: 'Неактивен'", "inactive status"),
    ("blocked: 'Приостановлен'", "blocked status"),
    ("suspended: 'Приостановлен'", "suspended status"),
):
    require(source in SELLER, f"localized {label} must remain")
require("DZ_SELLER_IDENTITY" in SELLER, "seller avatar fallback must delegate to the canonical DZ identity owner")
require("|| 'D').toUpperCase()" not in SELLER, "local D avatar fallback must stay retired")
require("|| 'N').toUpperCase()" not in SELLER, "legacy N avatar fallback must stay removed")
require(
    "${planLabel(value && (value.effective_plan || value.plan))} · ${sellerStatusLabel(value && value.status)}" in SELLER,
    "seller home identity must render localized status",
)
require("|| 'active'" not in SELLER, "raw active fallback must not leak into seller UI")

print("STAGE_17_5B_VISUAL_OK")
