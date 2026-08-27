#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 2.2 aiohttp handler tests."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER_TEST = ROOT / "tests/backend/test_aiohttp_handlers.py"
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
PYTEST_INI = ROOT / "pytest.ini"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PYTEST_HANDLERS_REGRESSION: {message}")


handler_test = HANDLER_TEST.read_text(encoding="utf-8")
dev_requirements = DEV_REQUIREMENTS.read_text(encoding="utf-8")
pytest_ini = PYTEST_INI.read_text(encoding="utf-8")

for marker in (
    "class FakeRequest",
    "async def json",
    "test_session_context_uses_verified_identity_not_client_role_claims",
    "test_session_context_rejects_invalid_telegram_auth_before_seller_lookup",
    "test_verify_seller_treats_frontend_seller_id_only_as_server_resolved_hint",
    "test_send_order_rejects_invalid_auth_before_database_access",
    "test_send_order_rejects_invalid_checkout_id_before_database_access",
    "test_send_order_aggregates_exact_sku_and_uses_server_price_authority",
    "test_send_order_blocks_insufficient_exact_sku_before_checkout_rpc",
    "class CheckoutSupabase",
    '"reused": True',
    '"price": 1',
    '"seller_id": "attacker-shop"',
    'assert rpc_item["qty"] == 3',
    'assert str(rpc_item["size"]).casefold() == "m"',
    'assert str(rpc_item["color"]).casefold() == "чёрный"',
    'assert "price" not in rpc_item',
    'assert "seller_id" not in rpc_item',
):
    require(marker in handler_test, f"handler test marker missing: {marker!r}")

for marker in (
    "pytest==9.1.1",
    "pytest-asyncio==1.4.0",
):
    require(marker in dev_requirements, f"existing pytest foundation missing: {marker!r}")

require(
    "pytest-aiohttp" not in dev_requirements.lower(),
    "Tooling 2.2 must not add pytest-aiohttp when direct async handler tests are sufficient",
)
require(
    "asyncio_mode = strict" in pytest_ini,
    "pytest asyncio strict mode is required",
)

for forbidden in (
    "aiohttp.ClientSession(",
    "requests.",
    "httpx.",
    "https://afuqlhopqxuxiyrmckwo.supabase.co",
    "https://nevo-api.twc1.net",
    "https://sella-chi.vercel.app",
    "SUPABASE_SERVICE_ROLE_KEY",
    "Bearer eyJ",
):
    require(
        forbidden not in handler_test,
        f"handler tests contain live network/credential material: {forbidden!r}",
    )

require(
    "monkeypatch.setattr(api_module, \"supabase\", fake_supabase)" in handler_test,
    "successful send-order handler path must use a local fake Supabase client",
)
require(
    "fake_supabase.checkout_rpc_calls == []" in handler_test,
    "insufficient-stock path must prove checkout RPC is not reached",
)

print(
    "TOOLING_PYTEST_HANDLERS_REGRESSION_OK: session-context, verify-seller and send-order "
    "handler boundaries are covered with strict asyncio tests; client identity/role/price/seller "
    "claims are not authoritative; exact-SKU aggregation and insufficient-stock blocking are "
    "verified through local fakes only; database canonicalization/finality remains an RPC concern; "
    "no live database, Telegram or HTTP traffic is introduced."
)
