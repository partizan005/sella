from __future__ import annotations

from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "webapp/js/dz-buyer-checkout-handoff.js"
COMPOSITION = ROOT / "webapp/js/frontend-composition.js"
API = ROOT / "bot/api.py"

ALLOWED_STAGE_FILES = {
    ".github/workflows/stage-p2-9a-buyer-checkout-handoff.yml",
    "STAGE_P2_9A_BUYER_CHECKOUT_HANDOFF_REPORT.md",
    "scripts/stage_p2_9a_buyer_checkout_handoff_regression_check.py",
    "webapp/css/dz-buyer-checkout-handoff.css",
    "webapp/js/dz-buyer-checkout-handoff.js",
    "webapp/js/frontend-composition.js",
}


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise AssertionError(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise AssertionError(f"forbidden {label}: {needle}")


def changed_files() -> set[str]:
    merge_base = subprocess.check_output(
        ["git", "merge-base", "origin/main", "HEAD"],
        cwd=ROOT,
        text=True,
    ).strip()
    output = subprocess.check_output(
        ["git", "diff", "--name-only", f"{merge_base}...HEAD"],
        cwd=ROOT,
        text=True,
    )
    return {line.strip() for line in output.splitlines() if line.strip()}


def main() -> None:
    runtime = RUNTIME.read_text(encoding="utf-8")
    composition = COMPOSITION.read_text(encoding="utf-8")
    api = API.read_text(encoding="utf-8")

    require(runtime, "const PAYMENT_VALUE = 'ask_seller';", "seller-coordinated payment value")
    require(runtime, "sellerContactFromCatalog", "order seller contact fallback")
    require(runtime, "seller_telegram_id", "public seller routing field")
    require(runtime, "subOrder?.sellerId", "order seller boundary")
    require(runtime, "selectDeliveryMethod('ozon')", "automatic delivery fallback")
    require(runtime, "Сумма заказа", "non-payment order total wording")
    require(runtime, "DZ не принимает оплату за товар", "storefront payment boundary copy")
    require(runtime, "window.addEventListener('load', boot, { once: true })", "bounded late patch boot")

    forbid(runtime, "apiFetch(", "new API mutation")
    forbid(runtime, "fetch(", "direct network request")
    forbid(runtime, "MutationObserver", "DOM observer")
    forbid(runtime, "setInterval", "recurring polling")
    forbid(runtime, "service_role", "service-role secret")
    forbid(runtime, "SUPABASE_SECRET", "Supabase secret")
    forbid(runtime, "SUPABASE_KEY", "Supabase key")

    require(composition, "DZ_BUYER_CHECKOUT_HANDOFF_BUILD = 'P2.9A.0'", "composition build")
    require(composition, "function loadDzBuyerCheckoutHandoff()", "composition loader")
    require(composition, "if (!isMarketplace) return;", "marketplace-only composition")
    require(composition, "dz-buyer-checkout-handoff.js", "runtime composition")
    require(composition, "dz-buyer-checkout-handoff.css", "style composition")

    # Existing security core must remain authoritative and untouched by this UI stage.
    require(api, "buyer_telegram_id, auth_error = parse_and_verify_init_data(init_data)", "checkout Telegram auth")
    require(api, 'supabase.table("products").select(', "authoritative product reload")
    require(api, 'price_int = int(p["price"])', "authoritative DB price")
    require(api, 'supabase.rpc(\n                "nevo_create_checkout_reservation"', "atomic reservation RPC")
    require(api, '.eq("buyer_telegram_id", str(buyer_telegram_id))', "buyer-owned order history")
    require(api, 'if payment_method not in ("online", "on_delivery", "ask_seller"):', "legacy-client compatibility whitelist")

    changed = changed_files()
    unexpected = changed - ALLOWED_STAGE_FILES
    missing = {
        "webapp/js/dz-buyer-checkout-handoff.js",
        "webapp/css/dz-buyer-checkout-handoff.css",
        "webapp/js/frontend-composition.js",
    } - changed
    if unexpected:
        raise AssertionError(f"unexpected P2.9A changed files: {sorted(unexpected)}")
    if missing:
        raise AssertionError(f"missing P2.9A implementation files: {sorted(missing)}")

    print("Stage P2.9A buyer checkout/order handoff regression: OK")
    print(f"Changed files: {len(changed)}")


if __name__ == "__main__":
    main()
