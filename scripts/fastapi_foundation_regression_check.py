#!/usr/bin/env python3
"""Guard FastAPI migration progress and forbid premature production cutover."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
RUNTIME = ROOT / "bot/runtime_entrypoint.py"
LEGACY_API = ROOT / "bot/api.py"
LEGACY_SERVER = ROOT / "bot/api_server.py"
LEGACY_SELLER_WEBHOOK = ROOT / "bot/dz_seller_webhook.py"
LEGACY_PLATEGA_WEBHOOK = ROOT / "bot/platega_webhook.py"
FOUNDATION = ROOT / "bot/fastapi_server.py"
FASTAPI_CONFIG = ROOT / "bot/fastapi_runtime_config.py"
FASTAPI_POLICY = ROOT / "bot/fastapi_http_policy.py"
FASTAPI_SECURITY = ROOT / "bot/fastapi_security.py"
FASTAPI_OBSERVABILITY = ROOT / "bot/fastapi_observability.py"
FASTAPI_WORKERS = ROOT / "bot/fastapi_workers.py"
SELLER_WEBHOOK_CORE = ROOT / "bot/dz_seller_webhook_core.py"
FASTAPI_SELLER_WEBHOOK = ROOT / "bot/fastapi_dz_seller_webhook.py"
PLATEGA_CALLBACK_CORE = ROOT / "bot/platega_callback_core.py"
FASTAPI_PLATEGA_WEBHOOK = ROOT / "bot/fastapi_platega_webhook.py"
PLATEGA_RECONCILIATION = ROOT / "bot/platega_reconciliation.py"
SURFACE = ROOT / "tooling/api-contract-surface.json"
STATUS = ROOT / "tooling/fastapi-migration-status.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_FOUNDATION_REGRESSION: {message}")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


requirements = text(REQUIREMENTS)
runtime = text(RUNTIME)
legacy_api = text(LEGACY_API)
legacy_server = text(LEGACY_SERVER)
legacy_seller_webhook = text(LEGACY_SELLER_WEBHOOK)
legacy_platega_webhook = text(LEGACY_PLATEGA_WEBHOOK)
foundation = text(FOUNDATION)
fastapi_config = text(FASTAPI_CONFIG)
fastapi_policy = text(FASTAPI_POLICY)
fastapi_security = text(FASTAPI_SECURITY)
fastapi_observability = text(FASTAPI_OBSERVABILITY)
fastapi_workers = text(FASTAPI_WORKERS)
seller_webhook_core = text(SELLER_WEBHOOK_CORE)
fastapi_seller_webhook = text(FASTAPI_SELLER_WEBHOOK)
platega_callback_core = text(PLATEGA_CALLBACK_CORE)
fastapi_platega_webhook = text(FASTAPI_PLATEGA_WEBHOOK)
platega_reconciliation = text(PLATEGA_RECONCILIATION)
surface = json.loads(text(SURFACE))
status = json.loads(text(STATUS))


require("fastapi==0.141.0" in requirements, "audited FastAPI pin changed")
require("uvicorn==0.52.0" in requirements, "audited Uvicorn pin changed")

# Production remains on the proven aiohttp entrypoint until full parity.
require(
    '"api": BASE_DIR / "api_server.py"' in runtime,
    "production API switched before parity gate",
)
require(
    '"bot": BASE_DIR / "bot_service.py"' in runtime,
    "polling bot runtime contract changed",
)

canonical = set(surface.get("canonical_operations") or [])
native = set(status.get("native_operations") or [])
expected_native = {
    "GET /health/live",
    "GET /health",
    "GET /health/ready",
    "POST /payments/platega/callback",
    "POST /telegram/dz-seller/webhook",
}
require(len(canonical) == 45, "canonical route inventory drifted")
require(
    (surface.get("counts") or {}).get("canonical_operations_total") == 45,
    "canonical route target drifted",
)
require(
    len(surface.get("middleware_tombstones") or []) == 3,
    "legacy tombstone inventory drifted",
)
require(native <= canonical, f"non-canonical native operations declared: {sorted(native - canonical)}")
require(native == expected_native, "F3.4 native operation set drifted")
require(
    status.get("production_authority") is False,
    "migration marked production-authoritative too early",
)

# No new FastAPI/core module may drag aiohttp back into the ASGI runtime.
for source_name, source in (
    ("fastapi_server.py", foundation),
    ("fastapi_runtime_config.py", fastapi_config),
    ("fastapi_http_policy.py", fastapi_policy),
    ("fastapi_security.py", fastapi_security),
    ("fastapi_observability.py", fastapi_observability),
    ("fastapi_workers.py", fastapi_workers),
    ("fastapi_dz_seller_webhook.py", fastapi_seller_webhook),
    ("fastapi_platega_webhook.py", fastapi_platega_webhook),
    ("dz_seller_webhook_core.py", seller_webhook_core),
    ("platega_callback_core.py", platega_callback_core),
):
    require(
        "from aiohttp" not in source and "import aiohttp" not in source,
        f"{source_name} imported aiohttp",
    )

require("FastAPI(" in foundation, "FastAPI application factory missing")
for path in ("/health/live", "/health", "/health/ready"):
    require(f'"{path}"' in foundation, f"canonical FastAPI route missing: {path}")
require(
    "register_fastapi_dz_seller_webhook" in foundation
    and "register_fastapi_platega_webhook" in foundation,
    "FastAPI webhook adapters are not mounted",
)
require(
    "external_lifecycle_enabled: bool = False" in foundation,
    "external side-effect gate is not fail-closed by default",
)
require(
    "runtime_lifecycle_enabled: bool = False" in foundation,
    "housekeeping side-effect gate is not fail-closed by default",
)
require(
    "PRODUCTION_AUTHORITY = False" in foundation
    and '"production_authority": PRODUCTION_AUTHORITY' in foundation,
    "migration lost non-authoritative guard",
)
require(
    'MIGRATION_PHASE = "webhook-lifecycle-foundation"' in foundation
    and 'FASTAPI_FOUNDATION_VERSION = "FAPI.3.4"' in foundation
    and "NATIVE_ROUTE_COUNT = 5" in foundation,
    "F3.4 runtime markers drifted",
)

# Guard exact high-value policy parity while old and new runtimes coexist.
legacy_version = re.search(r'^API_VERSION = "([^"]+)"', legacy_api, re.MULTILINE)
new_version = re.search(r'^API_VERSION = "([^"]+)"', fastapi_config, re.MULTILINE)
require(
    legacy_version is not None
    and new_version is not None
    and legacy_version.group(1) == new_version.group(1),
    "API version drifted between aiohttp and FastAPI",
)
require(
    "MAX_PRODUCT_VARIANTS = 200" in legacy_api
    and "MAX_PRODUCT_VARIANTS = 200" in fastapi_config,
    "product variant limit parity drifted",
)
require(
    "DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in legacy_api
    and "DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in fastapi_policy,
    "generic request body cap parity drifted",
)
require(
    '"https://sella-chi.vercel.app"' in legacy_api
    and 'DEFAULT_ORIGIN = "https://sella-chi.vercel.app"' in fastapi_policy,
    "canonical frontend CORS origin drifted",
)
for path in (
    "/subscription-invoice",
    "/subscription-status",
    "/subscription-renewal",
):
    require(path in legacy_server and path in fastapi_policy, f"tombstone missing: {path}")
for path in ("/public-catalog", "/public/home"):
    require(
        path in legacy_server and path in fastapi_policy,
        f"Telegram-only public gate missing: {path}",
    )

require(
    "hmac.compare_digest" in fastapi_security,
    "FastAPI Telegram signature comparison must be constant-time",
)
require(
    'INIT_DATA_MAX_AGE_SECONDS = 86400' in fastapi_security,
    "Telegram initData replay window drifted",
)
require(
    "secrets.compare_digest" in fastapi_seller_webhook,
    "DZ Seller webhook secret comparison must be constant-time",
)

readiness = text(ROOT / "bot/readiness.py")
fastapi_readiness = text(ROOT / "bot/fastapi_readiness.py")
require(
    "asyncio.to_thread(self._database_query)" in readiness,
    "readiness database probe lost thread offload",
)
require(
    'DATABASE_CHECK_TABLE = "nevo_runtime_leases"' in readiness,
    "readiness database authority drifted",
)
require(
    "create_server_supabase_client" in fastapi_readiness,
    "FastAPI readiness server Supabase factory missing",
)

# F3.3 observability guarantees remain mandatory.
require(
    "StarletteIntegration" in fastapi_observability
    and "FastApiIntegration" in fastapi_observability
    and "AsyncioIntegration" in fastapi_observability,
    "FastAPI Sentry integration set drifted",
)
for privacy_guard in (
    "send_default_pii=False",
    'max_request_body_size="never"',
    "max_breadcrumbs=0",
    "include_local_variables=False",
    "include_source_context=False",
    "auto_enabling_integrations=False",
    "before_send=_core._before_send",
    "before_send_transaction=_core._before_send_transaction",
):
    require(
        privacy_guard in fastapi_observability,
        f"Sentry privacy guard missing: {privacy_guard}",
    )
require(
    "bind_request_context" in fastapi_policy
    and "reset_request_context" in fastapi_policy,
    "FastAPI request-id context inheritance missing",
)

# Housekeeping RPCs retain PostgreSQL authority and blocking SDK work stays off
# the ASGI event loop.
for rpc_name in (
    "nevo_release_expired_reservations",
    "nevo_cleanup_rate_limits",
    "nevo_cleanup_online_users",
):
    require(rpc_name in fastapi_workers, f"FastAPI worker RPC missing: {rpc_name}")
require(
    fastapi_workers.count("asyncio.to_thread") >= 3,
    "FastAPI worker blocking I/O offload drifted",
)
require(
    "FastAPIBackgroundWorkers" in foundation,
    "FastAPI worker lifecycle missing",
)

# Seller payment middleware authority is shared. Both transports may differ,
# but the checkout installer order and bot runtime are defined only in the core.
require(
    "install_seller_runtime" in legacy_seller_webhook
    and "install_seller_runtime" in fastapi_seller_webhook,
    "seller transports do not share the runtime/payment installer",
)
for installer in (
    "install_payment_checkout",
    "install_payment_selector",
    "install_stars_checkout",
):
    require(installer in seller_webhook_core, f"seller core missing {installer}")
require(
    seller_webhook_core.index("install_payment_checkout")
    < seller_webhook_core.index("install_payment_selector")
    < seller_webhook_core.index("install_stars_checkout"),
    "seller payment installer order drifted",
)
require(
    "feed_raw_update" in fastapi_seller_webhook
    and "emit_startup" in fastapi_seller_webhook
    and "emit_shutdown" in fastapi_seller_webhook,
    "aiogram FastAPI lifecycle/dispatch parity missing",
)

# Platega financial authority is one service shared by both HTTP transports.
require(
    "process_platega_callback" in legacy_platega_webhook
    and "process_platega_callback" in fastapi_platega_webhook,
    "Platega transports do not share callback authority",
)
for guard in (
    "PlategaConfig.from_env",
    "PlategaClient(config)",
    "get_transaction(transaction_id)",
    "dz_finalize_platega_transaction",
    "asyncio.to_thread",
):
    require(guard in platega_callback_core, f"Platega callback guard missing: {guard}")
require(
    "run_platega_reconciliation_loop" in foundation
    and "if external_lifecycle_enabled:" in foundation,
    "Platega reconciliation is not lifecycle-gated",
)
require(
    "asyncio.to_thread" in platega_reconciliation,
    "Platega reconciliation lost blocking-I/O offload",
)

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=5/45 webhooks=ready side-effects=gated")
