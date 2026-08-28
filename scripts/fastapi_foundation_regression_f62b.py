#!/usr/bin/env python3
"""Guard FastAPI F6.2B product-mutation parity without permitting cutover."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "bot/fastapi_server.py"
SERVICE = ROOT / "bot/fastapi_product_mutation_service.py"
SERVICE_COMMON = ROOT / "bot/fastapi_product_mutation_common.py"
SERVICE_CREATE = ROOT / "bot/fastapi_product_create_service.py"
SERVICE_UPDATE = ROOT / "bot/fastapi_product_update_service.py"
SERVICE_DELETE = ROOT / "bot/fastapi_product_delete_service.py"
TRANSPORT = ROOT / "bot/fastapi_product_mutations.py"
SIDE_EFFECTS = ROOT / "bot/fastapi_product_side_effects.py"
STATUS = ROOT / "tooling/fastapi-migration-status.json"
SURFACE = ROOT / "tooling/api-contract-surface.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_F62B_REGRESSION: {message}")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


server = text(SERVER)
service = "\n".join(text(path) for path in (SERVICE, SERVICE_COMMON, SERVICE_CREATE, SERVICE_UPDATE, SERVICE_DELETE))
transport = text(TRANSPORT)
side_effects = text(SIDE_EFFECTS)
status = json.loads(text(STATUS))
surface = json.loads(text(SURFACE))

for name, source in (
    ("service", service),
    ("transport", transport),
    ("side_effects", side_effects),
):
    require("from aiohttp" not in source and "import aiohttp" not in source, f"{name} imported aiohttp")
    require("from bot.api" not in source and "import bot.api" not in source, f"{name} imported legacy api.py")

require('FASTAPI_FOUNDATION_VERSION = "FAPI.6.2B"' in server, "foundation version drifted")
require('MIGRATION_PHASE = "product-mutations"' in server, "migration phase drifted")
require("NATIVE_ROUTE_COUNT = 39" in server, "native route count drifted")
require("PRODUCTION_AUTHORITY = False" in server, "production authority enabled prematurely")
require("register_fastapi_product_mutations" in server, "product mutation registrar not mounted")

for path in ("/add-product", "/update-product", "/delete-product"):
    require(f'"{path}"' in transport, f"native product route missing: {path}")

require("resolve_seller_for_user_sync" in service, "seller ownership is not server-authoritative")
require("required=True" in service, "required mutation audit missing")
require("nevo_replace_product_variants" in service, "exact SKU RPC authority missing")
require("PRODUCT_PLAN_LIMIT" in service, "database plan quota mapping missing")
require("RESERVED_VARIANT_CANNOT_BE_REMOVED" in service, "reserved variant guard mapping missing")
require("PRODUCT_HAS_ACTIVE_RESERVATION" in service, "active product reservation guard missing")
require("owned_media_url" in service, "product media ownership validation missing")
require('f"seller-product-write:{seller[\'id\']}"' in transport, "seller-scoped product write limiter missing")
require("max_calls=30" in transport and "window=60" in transport, "product write rate-limit parity drifted")
require("asyncio.to_thread" in transport, "blocking product mutation SDK calls are not offloaded")
require("cleanup_deleted_product_media" in transport, "delete media cleanup isolation missing")
require("send_price_drop_notifications" in transport, "price-drop side-effect isolation missing")

canonical = set(surface.get("canonical_operations") or [])
native = set(status.get("native_operations") or [])
require(len(canonical) == 45, "canonical operation inventory drifted")
require(len(native) == 39, f"expected 39 native operations, got {len(native)}")
require(native <= canonical, f"non-canonical native operation declared: {sorted(native - canonical)}")
for operation in (
    "POST /add-product",
    "POST /update-product",
    "POST /delete-product",
):
    require(operation in native, f"migration status missing {operation}")
for operation in (
    "POST /control/home/banners/save",
    "POST /control/media/upload",
    "POST /generate-description",
    "POST /media/delete",
    "POST /media/upload",
    "POST /seller-action",
):
    require(operation not in native, f"unmigrated operation declared native: {operation}")

require(status.get("stage") == "FastAPI F6.2B", "migration status stage drifted")
require(status.get("production_authority") is False, "status enabled production authority")
policy = status.get("policy") or {}
require(policy.get("production_cutover_requires_full_parity") is True, "full-parity cutover gate removed")
require(policy.get("unmigrated_routes_fail_closed") is True, "fail-closed route policy removed")
core = status.get("core_policy") or {}
for key in (
    "product_mutation_surface_native",
    "product_mutation_sync_sdk_thread_offload",
    "product_mutation_seller_ownership_rechecked",
    "product_mutation_required_audit_preserved",
    "product_plan_database_authority_preserved",
    "product_exact_sku_rpc_authority_preserved",
    "product_active_reservation_guard_preserved",
    "product_media_ownership_preserved",
    "product_side_effect_failure_isolated",
):
    require(core.get(key) is True, f"core policy missing: {key}")

print("FASTAPI_F62B_REGRESSION_OK native=39/45 production_authority=false")
