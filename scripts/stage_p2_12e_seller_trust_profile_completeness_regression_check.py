from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-seller-trust-profile-completeness.js"
styles_path = "webapp/css/dz-seller-trust-profile-completeness.css"
composition_path = "webapp/js/frontend-composition.js"
seller_profile_path = "webapp/js/seller-workspace-profile.js"
p2_12d_workflow_path = ".github/workflows/stage-p2-12d-buyer-trust-product-decision.yml"

runtime = read(runtime_path)
styles = read(styles_path)
composition = read(composition_path)
seller_profile = read(seller_profile_path)
p2_12d_workflow = read(p2_12d_workflow_path)

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref:
    changed = {
        line.strip()
        for line in subprocess.check_output(
            ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"],
            cwd=ROOT,
            text=True,
        ).splitlines()
        if line.strip()
    }
    expected = {
        ".github/workflows/stage-p2-12d-buyer-trust-product-decision.yml",
        ".github/workflows/stage-p2-12e-seller-trust-profile-completeness.yml",
        "STAGE_P2_12E_SELLER_TRUST_PROFILE_COMPLETENESS_REPORT.md",
        "scripts/stage_p2_12e_seller_trust_profile_completeness_regression_check.py",
        styles_path,
        runtime_path,
        composition_path,
    }
    require(changed == expected, f"unexpected P2.12E scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.12E must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.12E must not change backend")
    require(seller_profile_path not in changed, "P2.12E must not fork canonical Seller Workspace write logic")
    require("webapp/js/marketplace-app.js" not in changed, "P2.12E must remain isolated presentation logic")

# P2.12E is a presentation/readiness layer only. Existing Seller Workspace
# endpoints remain the sole persistence authority.
for forbidden in (
    "createClient(",
    "window.supabase",
    "supabase.from(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "SUPABASE_",
    "seller_id",
    "telegram_id",
    "admin_id",
    "apiJson(",
    "apiFetch(",
    "fetch(",
    "XMLHttpRequest",
    "MutationObserver",
    "setInterval(",
    "localStorage",
    "sessionStorage",
):
    require(forbidden not in runtime, f"P2.12E browser gained forbidden authority/storage/polling: {forbidden}")

for marker in (
    "const BUILD = 'P2.12E.0'",
    "const MIN_MEANINGFUL_LENGTH = 20",
    "shop_name: 100",
    "instagram: 200",
    "description: 500",
    "delivery_info: 300",
    "return_policy: 300",
    "pickup_city: 50",
    "pickup_address: 200",
    "{ key: 'logo', label: 'Логотип'",
    "{ key: 'description', label: 'Описание'",
    "{ key: 'delivery_info', label: 'Доставка'",
    "{ key: 'return_policy', label: 'Возврат и обмен'",
    "window._currentSellerProfile",
    "Готовность витрины",
    "Проверяем только информацию, которую видит покупатель.",
    "Витрина заполнена",
    "Почти готово",
    "Заполнить недостающее",
    "Самовывоз не настроен",
    "Необязательно — добавьте, если он доступен",
    "Самовывоз заполнен не полностью",
    "Город и адрес нужно указать вместе",
    "Для самовывоза укажите и город, и адрес — либо оставьте оба поля пустыми",
    "function applyFieldContracts()",
    "function validatePickupBeforeSave()",
    "event.stopImmediatePropagation()",
    "window.DZ_SELLER_TRUST_PROFILE_COMPLETENESS = Object.freeze",
):
    require(marker in runtime, f"P2.12E required behavior missing: {marker}")

# Pickup must remain optional and must not affect the four-item readiness score.
core_block = runtime[runtime.index("const CORE_FIELDS"):runtime.index("]);", runtime.index("const CORE_FIELDS")) + 3]
require("pickup_city" not in core_block and "pickup_address" not in core_block,
        "optional pickup must not reduce seller readiness score")
require("CORE_FIELDS.length" in runtime, "readiness denominator must follow the four core fields")

# The UI may assess completeness, but may not invent identity or payment claims.
for forbidden_claim in (
    "Проверенный продавец",
    "Верифицированный продавец",
    "Продавец проверен DZ",
    "Гарантия DZ",
    "Безопасная оплата DZ",
    "рейтинг продавца",
):
    require(forbidden_claim not in runtime, f"P2.12E invented trust claim: {forbidden_claim}")

# Existing Seller Workspace persistence and media authority must stay intact.
for marker in (
    "await post('/update-shop'",
    "await post('/update-logo'",
    "window.apiFetch('/media/upload'",
    "X-Telegram-Init-Data",
    "X-Media-Kind': 'shop_logo'",
    "seller_id: sellerId() || null",
):
    require(marker in seller_profile, f"canonical Seller Workspace authority changed/missing: {marker}")

# Field limits are presentation mirrors of current server contracts. P2.12E
# must not auto-save: typing can update the score only.
require("field.maxLength = limit" in runtime, "server-aligned input limit mirror missing")
require("root.addEventListener('input'" in runtime, "live readiness refresh missing")
for forbidden_autosave in ("/update-shop", "/update-logo", "/media/upload"):
    require(forbidden_autosave not in runtime, f"P2.12E duplicated write path: {forbidden_autosave}")

# Bounded retries/events only; no long-running DOM polling.
require("[120, 400, 900, 1800]" in runtime, "bounded profile enhancement schedule missing")
require("attempt < 120" in runtime, "bounded install retry missing")

# UI follows the existing Telegram-native visual language and respects dark and
# reduced-motion modes.
for marker in (
    ".dz-seller-trust-card",
    ".dz-seller-trust-progress",
    ".dz-seller-trust-checklist",
    ".dz-seller-trust-check",
    ".dz-seller-trust-optional",
    ".dz-seller-trust-action",
    "body.theme-dark-premium #sellerWorkspacePage .dz-seller-trust-card",
    '[data-nevo-theme="dark"] #sellerWorkspacePage .dz-seller-trust-card',
    "@media (prefers-reduced-motion: reduce)",
):
    require(marker in styles, f"P2.12E style contract missing: {marker}")

# No ad-hoc Unicode decoration. Iconography uses the existing Lucide layer.
for raw_emoji in ("🔥", "✨", "🎁", "💸", "⚡", "💎", "📍", "✅", "🛡️"):
    require(raw_emoji not in runtime, f"P2.12E introduced raw decorative emoji: {raw_emoji}")

# Frontend composition remains the sole asset owner. P2.12E is loaded only in
# the marketplace and after Seller Workspace has been requested.
for marker in (
    "const DZ_SELLER_TRUST_PROFILE_BUILD = 'P2.12E.0'",
    "function loadDzSellerTrustProfileCompleteness()",
    "'./css/dz-seller-trust-profile-completeness.css?v=' + encodeURIComponent(DZ_SELLER_TRUST_PROFILE_BUILD)",
    "'./js/dz-seller-trust-profile-completeness.js?v=' + encodeURIComponent(DZ_SELLER_TRUST_PROFILE_BUILD)",
    "document.documentElement.dataset.dzSellerTrustProfileCompleteness = DZ_SELLER_TRUST_PROFILE_BUILD",
):
    require(marker in composition, f"P2.12E composition marker missing: {marker}")
require(composition.count("loadDzSellerTrustProfileCompleteness();") == 1,
        "P2.12E loader duplicated")
require(
    composition.index("loadSellerWorkspace();") < composition.index("loadDzSellerTrustProfileCompleteness();"),
    "P2.12E must compose after Seller Workspace",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# P2.12D must be strict on its native P2.12C PR and invariant-only on stacked descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-12c-merchandising-collections-control-plane" ]; then'
    in p2_12d_workflow,
    "P2.12D native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_12d_buyer_trust_product_decision_regression_check.py"
    in p2_12d_workflow,
    "P2.12D descendant invariant mode missing",
)

print("STAGE_P2_12E_SELLER_TRUST_PROFILE_COMPLETENESS_OK")
