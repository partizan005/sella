#!/usr/bin/env python3
"""Guard the canonical DZ runtime namespace while legacy cutover debt is isolated."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(r"(?i)nevo")

# These modules are already canonical DZ runtime and must never regress.
EXACT_FILES = (
    "bot/audit_log_service.py",
    "bot/dz_db_contract.py",
    "bot/api_server.py",
    "bot/bot_service.py",
    "bot/readiness.py",
)
GLOBS = (
    "bot/fastapi_*.py",
    "bot/dz_*.py",
)

# Explicitly unresolved compatibility debt. The final purge gate removes this
# allowlist entirely after FastAPI reaches 45/45 and replaces the legacy API.
LEGACY_DEBT = {
    "bot/api.py",
    "bot/bot.py",
    "bot/control_plane.py",
    "bot/legacy_brand_bridge.py",
    "webapp/css/nevo-control-plane.css",
    "webapp/css/nevo-native-admin.css",
    "webapp/css/nevo-native-cart-checkout.css",
    "webapp/css/nevo-native-catalog-product.css",
    "webapp/css/nevo-native-core.css",
    "webapp/css/nevo-native-home-search.css",
    "webapp/css/nevo-native-superadmin.css",
    "webapp/css/nevo-reference-final.css",
    "webapp/js/nevo-icons.js",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"DZ_REBRAND_REGRESSION: {message}")


def canonical_files() -> list[Path]:
    found: set[Path] = set()
    for relative in EXACT_FILES:
        path = ROOT / relative
        require(path.is_file(), f"missing canonical runtime file: {relative}")
        found.add(path)
    for pattern in GLOBS:
        found.update(path for path in ROOT.glob(pattern) if path.is_file())
    return sorted(found)


def main() -> None:
    offenders = []
    for path in canonical_files():
        text = path.read_text(encoding="utf-8")
        if FORBIDDEN.search(text) or FORBIDDEN.search(path.as_posix()):
            offenders.append(path.relative_to(ROOT).as_posix())
    require(not offenders, f"legacy brand leaked into canonical runtime: {offenders}")

    contract = (ROOT / "bot/dz_db_contract.py").read_text(encoding="utf-8")
    for token in (
        "dz_append_audit_log",
        "dz_consume_rate_limit",
        "dz_create_checkout_reservation",
        "dz_transition_order_status",
        "dz_replace_product_variants",
        "dz_register_media_asset",
        "dz_claim_runtime_lease",
        "dz_renew_runtime_lease",
        "dz_release_runtime_lease",
        "dz_runtime_leases",
        "dz_bot_ui_settings",
        "DZ_ERROR:",
    ):
        require(token in contract, f"missing DZ contract token: {token}")

    api_server = (ROOT / "bot/api_server.py").read_text(encoding="utf-8")
    require('service="dz-api"' in api_server, "legacy API service identity returned")
    require('request["dz_telegram_id"]' in api_server, "legacy request key returned")
    require(
        "from legacy_brand_bridge import install_aiohttp_telegram_branding" in api_server,
        "legacy outbound branding bridge is not isolated",
    )

    bot_service = (ROOT / "bot/bot_service.py").read_text(encoding="utf-8")
    require('BOT_TARGET_ENV = "DZ_BOT_TARGET"' in bot_service, "legacy bot target env returned")

    dz_brand = (ROOT / "bot/dz_brand.py").read_text(encoding="utf-8")
    require("legacy_brand_bridge" not in dz_brand, "canonical DZ brand module depends on legacy bridge")

    print(
        "DZ_REBRAND_RUNTIME_OK canonical_runtime=clean "
        f"legacy_debt={len(LEGACY_DEBT)} final_zero_gate=pending"
    )


if __name__ == "__main__":
    main()
