#!/usr/bin/env python3
"""Guard FastAPI F6.2A while preserving every audited F6.1 regression check."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
F61_GUARDS = ROOT / "scripts/fastapi_foundation_regression_f61.py"
FOUNDATION = ROOT / "bot/fastapi_server.py"
ORDER_MUTATIONS = ROOT / "bot/fastapi_order_mutations.py"
ORDER_SERVICE = ROOT / "bot/fastapi_order_mutation_service.py"
ORDER_NOTIFICATIONS = ROOT / "bot/fastapi_order_notifications.py"
STATUS = ROOT / "tooling/fastapi-migration-status.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_FOUNDATION_REGRESSION: {message}")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def patch_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    require(count == 1, f"F6.1 guard patch anchor drifted: {label} count={count}")
    return source.replace(old, new, 1)


# Keep the complete, previously audited F6.1 gate as the base. Only the
# migration-progress constants are advanced in-memory; all other legacy guards
# execute unchanged before F6.2A-specific assertions below.
legacy_source = text(F61_GUARDS)
legacy_source = patch_once(
    legacy_source,
    '    "POST /update-logo", "POST /update-shop", "POST /verify-seller",\n}',
    '    "POST /notify-seller", "POST /send-order", "POST /update-order-status",\n'
    '    "POST /update-logo", "POST /update-shop", "POST /verify-seller",\n}',
    "native-operation-set",
)
legacy_source = patch_once(
    legacy_source,
    'require(native == expected_native, "F6.1 native operation set drifted")',
    'require(native == expected_native, "F6.2A native operation set drifted")',
    "native-operation-message",
)
legacy_source = patch_once(
    legacy_source,
    'require(\'MIGRATION_PHASE = "seller-profile-mutations"\' in foundation and \'FASTAPI_FOUNDATION_VERSION = "FAPI.6.1"\' in foundation and "NATIVE_ROUTE_COUNT = 33" in foundation, "F6.1 runtime markers drifted")',
    'require(\'MIGRATION_PHASE = "order-mutations"\' in foundation and \'FASTAPI_FOUNDATION_VERSION = "FAPI.6.2"\' in foundation and "NATIVE_ROUTE_COUNT = 36" in foundation, "F6.2A runtime markers drifted")',
    "runtime-markers",
)
legacy_source = patch_once(
    legacy_source,
    'print("FASTAPI_FOUNDATION_REGRESSION: PASS native=33/45 seller_profile_mutations=ready side-effects=gated")',
    'print("FASTAPI_FOUNDATION_REGRESSION: BASE_PASS native=36/45 f61_guards=preserved")',
    "base-pass-message",
)
exec(
    compile(legacy_source, str(F61_GUARDS), "exec"),
    {"__name__": "__main__", "__file__": str(F61_GUARDS)},
)

foundation = text(FOUNDATION)
order_mutations = text(ORDER_MUTATIONS)
order_service = text(ORDER_SERVICE)
order_notifications = text(ORDER_NOTIFICATIONS)
status = json.loads(text(STATUS))

expected_new_operations = {
    "POST /notify-seller",
    "POST /send-order",
    "POST /update-order-status",
}
native = set(status.get("native_operations") or [])
require(status.get("stage") == "FastAPI F6.2A", "migration status stage marker drifted")
require(status.get("production_authority") is False, "F6.2A marked production-authoritative too early")
require(status.get("canonical_route_target") == 45, "canonical route target drifted")
require(len(native) == 36, f"F6.2A native operation count drifted: {len(native)}")
require(expected_new_operations <= native, "F6.2A native order operations missing")

require("register_fastapi_order_mutations" in foundation, "F6.2A registrar not mounted")
require('MIGRATION_PHASE = "order-mutations"' in foundation, "F6.2A migration phase drifted")
require('FASTAPI_FOUNDATION_VERSION = "FAPI.6.2"' in foundation, "F6.2A foundation version drifted")
require("NATIVE_ROUTE_COUNT = 36" in foundation, "F6.2A native route counter drifted")
require("PRODUCTION_AUTHORITY = False" in foundation, "F6.2A production authority guard drifted")

for source_name, source in (
    ("fastapi_order_mutations.py", order_mutations),
    ("fastapi_order_mutation_service.py", order_service),
    ("fastapi_order_notifications.py", order_notifications),
):
    require(
        "from aiohttp" not in source and "import aiohttp" not in source,
        f"{source_name} imported aiohttp",
    )
    require(
        "import api" not in source and "from api" not in source,
        f"{source_name} imported legacy api.py",
    )

for route in ("/send-order", "/notify-seller", "/update-order-status"):
    require(f'"{route}"' in order_mutations, f"F6.2A FastAPI route missing: {route}")

require(
    "asyncio.to_thread" in order_mutations and "run_with_client_sync" in order_mutations,
    "order mutation Supabase calls are not consistently offloaded",
)
require(
    'f"auth-ip:{client_ip(request)}"' in order_mutations and "max_calls=120" in order_mutations,
    "checkout pre-auth rate limit parity drifted",
)
require(
    'f"checkout:{telegram_id}"' in order_mutations and "max_calls=5" in order_mutations,
    "checkout buyer rate limit parity drifted",
)
require(
    'f"order-status:{caller_telegram_id}"' in order_mutations and "max_calls=30" in order_mutations,
    "order-status rate limit parity drifted",
)
require(
    'f"admin-notify:{caller_telegram_id}"' in order_mutations and "max_calls=10" in order_mutations,
    "seller notification rate limit parity drifted",
)
require(
    "str(caller_telegram_id) != str(ADMIN_CHAT_ID)" in order_mutations,
    "notify-seller superadmin authority drifted",
)
require("if not result.reused" in order_mutations, "checkout notification idempotency gate missing")

require("_fetch_product_variant_rows_sync" in order_service, "checkout exact-SKU authority missing")
require("nevo_create_checkout_reservation" in order_service, "atomic checkout reservation RPC missing")
require("nevo_transition_order_status" in order_service, "order state-machine RPC missing")
require("resolve_seller_for_user_sync" in order_service, "order seller ownership re-resolution missing")
require(
    "append_audit_event_sync" in order_service and "required=True" in order_service,
    "order required audit gate missing",
)
require(
    "CHECKOUT_ID_CONFLICT" in order_service and "INSUFFICIENT_STOCK" in order_service,
    "checkout safe RPC error mapping drifted",
)
require(
    "ORDER_STATUS_CONFLICT" in order_service
    and "reload=error_code == \"ORDER_STATUS_CONFLICT\"" in order_service,
    "order status conflict recovery drifted",
)

require(
    "https://t.me/dz_app_bot?startapp=shop_" not in order_notifications,
    "literal unfinished shop link found",
)
require(
    '_DZ_BOT_URL = "https://t.me/dz_app_bot"' in order_notifications,
    "canonical DZ bot link authority drifted",
)
require(
    "buyer_notifications_enabled_sync" in order_notifications,
    "buyer notification preference gate missing",
)
require("httpx.AsyncClient" in order_notifications, "async Telegram transport missing")

policy = status.get("core_policy") or {}
for key in (
    "order_mutation_surface_native",
    "order_mutation_sync_sdk_thread_offload",
    "checkout_exact_sku_authority_preserved",
    "checkout_atomic_reservation_rpc_preserved",
    "checkout_idempotent_notification_dedup_preserved",
    "order_status_seller_ownership_rechecked",
    "order_status_required_audit_preserved",
    "order_status_transition_rpc_authority_preserved",
    "seller_notification_superadmin_authority_preserved",
):
    require(policy.get(key) is True, f"F6.2A migration policy marker missing: {key}")

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=36/45 order_mutations=ready side-effects=gated")
