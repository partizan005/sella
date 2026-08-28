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
FASTAPI_REVIEW_MUTATIONS = ROOT / "bot/fastapi_review_mutations.py"
FASTAPI_REVIEW_MUTATION_SERVICE = ROOT / "bot/fastapi_review_mutation_service.py"
FASTAPI_ADMIN_READS = ROOT / "bot/fastapi_admin_reads.py"
FASTAPI_ADMIN_READ_SERVICE = ROOT / "bot/fastapi_admin_read_service.py"
FASTAPI_BUYER_MUTATIONS = ROOT / "bot/fastapi_buyer_mutations.py"
FASTAPI_BUYER_MUTATION_SERVICE = ROOT / "bot/fastapi_buyer_mutation_service.py"
FASTAPI_SELLER_PROFILE_MUTATIONS = ROOT / "bot/fastapi_seller_profile_mutations.py"
FASTAPI_SELLER_PROFILE_MUTATION_SERVICE = ROOT / "bot/fastapi_seller_profile_mutation_service.py"
FASTAPI_MEDIA_POLICY = ROOT / "bot/fastapi_media_policy.py"
AUDIT_LOG_SERVICE = ROOT / "bot/audit_log_service.py"
SECURITY_SUBJECT_HASH = ROOT / "bot/security_subject_hash.py"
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
fastapi_review_mutations = text(FASTAPI_REVIEW_MUTATIONS)
fastapi_review_mutation_service = text(FASTAPI_REVIEW_MUTATION_SERVICE)
fastapi_admin_reads = text(FASTAPI_ADMIN_READS)
fastapi_admin_read_service = text(FASTAPI_ADMIN_READ_SERVICE)
fastapi_buyer_mutations = text(FASTAPI_BUYER_MUTATIONS)
fastapi_buyer_mutation_service = text(FASTAPI_BUYER_MUTATION_SERVICE)
fastapi_seller_profile_mutations = text(FASTAPI_SELLER_PROFILE_MUTATIONS)
fastapi_seller_profile_mutation_service = text(FASTAPI_SELLER_PROFILE_MUTATION_SERVICE)
fastapi_media_policy = text(FASTAPI_MEDIA_POLICY)
audit_log_service = text(AUDIT_LOG_SERVICE)
security_subject_hash = text(SECURITY_SUBJECT_HASH)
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
    "GET /health", "GET /health/live", "GET /health/ready",
    "GET /public-catalog", "GET /public/home",
    "GET /share/product/{id}", "GET /share/shop/{slug}",
    "POST /control/home/banners/list", "POST /favorites/list",
    "POST /favorites/set", "POST /heartbeat", "POST /my-orders",
    "POST /notification-preferences", "POST /payments/platega/callback",
    "POST /reviews/check", "POST /reviews/delete",
    "POST /reviews/eligibility", "POST /reviews/public",
    "POST /seller-analytics", "POST /seller-orders",
    "POST /seller-product-variants", "POST /seller-products",
    "POST /seller-profile", "POST /session-context",
    "POST /shop-subscriptions/set", "POST /shop-subscriptions/status",
    "POST /submit-review", "POST /superadmin-data",
    "POST /telegram/dz-seller/webhook", "POST /track-event",
    "POST /update-logo", "POST /update-shop", "POST /verify-seller",
}
require(len(canonical) == 45, "canonical route inventory drifted")
require((surface.get("counts") or {}).get("canonical_operations_total") == 45, "canonical route target drifted")
require(len(surface.get("middleware_tombstones") or []) == 3, "legacy tombstone inventory drifted")
require(native <= canonical, f"non-canonical native operations declared: {sorted(native - canonical)}")
require(native == expected_native, "F6.1 native operation set drifted")
require(status.get("production_authority") is False, "migration marked production-authoritative too early")

sources = (
    ("fastapi_server.py", foundation), ("fastapi_runtime_config.py", fastapi_config),
    ("fastapi_http_policy.py", fastapi_policy), ("fastapi_security.py", fastapi_security),
    ("fastapi_observability.py", fastapi_observability), ("fastapi_workers.py", fastapi_workers),
    ("fastapi_rate_limit.py", fastapi_rate_limit), ("fastapi_safe_reads.py", fastapi_safe_reads),
    ("fastapi_read_service.py", fastapi_read_service), ("fastapi_account_reads.py", fastapi_account_reads),
    ("fastapi_account_read_service.py", fastapi_account_read_service),
    ("fastapi_review_reads.py", fastapi_review_reads),
    ("fastapi_review_read_service.py", fastapi_review_read_service),
    ("fastapi_review_mutations.py", fastapi_review_mutations),
    ("fastapi_review_mutation_service.py", fastapi_review_mutation_service),
    ("fastapi_admin_reads.py", fastapi_admin_reads),
    ("fastapi_admin_read_service.py", fastapi_admin_read_service),
    ("fastapi_buyer_mutations.py", fastapi_buyer_mutations),
    ("fastapi_buyer_mutation_service.py", fastapi_buyer_mutation_service),
    ("fastapi_seller_profile_mutations.py", fastapi_seller_profile_mutations),
    ("fastapi_seller_profile_mutation_service.py", fastapi_seller_profile_mutation_service),
    ("fastapi_media_policy.py", fastapi_media_policy),
    ("audit_log_service.py", audit_log_service), ("security_subject_hash.py", security_subject_hash),
    ("fastapi_dz_seller_webhook.py", fastapi_seller_webhook),
    ("fastapi_platega_webhook.py", fastapi_platega_webhook),
    ("dz_seller_webhook_core.py", seller_webhook_core), ("platega_callback_core.py", platega_callback_core),
)
for source_name, source in sources:
    require("from aiohttp" not in source and "import aiohttp" not in source, f"{source_name} imported aiohttp")
for source_name, source in sources:
    if source_name in {"dz_seller_webhook_core.py", "platega_callback_core.py"}:
        continue
    require("import api" not in source and "from api" not in source, f"{source_name} imported legacy api.py")

require("FastAPI(" in foundation, "FastAPI application factory missing")
for path in ("/health/live", "/health", "/health/ready"):
    require(f'"{path}"' in foundation, f"canonical FastAPI route missing: {path}")
for registrar, label in (
    ("register_fastapi_safe_reads", "F4.1"),
    ("register_fastapi_account_reads", "F4.2"),
    ("register_fastapi_review_reads", "F4.3"),
    ("register_fastapi_admin_reads", "F4.4"),
    ("register_fastapi_buyer_mutations", "F5.1"),
    ("register_fastapi_review_mutations", "F5.2"),
    ("register_fastapi_seller_profile_mutations", "F6.1"),
):
    require(registrar in foundation, f"{label} registrar not mounted")
for path in ("/public-catalog", "/public/home", "/session-context", "/verify-seller", "/seller-products"):
    require(f'"{path}"' in fastapi_safe_reads, f"F4.1 native safe read missing: {path}")
for path in ("/favorites/list", "/shop-subscriptions/status", "/my-orders", "/seller-orders", "/seller-product-variants", "/seller-profile"):
    require(f'"{path}"' in fastapi_account_reads, f"F4.2 native account read missing: {path}")
for path in ("/reviews/check", "/reviews/eligibility", "/reviews/public", "/seller-analytics"):
    require(f'"{path}"' in fastapi_review_reads, f"F4.3 native review read missing: {path}")
for path in ("/control/home/banners/list", "/superadmin-data"):
    require(f'"{path}"' in fastapi_admin_reads, f"F4.4 native admin read missing: {path}")
for path in ("/favorites/set", "/shop-subscriptions/set", "/heartbeat", "/notification-preferences", "/track-event"):
    require(f'"{path}"' in fastapi_buyer_mutations, f"F5.1 native mutation missing: {path}")
for path in ("/submit-review", "/reviews/delete"):
    require(f'"{path}"' in fastapi_review_mutations, f"F5.2 native review mutation missing: {path}")
for path in ("/update-shop", "/update-logo"):
    require(f'"{path}"' in fastapi_seller_profile_mutations, f"F6.1 native seller profile mutation missing: {path}")
for prefix in ("/share/product/", "/share/shop/"):
    require(prefix in fastapi_policy, f"native share redirect missing: {prefix}")

require("external_lifecycle_enabled: bool = False" in foundation, "external side-effect gate is not fail-closed by default")
require("runtime_lifecycle_enabled: bool = False" in foundation, "housekeeping side-effect gate is not fail-closed by default")
require("PRODUCTION_AUTHORITY = False" in foundation and '"production_authority": PRODUCTION_AUTHORITY' in foundation, "migration lost non-authoritative guard")
require('MIGRATION_PHASE = "seller-profile-mutations"' in foundation and 'FASTAPI_FOUNDATION_VERSION = "FAPI.6.1"' in foundation and "NATIVE_ROUTE_COUNT = 33" in foundation, "F6.1 runtime markers drifted")

legacy_version = re.search(r'^API_VERSION = "([^"]+)"', legacy_api, re.MULTILINE)
new_version = re.search(r'^API_VERSION = "([^"]+)"', fastapi_config, re.MULTILINE)
require(legacy_version is not None and new_version is not None and legacy_version.group(1) == new_version.group(1), "API version drifted between aiohttp and FastAPI")
require("MAX_PRODUCT_VARIANTS = 200" in legacy_api and "MAX_PRODUCT_VARIANTS = 200" in fastapi_config, "product variant limit parity drifted")
require("DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in legacy_api and "DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024" in fastapi_policy, "generic request body cap parity drifted")
for path in ("/subscription-invoice", "/subscription-status", "/subscription-renewal"):
    require(path in legacy_server and path in fastapi_policy, f"tombstone missing: {path}")

require("hmac.compare_digest" in fastapi_security, "FastAPI Telegram signature comparison must be constant-time")
require("INIT_DATA_MAX_AGE_SECONDS = 86400" in fastapi_security, "Telegram initData replay window drifted")
require("secrets.compare_digest" in fastapi_seller_webhook, "DZ Seller webhook secret comparison must be constant-time")
readiness = text(ROOT / "bot/readiness.py")
fastapi_readiness = text(ROOT / "bot/fastapi_readiness.py")
require("asyncio.to_thread(self._database_query)" in readiness, "readiness database probe lost thread offload")
require('DATABASE_CHECK_TABLE = "nevo_runtime_leases"' in readiness, "readiness database authority drifted")
require("create_server_supabase_client" in fastapi_readiness, "FastAPI readiness server Supabase factory missing")

require("StarletteIntegration" in fastapi_observability and "FastApiIntegration" in fastapi_observability and "AsyncioIntegration" in fastapi_observability, "FastAPI Sentry integration set drifted")
for privacy_guard in ("send_default_pii=False", 'max_request_body_size="never"', "max_breadcrumbs=0", "include_local_variables=False", "include_source_context=False", "auto_enabling_integrations=False", "before_send=_core._before_send", "before_send_transaction=_core._before_send_transaction"):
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
require("subject_hash(scope, subject)" in fastapi_rate_limit, "rate-limit subject hashing is not using shared security helper")
require("resolve_supabase_server_key" in security_subject_hash and "RATE_LIMIT_HASH_SECRET" in security_subject_hash and "hmac.new" in security_subject_hash, "shared HMAC subject hash authority drifted")
for module_name, source in (("safe", fastapi_safe_reads), ("account", fastapi_account_reads), ("review", fastapi_review_reads), ("admin", fastapi_admin_reads), ("buyer-mutation", fastapi_buyer_mutations), ("review-mutation", fastapi_review_mutations), ("seller-profile-mutation", fastapi_seller_profile_mutations)):
    require("asyncio.to_thread" in source and "run_with_client_sync" in source, f"{module_name} Supabase calls are not consistently offloaded")
require("shared_read_limiter" in foundation and foundation.count('"rate_limiter": shared_read_limiter') == 1, "FastAPI surfaces do not share one limiter instance")
require("normalize_optional_seller_id_hint" in fastapi_read_service and "isinstance(value, bool)" in fastapi_read_service, "seller-id strict type guard missing")
require("resolve_seller_for_user_sync" in fastapi_account_read_service, "seller account reads lost backend ownership resolution")
require("BUYER_ORDER_FIELDS" in fastapi_account_read_service and "SELLER_ORDER_FIELDS" in fastapi_account_read_service, "order field allowlist missing")

require('.eq("buyer_telegram_id", str(buyer_telegram_id))' in fastapi_review_read_service, "verified review buyer ownership filter missing")
require("verified_purchase" in fastapi_review_read_service and "COMPLETED_ORDER_STATUSES" in fastapi_review_read_service, "review eligibility authority drifted")
public_review_match = re.search(r"def _public_review_row\(.*?return \{(.*?)\n\s*\}", fastapi_review_read_service, re.DOTALL)
require(public_review_match is not None and "author_name" in public_review_match.group(1) and "buyer_telegram_id" not in public_review_match.group(1), "public review serialization can expose buyer identity")
require("resolve_seller_for_user_sync" in fastapi_review_read_service, "seller analytics ownership recheck missing")
require("ADMIN_CHAT_ID" in fastapi_admin_reads and "str(telegram_id) != str(ADMIN_CHAT_ID)" in fastapi_admin_reads, "single-superadmin Telegram authority drifted")
require("HOME_BANNER_LIMIT = 3" in fastapi_admin_read_service and "nevo_online_user_count" in fastapi_admin_read_service, "admin/control read contract drifted")
for section in ("access", "overview", "sellers", "pending", "orders", "online", "audit"):
    require(f'"{section}"' in fastapi_admin_read_service or f'"{section}"' in fastapi_admin_reads, f"superadmin section missing: {section}")

for authority_filter in ('.eq("telegram_id", str(telegram_id))', '.eq("product_id", product_id)'):
    require(authority_filter in fastapi_buyer_mutation_service, f"buyer mutation identity filter missing: {authority_filter}")
require("nevo_touch_online_user" in fastapi_buyer_mutation_service, "heartbeat RPC authority drifted")
require("type(is_favorite) is not bool" in fastapi_buyer_mutations and "type(subscribed) is not bool" in fastapi_buyer_mutations and 'type(data.get("order_updates_enabled")) is not bool' in fastapi_buyer_mutations, "F5.1 strict boolean guards drifted")
require('f"event-user:{telegram_id}"' in fastapi_buyer_mutations and 'f"event:{telegram_id}:{product_id}:{event_type}"' in fastapi_buyer_mutations and '"deduplicated": True' in fastapi_buyer_mutations, "track-event rate/dedup parity drifted")
require("decision.limited" in fastapi_buyer_mutations and 'f"heartbeat:{telegram_id}"' in fastapi_buyer_mutations, "heartbeat success-on-rate-limit parity drifted")
require("nevo_append_audit_log" in audit_log_service, "audit RPC authority missing")
for audit_guard in ("p_actor_telegram_id", "p_actor_role", "p_seller_id", "p_action", "p_entity_type", "p_entity_id", "p_outcome", "p_request_id", "p_ip_hash", "p_metadata"):
    require(audit_guard in audit_log_service, f"audit RPC field missing: {audit_guard}")
require("sanitize_audit_metadata" in audit_log_service and "_AUDIT_SENSITIVE_KEY_RE" in audit_log_service, "audit metadata sanitization missing")
require('subject_hash("audit-ip", normalized)' in audit_log_service, "audit IP HMAC parity missing")
require('action="buyer.notifications.update"' in fastapi_buyer_mutation_service and "required=False" in fastapi_buyer_mutation_service, "notification preference non-required audit semantics drifted")

for rpc_name in ("nevo_save_verified_review", "nevo_delete_verified_review"):
    require(rpc_name in fastapi_review_mutation_service, f"verified review RPC missing: {rpc_name}")
for param_name in ("p_buyer_telegram_id", "p_order_id", "p_product_id", "p_stars", "p_comment", "p_review_id"):
    require(param_name in fastapi_review_mutation_service, f"verified review RPC parameter missing: {param_name}")
require('f"review-save:{buyer_telegram_id}"' in fastapi_review_mutations and "max_calls=15" in fastapi_review_mutations, "submit-review rate limit parity drifted")
require('f"review-delete:{buyer_telegram_id}"' in fastapi_review_mutations and "max_calls=10" in fastapi_review_mutations, "review-delete rate limit parity drifted")
require("normalize_relation_id" in fastapi_review_mutations and "1 <= stars <= 5" in fastapi_review_mutations and "[:2000]" in fastapi_review_mutations, "verified review input guards drifted")
require('str(buyer_telegram_id)' in fastapi_review_mutations and 'data.get("buyer_telegram_id")' not in fastapi_review_mutations, "verified review buyer identity can be client-controlled")
for code in ("INVALID_REVIEW_TARGET", "INVALID_STARS", "PURCHASE_REQUIRED", "PRODUCT_NOT_IN_ORDER", "REVIEW_NOT_FOUND", "REVIEW_STORAGE"):
    require(code in fastapi_review_mutation_service, f"verified review RPC error mapping missing: {code}")

require(fastapi_seller_profile_mutation_service.count("resolve_seller_for_user_sync") >= 3, "seller profile writes lost ownership re-resolution")
require('f"seller-profile-write:{seller[\'id\']}"' in fastapi_seller_profile_mutations and "max_calls=20" in fastapi_seller_profile_mutations, "seller profile write rate-limit parity drifted")
for action in ("shop.profile_update", "shop.logo_update"):
    require(action in fastapi_seller_profile_mutation_service, f"seller profile audit action missing: {action}")
require(fastapi_seller_profile_mutation_service.count("required=True") >= 2, "seller profile required audit gate missing")
require("slugify_shop_name" in fastapi_seller_profile_mutation_service and "requested_slug" in fastapi_seller_profile_mutation_service and "saved_slug" in fastapi_seller_profile_mutation_service, "seller slug persistence authority drifted")
require("Changes were not persisted" in fastapi_seller_profile_mutation_service and "Logo save was not confirmed" in fastapi_seller_profile_mutation_service, "seller profile write confirmation drifted")
require("owned_media_url" in fastapi_seller_profile_mutation_service and '"shop_logo"' in fastapi_seller_profile_mutation_service, "shop logo ownership guard missing")
for media_guard in ("/storage/v1/object/public/", '"shop_logo": ("products", "shop-logos", "png")', 'seller_prefix = f"sellers/{seller_id}/"', "parsed.query", "parsed.fragment", '".." in object_path.split("/")'):
    require(media_guard in fastapi_media_policy, f"seller media ownership guard missing: {media_guard}")

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=33/45 seller_profile_mutations=ready side-effects=gated")
