#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 2.3 payment service tests."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAYMENT_TEST = ROOT / "tests/backend/test_payment_services.py"
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
PROD_REQUIREMENTS = ROOT / "requirements.txt"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PYTEST_PAYMENTS_REGRESSION: {message}")


payment_test = PAYMENT_TEST.read_text(encoding="utf-8")
dev_requirements = DEV_REQUIREMENTS.read_text(encoding="utf-8")
prod_requirements = PROD_REQUIREMENTS.read_text(encoding="utf-8")

for marker in (
    "test_stars_payload_round_trip_is_uuid_bound",
    "test_stars_open_order_revalidation_fails_closed",
    "test_stars_finalize_uses_only_trusted_finalizer_and_charge_identity",
    "test_stars_finalize_rejects_missing_charge_before_database_call",
    "test_stars_finalize_rejects_database_identity_mismatch",
    "test_stars_precheckout_revalidates_server_price_before_approval",
    "test_stars_precheckout_approves_only_matching_order_seller_and_amount",
    "test_platega_quote_catalog_is_server_owned_and_fee_consistent",
    "test_platega_pending_checkout_reuse_requires_provider_ledger_match",
    "test_platega_provider_amount_mismatch_fails_closed_before_reuse",
    "test_platega_canceled_provider_state_uses_trusted_finalizer_then_allows_new_checkout",
    "test_platega_ambiguous_create_is_never_blindly_retried",
    "test_platega_reconciliation_missing_credentials_disables_before_database_access",
    "test_platega_reconciliation_pending_provider_state_never_finalizes_locally",
    "test_platega_reconciliation_confirmed_state_finalizes_only_after_full_match",
    "test_platega_reconciliation_provider_payload_mismatch_never_mutates_database",
):
    require(marker in payment_test, f"payment test missing: {marker!r}")

for marker in (
    '"dz_finalize_telegram_stars_payment"',
    '"p_telegram_payment_charge_id"',
    '"p_amount": 9000',
    '"p_currency": "XTR"',
    '"price_amount", 1',
    '"provider", "platega"',
    '"payment_method"] == 2',
    '"amount"] == Decimal("9124.42")',
    '"PENDING provider state must not finalize"',
    '"blind retry is blocked"',
    'finalize_calls == []',
):
    require(marker in payment_test, f"payment authority marker missing: {marker!r}")

for forbidden in (
    "aiohttp.ClientSession(",
    "requests.",
    "httpx.",
    "https://afuqlhopqxuxiyrmckwo.supabase.co",
    "https://nevo-api.twc1.net",
    "https://sella-chi.vercel.app",
    "PLATEGA_SECRET=",
    "PLATEGA_MERCHANT_ID=",
    "SUPABASE_SERVICE_ROLE_KEY=",
    "Bearer eyJ",
):
    require(
        forbidden not in payment_test,
        f"payment tests contain live network/credential material: {forbidden!r}",
    )

for marker in (
    "pytest==9.1.1",
    "pytest-asyncio==1.4.0",
    "pytest-cov==7.1.0",
):
    require(marker in dev_requirements, f"pytest foundation missing: {marker!r}")

for forbidden in ("pytest", "pytest-asyncio", "pytest-cov", "coverage"):
    require(
        forbidden not in prod_requirements.lower(),
        f"development dependency leaked into production requirements: {forbidden}",
    )

require(
    'raise AssertionError("PENDING provider state must not finalize")' in payment_test,
    "PENDING reconciliation path must prove no DB finalization",
)
require(
    "len(platega.create_calls) == 1" in payment_test,
    "ambiguous Platega POST must prove no automatic retry",
)
require(
    "supabase.calls == []" in payment_test,
    "missing Stars charge must prove DB finalizer is not reached",
)

print(
    "TOOLING_PYTEST_PAYMENTS_REGRESSION_OK: Stars and Platega service boundaries are covered "
    "without reimplementing PostgreSQL finality; Telegram charge identity, XTR price authority, "
    "Platega server-owned quotes, provider-authoritative pending reuse, no-blind-retry semantics "
    "and reconciliation fail-closed behavior are exercised with local fakes only."
)
