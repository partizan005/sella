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
FASTAPI_RATE_LIMIT = ROOT / "bot/fastapi_rate_limit.py"
FASTAPI_SAFE_READS = ROOT / "bot/fastapi_safe_reads.py"
FASTAPI_READ_SERVICE = ROOT / "bot/fastapi_read_service.py"
FASTAPI_ACCOUNT_READS = ROOT / "bot/fastapi_account_reads.py"
FASTAPI_ACCOUNT_READ_SERVICE = ROOT / "bot/fastapi_account_read_service.py"
FASTAPI_REVIEW_READS = ROOT / "bot/fastapi_review_reads.py"
FASTAPI_REVIEW_READ_SERVICE = ROOT / "bot/fastapi_review_read_service.py"
FASTAPI_ADMIN_READS = ROOT / "bot/fastapi_admin_reads.py"
FASTAPI_ADMIN_READ_SERVICE = ROOT / "bot/fastapi_admin_read_service.py"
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
fastapi_rate_limit = text(FASTAPI_RATE_LIMIT)
fastapi_safe_reads = text(FASTAPI_SAFE_READS)
fastapi_read_service = text(FASTAPI_READ_SERVICE)
fastapi_account_reads = text(FASTAPI_ACCOUNT_READS)
fastapi_account_read_service = text(FASTAPI_ACCOUNT_READ_SERVICE)
fastapi_review_reads = text(FASTAPI_REVIEW_READS)
fastapi_review_read_service = text(FASTAPI_REVIEW_READ_SERVICE)
fastapi_admin_reads = text(FASTAPI_ADMIN_READS)
fastapi_admin_read_service = text(FASTAPI_ADMIN_READ_SERVICE)
seller_webhook_core = text(SELLER_WEBHOOK_CORE)
fastapi_seller_webhook = text(FASTAPI_SELLER_WEBHOOK)
platega_callback_core = text(PLATEGA_CALLBACK_CORE)
fastapi_platega_webhook = text(FASTAPI_PLATEGA_WEBHOOK)
platega_reconciliation = text(PLATEGA_RECONCILIATION)
surface = json.loads(text(SURFACE))
status = json.loads(text(STATUS))

require("fastapi==0.141.0" in requirements, "audited FastAPI pin changed")
require("uvicorn==0.52.0" in requirements, "audited Uvicorn pin changed")
require('"api": BASE_DIR / "api_server.py"' in runtime, "production API switched before parity gate")
require('"bot": BASE_DIR / "bot_service.py"' in runtime, "polling bot runtime contract changed")

canonical = set(surface.get("canonical_operations") or [])
native = set(status.get("native_operations") or [])
expected_native = {
    "GET /health/live",
    "GET /health",
    "GET /health/ready",
    "GET /public-catalog",
    "GET /public/home",
    "GET /share/product/{id}",
    "GET /share/shop/{slug}",
    "POST /control/home/banners/list",
    "POST /favorites/list",
    "POST /my-orders",
    "POST /payments/platega/callback",
    "POST /reviews/check",
    "POST /reviews/eligibility",
    "POST /reviews/public",
    "POST /seller-analytics",
    "POST /seller-orders",
    "POST /seller-product-variants",
    "POST /seller-products",
    "POST /seller-profile",
    "POST /session-context",
    "POST /shop-subscriptions/status",
    "POST /superadmin-data",
    "POST /telegram/dz-seller/webhook",
    "POST /verify-seller",
}
require(len(canonical) == 45, "canonical route inventory drifted")
require((surface.get("counts") or {}).get("canonical_operations_total") == 45, "canonical route target drifted")
require(len(surface.get("middleware_tombstones") or []) == 3, "legacy tombstone inventory drifted")
require(native <= canonical, f"non-canonical native operations declared: {sorted(native - canonical)}")
require(native == expected_native, "F4.4 native operation set drifted")
require(status.get("production_authority") is False, "migration marked production-authoritative too early")

sources = (
    ("fastapi_server.py", foundation),
    ("fastapi_runtime_config.py", fastapi_config),
    ("fastapi_http_policy.py", fastapi_policy),
    ("fastapi_security.py", fastapi_security),
    ("fastapi_observability.py", fastapi_observability),
    ("fastapi_workers.py", fastapi_workers),
    ("fastapi_rate_limit.py", fastapi_rate_limit),
    ("fastapi_safe_reads.py", fastapi_safe_reads),
    ("fastapi_read_service.py", fastapi_read_service),
    ("fastapi_account_reads.py", fastapi_account_reads),
    ("fastapi_account_read_service.py", fastapi_account_read_service),
    ("fastapi_review_reads.py", fastapi_review_reads),
    ("fastapi_review_read_service.py", fastapi_review_read_service),
    ("fastapi_admin_reads.py", fastapi_admin_reads),
    ("fastapi_admin_read_service.py", fastapi_admin_read_service),
    ("fastapi_dz_seller_webhook.py", fastapi_seller_webhook),
    ("fastapi_platega_webhook.py", fastapi_platega_webhook),
    ("dz_seller_webhook_core.py", seller_webhook_core),
    ("platega_callback_core.py", platega_callback_core),
)
for source_name, source in sources:
    require("from aiohttp" not in source and "import aiohttp" not in source, f"{source_name} imported aiohttp")

for source_name, source in (
    ("fastapi_server.py", foundation),
    ("fastapi_rate_limit.py", fastapi_rate_limit),
    ("fastapi_safe_reads.py", fastapi_safe_reads),
    ("fastapi_read_service.py", fastapi_read_service),
    ("fastapi_account_reads.py", fastapi_account_reads),
    ("fastapi_account_read_service.py", fastapi_account_read_service),
    ("fastapi_review_reads.py", fastapi_review_reads),
    ("fastapi_review_read_service.py", fastapi_review_read_service),
    ("fastapi_admin_reads.py", fastapi_admin_reads),
    ("fastapi_admin_read_service.py", fastapi_admin_read_service),
):
    require("import api" not in source and "from api" not in source, f"{source_name} imported legacy api.py")

require("FastAPI(" in foundation, "FastAPI application factory missing")
for path in ("/health/live", "/health", "/health/ready"):
    require(f'"{path}"' in foundation, f"canonical FastAPI route missing: {path}")
require("register_fastapi_safe_reads" in foundation, "F4.1 safe-read registrar not mounted")
require("register_fastapi_account_reads" in foundation, "F4.2 account-read registrar not mounted")
require("register_fastapi_review_reads" in foundation, "F4.3 review-read registrar not mounted")
require("register_fastapi_admin_reads" in foundation, "F4.4 admin-read registrar not mounted")
for path in ("/public-catalog", "/public/home", "/session-context", "/verify-seller", "/seller-products"):
    require(f'"{path}"' in fastapi_safe_reads, f"F4.1 native safe read missing: {path}")
for path in ("/favorites/list", "/shop-subscriptions/status", "/my-orders", "/seller-orders", "/seller-product-variants", "/seller-profile"):
    require(f'"{path}"' in fastapi_account_reads, f"F4.2 native account read missing: {path}")
for path in ("/reviews/check", "/reviews/eligibility", "/reviews/public", "/seller-analytics"):
    require(f'"{path}"' in fastapi_review_reads, f"F4.3 native review/analytics read missing: {path}")
for path in ("/control/home/banners/list", "/superadmin-data"):
    require(f'"{path}"' in fastapi_admin_reads, f"F4.4 native admin read missing: {path}")
for prefix in ("/share/product/", "/share/shop/"):
    require(prefix in fastapi_policy, f"native share redirect missing: {prefix}")

require("external_lifecycle_enabled: bool = False" in foundation, "external side-effect gate is not fail-closed by default")
require("runtime_lifecycle_enabled: bool = False" in foundation, "housekeeping side-effect gate is not fail-closed by default")
require("PRODUCTION_AUTHORITY = False" in foundation and '"production_authority": PRODUCTION_AUTHORITY' in foundation, "migration lost non-authoritative guard")
require('MIGRATION_PHASE = "admin-read-surface"' in foundation and 'FASTAPI_FOUNDATION_VERSION = "FAPI.4.4"' in foundation and "NATIVE_ROUTE_COUNT = 24" in foundation, "F4.4 runtime markers drifted")

legacy_version = re.search(r'^API_VERSION = "([^"]+)"', legacy_api, re.MULTILINE)
new_version = re.search(r'^API_VERSION = "([^"]+)"', fastapi_config, re.MULTILINE)
require(legacy_version is not None and new_version is not None and legacy_version.group(1) == new_version.group(1), "API version drifted between aiohttp and FastAPI")
require("MAX_PRODUCT_VARIANTS = 200" in legacy_api and "MAX_PRODUCT_VARIANTS = 200" in fastapi_config, "product variant limit parity drifted")
require("DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in legacy_api and "DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in fastapi_policy, "generic request body cap parity drifted")
for path in ("/subscription-invoice", "/subscription-status", "/subscription-renewal"):
    require(path in legacy_server and path in fastapi_policy, f"tombstone missing: {path}")

require("hmac.compare_digest" in fastapi_security, "FastAPI Telegram signature comparison must be constant-time")
require('INIT_DATA_MAX_AGE_SECONDS = 86400' in fastapi_security, "Telegram initData replay window drifted")
require("secrets.compare_digest" in fastapi_seller_webhook, "DZ Seller webhook secret comparison must be constant-time")

readiness = text(ROOT / "bot/readiness.py")
fastapi_readiness = text(ROOT / "bot/fastapi_readiness.py")
require("asyncio.to_thread(self._database_query)" in readiness, "readiness database probe lost thread offload")
require('DATABASE_CHECK_TABLE = "nevo_runtime_leases"' in readiness, "readiness database authority drifted")
require("create_server_supabase_client" in fastapi_readiness, "FastAPI readiness server Supabase factory missing")

require("StarletteIntegration" in fastapi_observability and "FastApiIntegration" in fastapi_observability and "AsyncioIntegration" in fastapi_observability, "FastAPI Sentry integration set drifted")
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
    require(privacy_guard in fastapi_observability, f"Sentry privacy guard missing: {privacy_guard}")

for rpc_name in ("nevo_release_expired_reservations", "nevo_cleanup_rate_limits", "nevo_cleanup_online_users"):
    require(rpc_name in fastapi_workers, f"FastAPI worker RPC missing: {rpc_name}")
require(fastapi_workers.count("asyncio.to_thread") >= 3, "FastAPI worker blocking I/O offload drifted")
require("FastAPIBackgroundWorkers" in foundation, "FastAPI worker lifecycle missing")

require("install_seller_runtime" in legacy_seller_webhook and "install_seller_runtime" in fastapi_seller_webhook, "seller transports do not share runtime/payment installer")
for installer in ("install_payment_checkout", "install_payment_selector", "install_stars_checkout"):
    require(installer in seller_webhook_core, f"seller core missing {installer}")
require(seller_webhook_core.index("install_payment_checkout") < seller_webhook_core.index("install_payment_selector") < seller_webhook_core.index("install_stars_checkout"), "seller payment installer order drifted")
require("feed_raw_update" in fastapi_seller_webhook and "emit_startup" in fastapi_seller_webhook and "emit_shutdown" in fastapi_seller_webhook, "aiogram FastAPI lifecycle/dispatch parity missing")

require("process_platega_callback" in legacy_platega_webhook and "process_platega_callback" in fastapi_platega_webhook, "Platega transports do not share callback authority")
for guard in ("PlategaConfig.from_env", "PlategaClient(config)", "get_transaction(transaction_id)", "dz_finalize_platega_transaction", "asyncio.to_thread"):
    require(guard in platega_callback_core, f"Platega callback guard missing: {guard}")
require("run_platega_reconciliation_loop" in foundation and "if external_lifecycle_enabled:" in foundation, "Platega reconciliation is not lifecycle-gated")
require("asyncio.to_thread" in platega_reconciliation, "Platega reconciliation lost blocking-I/O offload")

require("nevo_consume_rate_limit" in fastapi_rate_limit, "distributed rate-limit RPC missing")
require("asyncio.to_thread" in fastapi_rate_limit, "distributed rate-limit RPC is blocking ASGI")
for module_name, source in (
    ("safe", fastapi_safe_reads),
    ("account", fastapi_account_reads),
    ("review", fastapi_review_reads),
):
    require("asyncio.to_thread" in source and "run_with_client_sync" in source, f"{module_name}-read Supabase calls are not consistently offloaded")
require("shared_read_limiter" in foundation and foundation.count('"rate_limiter": shared_read_limiter') == 1, "read surfaces do not share one limiter instance")
require("normalize_optional_seller_id_hint" in fastapi_read_service and "isinstance(value, bool)" in fastapi_read_service, "seller-id strict type guard missing")
require("resolve_seller_for_user_sync" in fastapi_account_read_service, "seller account reads lost backend ownership resolution")
require("BUYER_ORDER_FIELDS" in fastapi_account_read_service and "SELLER_ORDER_FIELDS" in fastapi_account_read_service, "order field allowlist missing")

require('.eq("buyer_telegram_id", str(buyer_telegram_id))' in fastapi_review_read_service, "review buyer ownership filter missing")
require("COMPLETED_ORDER_STATUSES" in fastapi_review_read_service and "eligible_orders" in fastapi_review_read_service, "verified review eligibility authority drifted")
require('"buyer_telegram_id":' not in fastapi_review_read_service, "public review payload exposes buyer Telegram id")
require("_public_review_row" in fastapi_review_read_service and '"verified_purchase": bool' in fastapi_review_read_service, "public review sanitization missing")
require("_public_product_is_published" in fastapi_review_read_service and "_public_seller_is_available" in fastapi_review_read_service, "public review visibility gates missing")
require("resolve_seller_for_user_sync" in fastapi_review_read_service and "seller_analytics_sync" in fastapi_review_read_service, "seller analytics ownership recheck missing")
require("_is_cancelled_order_status" in fastapi_review_read_service and '"active_orders"' in fastapi_review_read_service, "seller analytics canceled-order contract drifted")

require("asyncio.to_thread" in fastapi_admin_reads and "run_with_client_sync" in fastapi_admin_reads, "admin-read Supabase calls are not consistently offloaded")
require("ADMIN_CHAT_ID" in fastapi_admin_reads and "parse_and_verify_init_data" in fastapi_admin_reads, "admin Telegram authority missing")
require("control_home_list_sync" in fastapi_admin_read_service and "HOME_BANNER_LIMIT = 3" in fastapi_admin_read_service, "Control Plane 3-slot read contract drifted")
require("nevo_online_user_count" in fastapi_admin_read_service and "blocked" in fastapi_admin_read_service and "rejected" in fastapi_admin_read_service, "superadmin read contracts drifted")

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=24/45 admin_reads=ready side-effects=gated")
