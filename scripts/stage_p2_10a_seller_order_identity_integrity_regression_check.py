from __future__ import annotations

import importlib
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ALLOWED_CHANGED_FILES = {
    ".github/workflows/stage-p2-10a-seller-order-identity-integrity.yml",
    "STAGE_P2_10A_SELLER_ORDER_IDENTITY_INTEGRITY_REPORT.md",
    "bot/api_server.py",
    "bot/dz_bot_entrypoint.py",
    "bot/seller_identity.py",
    "bot/seller_identity_bot_route.py",
    "bot/seller_identity_integrity.py",
    "scripts/stage_p2_10a_seller_order_identity_integrity_regression_check.py",
    "webapp/js/dz-seller-identity-integrity.js",
    "webapp/js/frontend-composition.js",
}
STACKED_P2_10C_ALLOWED_FILES = {
    ".github/workflows/stage-p2-10c-control-plane-audit-integrity.yml",
    "STAGE_P2_10C_CONTROL_PLANE_AUDIT_INTEGRITY_REPORT.md",
    "bot/audit_integrity.py",
    "bot/dz_control_plane_integrity.py",
    "scripts/stage_p2_10c_control_plane_audit_integrity_regression_check.py",
    "webapp/js/dz-control-plane-integrity.js",
}
P2_10A_STACK_BASE = "stage-p2-10a-seller-order-identity-integrity"


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def changed_files() -> set[str]:
    try:
        merge_base = subprocess.check_output(
            ["git", "merge-base", "HEAD", "origin/main"],
            cwd=ROOT,
            text=True,
        ).strip()
        output = subprocess.check_output(
            ["git", "diff", "--name-only", f"{merge_base}..HEAD"],
            cwd=ROOT,
            text=True,
        )
        return {line.strip() for line in output.splitlines() if line.strip()}
    except Exception:
        return set()


def verify_scope() -> None:
    changed = changed_files()
    if changed:
        allowed = set(ALLOWED_CHANGED_FILES)
        if os.getenv("GITHUB_BASE_REF", "").strip() == P2_10A_STACK_BASE:
            allowed.update(STACKED_P2_10C_ALLOWED_FILES)
        unexpected = changed - allowed
        require(not unexpected, f"unexpected P2.10A changed files: {sorted(unexpected)}")
        require(not any(path.startswith("sql/") for path in changed), "P2.10A must not change SQL")
        require("bot/api.py" not in changed, "P2.10A must not edit legacy api.py business logic")
        require("bot/bot.py" not in changed, "P2.10A must not edit legacy bot.py business logic")


def verify_tokens() -> None:
    os.environ["DZ_CONTACT_ROUTE_SECRET"] = "stage-p2-10a-regression-secret"
    sys.path.insert(0, str(ROOT / "bot"))
    seller_identity = importlib.import_module("seller_identity")

    token = seller_identity.make_contact_token(12345, scope="catalog")
    require(re.fullmatch(r"[A-Za-z0-9_-]+", token) is not None, "contact token is not Telegram-safe")
    seller_id, scope = seller_identity.parse_contact_token(token)
    require((seller_id, scope) == (12345, "catalog"), "catalog contact token roundtrip failed")

    order_token = seller_identity.make_contact_token(987, scope="order")
    require(seller_identity.parse_contact_token(order_token) == (987, "order"), "order token roundtrip failed")

    bot_token = seller_identity.make_bot_contact_token(456)
    require(seller_identity.parse_bot_contact_token(bot_token) == 456, "bot token roundtrip failed")
    require(len("contactv1_" + bot_token) <= 64, "Telegram deep-link payload is too long")

    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    try:
        seller_identity.parse_contact_token(tampered)
    except ValueError:
        pass
    else:
        raise AssertionError("tampered contact token was accepted")


def verify_api_boundary() -> None:
    identity = read("bot/seller_identity_integrity.py")
    api_server = read("bot/api_server.py")

    for route in ("/public-catalog", "/public/home", "/my-orders", "/send-order"):
        require(route in identity, f"identity sanitizer missing {route}")
    require('if key == "seller_telegram_id"' in identity, "public seller Telegram ID is not stripped")
    require('key == "telegram_id" and normalized_seller_id > 0' in identity, "send-order raw seller Telegram ID is not stripped")
    require('"seller_contact_token"' in identity, "opaque contact token is not emitted")
    require('CONTACT_RESOLVE_PATH = "/seller-contact/resolve"' in identity, "authenticated contact resolver is missing")
    require("parse_and_verify_init_data" in identity, "contact resolver is not Telegram-authenticated")
    require('.eq("buyer_telegram_id", str(buyer_telegram_id))' in identity, "order contact does not prove buyer ownership")
    require('.eq("seller_id", seller_id)' in identity, "order contact does not bind the seller")
    require("make_bot_contact_token" in identity, "browser route does not hand off through opaque bot token")
    require("seller_telegram_id" not in identity.split("contact_url", 1)[-1], "contact URL exposes seller Telegram ID")

    require('action == "delete"' in identity, "legacy destructive action is not intercepted")
    require('.update({"status": "archived", "active": False})' in identity, "seller delete is not converted to archive")
    require("products_preserved" in identity and "orders_preserved" in identity, "archive audit does not state preservation invariants")
    require(".delete()" not in identity, "identity boundary performs a hard delete")
    require('action="seller.archive"' in identity, "seller archive is not audited")
    require('outcome="failure"' in identity and 'outcome="success"' in identity, "archive audit lacks terminal outcomes")

    require("register_seller_identity_integrity" in api_server, "API server does not register identity boundary")
    require("record_audit_event" in api_server, "API server does not pass audit authority")
    require("app.middlewares.append(seller_identity_integrity_middleware)" in identity, "identity middleware is not installed")


def verify_bot_boundary() -> None:
    route = read("bot/seller_identity_bot_route.py")
    entrypoint = read("bot/dz_bot_entrypoint.py")

    require("parse_bot_contact_token" in route, "bot does not verify opaque contact token")
    require('.select("telegram_id,status,active")' in route, "bot does not resolve contact server-side")
    require('str(seller.get("status") or "") != "active"' in route, "bot route permits inactive seller")
    require('update={"text": f"/start contact_{seller_telegram_id}"}' in route, "opaque route is not translated only inside trusted bot")
    require("install_seller_identity_route(bot_runtime)" in entrypoint, "opaque contact middleware is not installed")


def verify_frontend_boundary() -> None:
    runtime = read("webapp/js/dz-seller-identity-integrity.js")
    composition = read("webapp/js/frontend-composition.js")

    require("/seller-contact/resolve" in runtime, "frontend does not use trusted contact resolver")
    require("seller_contact_token" in runtime, "frontend does not consume opaque seller token")
    require("seller_telegram_id" not in runtime, "new frontend runtime depends on raw seller Telegram ID")
    require("openTelegramLink(String(data.contact_url))" in runtime, "resolved contact URL is not handed to Telegram")
    require("getOrderSellerTelegramId" in runtime, "historical order contact is not patched")
    require("openProductDetail" in runtime, "product contact is not patched")
    require("showOrderSuccess" in runtime, "new-order contact is not patched")
    require("Архивировать магазин?" in runtime, "superadmin archive UX is missing")
    require("callSellerAction('delete'" in runtime, "archive UX does not pass through trusted seller-action boundary")

    require("DZ_SELLER_IDENTITY_BUILD = 'P2.10A.0'" in composition, "frontend composition build marker missing")
    require("loadDzSellerIdentityIntegrity" in composition, "identity runtime is not composed")
    require("if (!isMarketplace && !isSuperadmin) return;" in composition, "identity runtime scope is too broad")


def main() -> None:
    verify_scope()
    verify_tokens()
    verify_api_boundary()
    verify_bot_boundary()
    verify_frontend_boundary()
    print("Stage P2.10A seller/order identity integrity regression: OK")


if __name__ == "__main__":
    main()
