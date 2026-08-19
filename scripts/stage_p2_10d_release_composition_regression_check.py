from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


composition = read("webapp/js/frontend-composition.js")
api_server = read("bot/api_server.py")
bot_entrypoint = read("bot/dz_bot_entrypoint.py")
trial_sql = read("sql/20260818_stage_p2_7_seller_trial_lifecycle.sql")
trial_guard_sql = read("sql/20260818_stage_p2_10b_trial_entitlement_guard.sql")
trial_api = read("bot/seller_trial_lifecycle.py")
trial_ui = read("webapp/js/dz-trial-control-plane.js")
first_launch = read("webapp/js/dz-first-seller-launch.js")
checkout = read("webapp/js/dz-buyer-checkout-handoff.js")
identity_api = read("bot/seller_identity_integrity.py")
identity_ui = read("webapp/js/dz-seller-identity-integrity.js")
audit = read("bot/audit_integrity.py")
control_guard = read("bot/dz_control_plane_integrity.py")
control_ui = read("webapp/js/dz-control-plane-integrity.js")
payment_guard = read("bot/dz_payment_readiness.py")

# The native P2.10D release PR is based directly on main and must contain
# exactly the two reviewed P2.7/P2.10B SQL files. Descendant Stages may add
# their own reviewed migration candidates, so they run the P2.10D architectural
# invariants without incorrectly treating later SQL as P2.10D scope.
base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
strict_release_sql_scope = not base_ref or base_ref == "main"
if strict_release_sql_scope:
    try:
        changed_sql = {
            line.strip()
            for line in subprocess.check_output(
                ["git", "diff", "--name-only", "origin/main...HEAD", "--", "sql"],
                cwd=ROOT,
                text=True,
            ).splitlines()
            if line.strip()
        }
    except Exception:
        changed_sql = set()
    if changed_sql:
        require(
            changed_sql == {
                "sql/20260818_stage_p2_7_seller_trial_lifecycle.sql",
                "sql/20260818_stage_p2_10b_trial_entitlement_guard.sql",
            },
            f"unexpected release SQL set: {sorted(changed_sql)}",
        )

# P2.7 + P2.10B subscription/trial authority.
require("auto_trial_enabled boolean not null default false" in trial_sql, "auto trial must remain disabled by default")
require("seller_trial_grants" in trial_sql and "telegram_id text not null unique" in trial_sql,
        "one-time Telegram identity trial ledger missing")
require("set search_path = public, pg_temp" in trial_sql, "P2.7 hardened search_path missing")
require("EXISTING_ENTITLEMENT_INDEFINITE" in trial_guard_sql,
        "P2.10B indefinite entitlement protection missing")
require(trial_guard_sql.index("EXISTING_ENTITLEMENT_INDEFINITE") < trial_guard_sql.index("insert into public.seller_trial_grants"),
        "indefinite entitlement guard must run before grant insert")
require("/control/trials/get" in trial_api and "/control/trials/grant-founding" in trial_api,
        "trusted trial Control Plane routes missing")
require("apiJson" in trial_ui and "createClient(" not in trial_ui and "service_role" not in trial_ui,
        "trial UI must remain trusted-API-only")

# P2.8A onboarding stays presentation-only. Comments may describe Supabase as a
# forbidden authority; assert actual browser/database primitives instead of words.
for marker in ("Первый запуск", "Добавить первый товар", "Опубликовать товар", "Профиль магазина"):
    require(marker in first_launch, f"first seller launch marker missing: {marker}")
for forbidden in ("fetch(", "apiJson(", "apiFetch(", "createClient(", ".from(", ".rpc(", "service_role", "sb_secret_"):
    require(forbidden not in first_launch,
            f"first seller launch gained data authority: {forbidden}")

# P2.9A checkout keeps the storefront payment boundary but relinquishes contact authority.
for marker in ("const PAYMENT_VALUE = 'ask_seller'", "Согласовать с продавцом", "Сумма заказа",
               "DZ не принимает оплату за товар", "preferAvailableDelivery"):
    require(marker in checkout, f"buyer checkout marker missing: {marker}")
for forbidden in ("seller_telegram_id", "sellerContactFromCatalog", "resolveSellerContact", "getOrderSellerTelegramId"):
    require(forbidden not in checkout, f"P2.9A raw/duplicate seller contact fallback survived: {forbidden}")
require("MutationObserver" not in checkout and "setInterval(" not in checkout,
        "buyer checkout must not add observers or polling")

# P2.10A is the sole seller identity/contact authority.
for marker in ("/seller-contact/resolve", "seller_contact_token", "make_bot_contact_token"):
    require(marker in identity_api, f"identity API marker missing: {marker}")
require("seller_contact_token" in identity_ui and "/seller-contact/resolve" in identity_ui,
        "identity UI does not use opaque contact routing")
require("seller_telegram_id" not in identity_ui,
        "new buyer identity runtime must not depend on raw seller Telegram ID")
require('action == "delete"' in identity_api and '"status": "archived"' in identity_api,
        "seller hard-delete compatibility path is not archived")

# P2.10C audit + moderation consolidation.
require("AUDIT_TERMINAL_OUTCOME_MISSING" in audit, "audit terminal guard missing")
require("runtime.dp.message.outer_middleware" in control_guard,
        "legacy moderation is not intercepted before old bot handlers")
require(".table(" not in control_guard and "create_client(" not in control_guard,
        "legacy moderation guard must not become another DB authority")
require("Баланс и выплаты" in control_ui and "card.remove()" in control_ui,
        "misleading seller finance/payout placeholder is not retired")

# Canonical API bootstrap order: audit first; then trusted routes.
for marker in (
    "install_audit_integrity(app, api_module=api_runtime)",
    "register_control_plane(app)",
    "register_seller_trial_lifecycle(app)",
    "register_seller_identity_integrity(",
):
    require(marker in api_server, f"API composition marker missing: {marker}")
require(
    api_server.index("install_audit_integrity(app, api_module=api_runtime)")
    < api_server.index("register_control_plane(app)")
    < api_server.index("register_seller_trial_lifecycle(app)")
    < api_server.index("register_seller_identity_integrity("),
    "trusted API bootstrap order changed",
)
require("record_audit_event=api_runtime.record_audit_event" in api_server,
        "identity routes must receive wrapped canonical audit authority")
require("SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server,
        "legacy subscription checkout must remain fail-closed")

# Bot boundaries must all install before polling.
for marker in (
    "install_seller_identity_route(bot_runtime)",
    "install_control_plane_integrity(bot_runtime)",
    "install_payment_readiness(bot_runtime)",
):
    require(marker in bot_entrypoint, f"bot boundary missing: {marker}")
poll_pos = bot_entrypoint.index("asyncio.run(bot_runtime.main())")
for marker in (
    "install_seller_identity_route(bot_runtime)",
    "install_control_plane_integrity(bot_runtime)",
    "install_payment_readiness(bot_runtime)",
):
    require(bot_entrypoint.index(marker) < poll_pos, f"bot boundary installs after polling: {marker}")

# Payment readiness remains the active kill switch; no provider launch is composed here.
require("event.successful_payment is not None" in payment_guard, "legacy successful payment guard missing")
require("_PreCheckoutKillSwitchMiddleware" in payment_guard, "legacy pre-checkout kill switch missing")
require("Business — 9 990 ₽ / 30 дней" in payment_guard and "Pro — 19 990 ₽ / 30 дней" in payment_guard,
        "bank-reviewed public tariff copy changed")

# Frontend composition owns each new feature exactly once and keeps page scopes.
for marker in (
    "loadDzTrialControlPlane();",
    "loadDzFirstSellerLaunch();",
    "loadDzBuyerCheckoutHandoff();",
    "loadDzSellerIdentityIntegrity();",
    "loadDzControlPlaneIntegrity();",
):
    require(composition.count(marker) == 1, f"frontend loader missing/duplicated: {marker}")
for build in ("P2.7.0", "P2.8A.0", "P2.9A.1", "P2.10A.0", "P2.10C.0"):
    require(build in composition, f"frontend release build marker missing: {build}")
require("if (!isSuperadmin) return;" in composition, "trial Control Plane must be superadmin-only")
require("if (!isAdmin) return;" in composition, "first seller launch must be admin-only")
require(composition.count("if (!isMarketplace) return;") >= 3,
        "marketplace-only release features lost path scoping")
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

print("STAGE_P2_10D_RELEASE_COMPOSITION_OK")
