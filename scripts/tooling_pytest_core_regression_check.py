#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 2.1 backend pytest foundation."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
PROD_REQUIREMENTS = ROOT / "requirements.txt"
PROD_LOCK = ROOT / "requirements.lock.sha256"
PYTEST_INI = ROOT / "pytest.ini"
COVERAGE_RC = ROOT / ".coveragerc"
GITIGNORE = ROOT / ".gitignore"
CONFTEST = ROOT / "tests/backend/conftest.py"
AUTH_TEST = ROOT / "tests/backend/test_telegram_auth.py"
INVENTORY_TEST = ROOT / "tests/backend/test_inventory_core.py"
CONTRACT_TEST = ROOT / "tests/backend/test_backend_contracts.py"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PYTEST_CORE_REGRESSION: {message}")


def canonical_git_text(value: str) -> str:
    """Normalize checkout EOLs to the LF form stored in the Git blob/lock."""
    return value.replace("\r\n", "\n").replace("\r", "\n")


dev = DEV_REQUIREMENTS.read_text(encoding="utf-8")
prod = PROD_REQUIREMENTS.read_text(encoding="utf-8")
lock = PROD_LOCK.read_text(encoding="utf-8").strip()
pytest_ini = PYTEST_INI.read_text(encoding="utf-8")
coverage_rc = COVERAGE_RC.read_text(encoding="utf-8")
gitignore = GITIGNORE.read_text(encoding="utf-8-sig")
conftest = CONFTEST.read_text(encoding="utf-8")
auth_test = AUTH_TEST.read_text(encoding="utf-8")
inventory_test = INVENTORY_TEST.read_text(encoding="utf-8")
contract_test = CONTRACT_TEST.read_text(encoding="utf-8")

for marker in (
    "-r requirements.txt",
    "pytest==9.1.1",
    "pytest-asyncio==1.4.0",
    "pytest-cov==7.1.0",
    "coverage==7.15.4",
):
    require(marker in dev, f"development dependency marker missing: {marker!r}")

for forbidden in ("pytest", "coverage", "pytest-asyncio", "pytest-cov"):
    require(
        forbidden not in prod.lower(),
        f"development testing dependency leaked into requirements.txt: {forbidden}",
    )

prod_digest = hashlib.sha256(
    canonical_git_text(prod).encode("utf-8")
).hexdigest()
require(
    lock == f"{prod_digest}  requirements.txt",
    "requirements.lock.sha256 no longer matches canonical production requirements",
)

for marker in (
    "testpaths = tests/backend",
    "asyncio_mode = strict",
    "--strict-config",
    "--strict-markers",
):
    require(marker in pytest_ini, f"pytest safety configuration missing: {marker!r}")

for marker in (
    "branch = True",
    "bot.api",
    "bot.dz_seller_plans",
    "show_missing = True",
):
    require(marker in coverage_rc, f"coverage configuration missing: {marker!r}")

for marker in (".coverage", "coverage.xml", "htmlcov/"):
    require(marker in gitignore, f"coverage artifact is not ignored: {marker!r}")

for marker in (
    "class _ForbiddenSupabaseClient",
    "Live Supabase access is forbidden in backend unit tests",
    "SUPABASE_SECRET_KEY",
    "sb_secret_dz_pytest_no_network",
    "supabase_sdk.create_client = fake_create_client",
    'sys.modules.pop("bot.api", None)',
    'importlib.import_module("bot.api")',
    "assert module.supabase is fake_client",
):
    require(marker in conftest, f"fail-closed API loader marker missing: {marker!r}")

for forbidden in (
    "SUPABASE_SERVICE_ROLE_KEY=",
    "BOT_TOKEN=",
    "Bearer eyJ",
    "https://nevo-api.twc1.net",
    "https://sella-chi.vercel.app",
):
    require(
        forbidden not in conftest + auth_test + inventory_test + contract_test,
        f"real credential/network material leaked into backend unit tests: {forbidden!r}",
    )

for marker in (
    "test_valid_telegram_init_data_returns_server_verified_identity",
    "test_tampered_signature_is_rejected",
    "test_stale_telegram_init_data_is_rejected",
    "test_signed_payload_without_user_id_is_rejected",
    "test_malformed_init_data_fails_closed",
):
    require(marker in auth_test, f"Telegram auth test missing: {marker!r}")

for marker in (
    "test_exact_sku_matrix_preserves_zero_stock_and_aggregates_sizes",
    "test_colors_require_explicit_variant_matrix",
    "test_duplicate_exact_variant_is_rejected",
    "test_unknown_color_is_rejected",
    "test_variant_matrix_limit_is_enforced",
):
    require(marker in inventory_test, f"inventory unit test missing: {marker!r}")

for marker in (
    "test_checkout_rpc_errors_map_known_stock_failure_to_conflict",
    "test_unknown_checkout_rpc_error_fails_closed",
    "test_terminal_order_transition_maps_to_reload_conflict",
    "test_authoritative_seller_plan_catalog_has_expected_prices_and_terms",
    "@pytest.mark.asyncio",
    "test_health_live_has_no_database_dependency",
):
    require(marker in contract_test, f"backend safety contract test missing: {marker!r}")

require(
    "requests." not in auth_test + inventory_test + contract_test,
    "backend unit tests must not perform real HTTP requests",
)

print(
    "TOOLING_PYTEST_CORE_REGRESSION_OK: pytest/pytest-asyncio/pytest-cov are dev-only; "
    "production dependency lock remains authoritative across LF/CRLF checkouts; bot.api "
    "imports through a fail-closed Supabase client; Telegram auth, exact-SKU inventory, "
    "error mappings, tariff authority and dependency-free liveness have deterministic unit coverage."
)
