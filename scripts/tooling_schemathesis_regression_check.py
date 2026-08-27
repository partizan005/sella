#!/usr/bin/env python3
"""Tooling 5.2: guard Schemathesis as a local-only safe-contract test layer."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQ = ROOT / "requirements-contract.txt"
TEST = ROOT / "tests/backend/test_schemathesis_contract.py"
OPENAPI = ROOT / "openapi/dz-api-safe.openapi.json"
MANIFEST = ROOT / "tooling/api-contract-surface.json"
PROD_REQ = ROOT / "requirements.txt"
DEV_REQ = ROOT / "requirements-dev.txt"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_SCHEMATHESIS_REGRESSION: {message}")


requirements = REQ.read_text(encoding="utf-8")
test_source = TEST.read_text(encoding="utf-8")
openapi = json.loads(OPENAPI.read_text(encoding="utf-8"))
manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

require("schemathesis==4.25.0" in requirements, "Schemathesis pin drifted")
require("-r requirements-dev.txt" in requirements, "contract tooling must reuse dev/test dependencies")
require("schemathesis" not in PROD_REQ.read_text(encoding="utf-8").lower(), "Schemathesis entered production requirements")
require("schemathesis" not in DEV_REQ.read_text(encoding="utf-8").lower(), "Schemathesis must remain isolated from core pytest requirements")

# Current Schemathesis v4 intentionally has no aiohttp in-process transport.
# The DZ contract harness therefore binds a real aiohttp server to ephemeral loopback only.
for marker in (
    "schemathesis.openapi.from_path",
    'host="127.0.0.1"',
    "port=0",
    "web.Application(",
    "case.call_and_validate(base_url=contract_server)",
    "api_module.health_live",
    "api_module.health",
    "api_module.public_catalog",
    "control_plane.public_home",
    "api_module.session_context",
    "api_module.verify_seller",
    "api_module.seller_products",
    "readiness.register_api_readiness",
    "ContractSupabase",
    "_fake_parse_and_verify_init_data",
    "isinstance(value, str)",
    'sys.modules["observability"] = importlib.import_module("bot.observability")',
    'monkeypatch.setattr(api_module, "_local_check_rate_limit"',
    "HealthCheck.function_scoped_fixture",
):
    require(marker in test_source, f"required local harness marker missing: {marker}")

for forbidden in (
    "schemathesis.openapi.from_url",
    "schemathesis.from_aiohttp",
    "api_module.app",
    "run_api()",
    "sys.path.append",
    "sys.path.insert",
    "X-Telegram-Init-Data",
    "nevo-api.twc1.net",
    "partizan005-sella",
    "sella-chi.vercel.app",
    "supabase.co",
    "/payments/platega/callback",
    "/telegram/dz-seller/webhook",
    "/send-order",
    "/add-product",
    "/update-product",
    "/delete-product",
    "/control/home/banners/save",
    "/control/media/upload",
):
    require(forbidden not in test_source, f"forbidden contract-test surface detected: {forbidden}")

require("self.owner.reads.append(self.name)" in test_source, "fake Supabase read trace missing")
require("RPC access is forbidden" in test_source, "fake Supabase must fail closed on RPC")
require("unexpected Supabase capability" in test_source, "fake Supabase must fail closed on unknown capability")
require("app.on_startup" not in test_source, "production startup workers must not run in contract harness")
require("app.on_cleanup" not in test_source, "production cleanup workers must not be copied into contract harness")
require(
    "HealthCheck.function_scoped_fixture" in test_source,
    "shared local server fixture must explicitly acknowledge Hypothesis lifecycle",
)
require(
    'monkeypatch.setattr(api_module, "_local_check_rate_limit"' in test_source,
    "shared generated examples must not accumulate local pre-auth throttling state",
)

# The two buyer discovery reads are intentionally public. Authenticated safe reads
# receive Telegram initData in the JSON body, not through a fake global header.
for path in ("/public-catalog", "/public/home"):
    operation = openapi["paths"][path]["get"]
    require("security" not in operation, f"public read incorrectly requires auth: {path}")
require(
    "TelegramInitDataHeader" not in (openapi.get("components", {}).get("securitySchemes", {}) or {}),
    "obsolete Telegram header security scheme returned",
)

allowed = set(manifest.get("schemathesis_allowed") or [])
require(len(allowed) == 8, f"safe Schemathesis allowlist drifted: {len(allowed)}")
contracted = {
    f"{method.upper()} {path}"
    for path, item in (openapi.get("paths") or {}).items()
    for method, operation in item.items()
    if method.lower() in {"get", "post", "put", "patch", "delete", "head"}
    and isinstance(operation, dict)
    and operation.get("x-dz-schemathesis-allowed") is True
}
require(contracted == allowed, "OpenAPI Schemathesis subset no longer matches manifest")
require(openapi.get("x-dz-production-fuzzing") is False, "production fuzzing flag changed")
require(openapi.get("x-dz-execution-policy") == "local_fake_only", "execution policy changed")
require(not (allowed & set(manifest["risk_groups"]["mutation"])), "mutation route entered Schemathesis allowlist")
require(not (allowed & set(manifest["risk_groups"]["webhook"])), "webhook route entered Schemathesis allowlist")

print(
    "TOOLING_SCHEMATHESIS_REGRESSION_OK: Schemathesis 4.25.0 isolated; "
    "real aiohttp handlers run only on ephemeral 127.0.0.1 with fake Supabase; "
    "public reads are unauthenticated, auth reads use JSON-body initData, shared "
    "Hypothesis fixture lifecycle is explicit and throttling state is disabled; "
    "8 safe operations allowed; production, mutation and webhook fuzzing forbidden."
)
