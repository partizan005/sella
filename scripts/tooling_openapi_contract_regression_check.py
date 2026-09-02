#!/usr/bin/env python3
"""DZ Tooling 5.1: guard the canonical backend route surface and safe OpenAPI subset."""

from __future__ import annotations

import ast
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "tooling/api-contract-surface.json"
OPENAPI_PATH = ROOT / "openapi/dz-api-safe.openapi.json"
DOCKERFILE = ROOT / "Dockerfile"
RUNTIME_ENTRYPOINT = ROOT / "bot/runtime_entrypoint.py"
API_SERVER = ROOT / "bot/api_server.py"
FASTAPI_SAFE_READS = ROOT / "bot/fastapi_safe_reads.py"
PLATEGA_CALLBACK_CORE = ROOT / "bot/platega_callback_core.py"
PLATEGA_WEBHOOK = ROOT / "bot/platega_webhook.py"
SELLER_WEBHOOK_CORE = ROOT / "bot/dz_seller_webhook_core.py"
SELLER_WEBHOOK = ROOT / "bot/dz_seller_webhook.py"

CANONICAL_LITERAL_FILES = (
    ROOT / "bot/api.py",
    ROOT / "bot/control_plane.py",
    ROOT / "bot/readiness.py",
)
METHODS = {
    "add_get": "GET",
    "add_post": "POST",
    "add_put": "PUT",
    "add_patch": "PATCH",
    "add_delete": "DELETE",
    "add_head": "HEAD",
}
FASTAPI_METHODS = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "head": "HEAD",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_OPENAPI_CONTRACT_REGRESSION: {message}")


def load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(data, dict), f"{path} must contain a JSON object")
    return data


def literal_operations(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    operations: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        name = node.func.attr
        method = METHODS.get(name)
        route = None
        if method and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                route = arg.value
        elif name == "add_route" and len(node.args) >= 2:
            method_arg, route_arg = node.args[:2]
            if isinstance(method_arg, ast.Constant) and isinstance(method_arg.value, str):
                method = method_arg.value.upper()
            if isinstance(route_arg, ast.Constant) and isinstance(route_arg.value, str):
                route = route_arg.value
        if method and route and method != "OPTIONS":
            operations.add(f"{method} {route}")
    return operations


def fastapi_decorator_operations(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    operations: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            method = FASTAPI_METHODS.get(decorator.func.attr)
            if not method or not decorator.args:
                continue
            route_arg = decorator.args[0]
            if isinstance(route_arg, ast.Constant) and isinstance(route_arg.value, str):
                operations.add(f"{method} {route_arg.value}")
    return operations


def openapi_operations(spec: dict) -> set[str]:
    operations: set[str] = set()
    for route, item in (spec.get("paths") or {}).items():
        require(isinstance(item, dict), f"OpenAPI path {route} must be an object")
        for method, operation in item.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete", "head"}:
                continue
            require(isinstance(operation, dict), f"OpenAPI operation {method} {route} invalid")
            operations.add(f"{method.upper()} {route}")
            require(
                operation.get("x-dz-schemathesis-allowed") is True,
                f"OpenAPI operation is not explicitly allowed: {method.upper()} {route}",
            )
            require(
                operation.get("x-dz-risk") in {"health", "public_read", "auth_read"},
                f"unsafe OpenAPI risk class: {method.upper()} {route}",
            )
    return operations


manifest = load_json(MANIFEST_PATH)
spec = load_json(OPENAPI_PATH)

# Docker intentionally retains aiohttp as the rollback default. FastAPI production
# is selected explicitly by DZ_RUNTIME_TARGET, so inventory must include the
# FastAPI-only safe read without duplicating its business logic into aiohttp.
docker = DOCKERFILE.read_text(encoding="utf-8")
runtime = RUNTIME_ENTRYPOINT.read_text(encoding="utf-8")
require("ENV DZ_RUNTIME_TARGET=api" in docker, "Docker rollback API target changed")
require('CMD ["python", "runtime_entrypoint.py"]' in docker, "Docker runtime entrypoint changed")
require('"api": BASE_DIR / "api_server.py"' in runtime, "API rollback target no longer maps to api_server.py")
require('"bot": BASE_DIR / "bot_service.py"' in runtime, "bot runtime isolation contract changed")
require('"fastapi": BASE_DIR / "fastapi_runtime_entrypoint.py"' in runtime, "FastAPI runtime target missing")

# Canonical contract inventory is the union of legacy literal routes and native
# FastAPI safe-read decorators. Existing parity routes dedupe; product-media adds one.
literal: set[str] = set()
for source in CANONICAL_LITERAL_FILES:
    literal |= literal_operations(source)
literal |= fastapi_decorator_operations(FASTAPI_SAFE_READS)
require(len(literal) == 44, f"canonical literal operation count drifted: {len(literal)}")

# Dynamic provider/webhook routes are deliberately resolved separately. Their
# path constants live with framework-neutral authorities; aiohttp adapters only
# import those authorities and register transport routes.
platega_core = PLATEGA_CALLBACK_CORE.read_text(encoding="utf-8")
platega = PLATEGA_WEBHOOK.read_text(encoding="utf-8")
seller_core = SELLER_WEBHOOK_CORE.read_text(encoding="utf-8")
seller_webhook = SELLER_WEBHOOK.read_text(encoding="utf-8")
require('PLATEGA_CALLBACK_PATH = "/payments/platega/callback"' in platega_core, "Platega callback path drifted")
require("PLATEGA_CALLBACK_PATH," in platega, "Platega callback authority import missing")
require("app.router.add_post(PLATEGA_CALLBACK_PATH, platega_callback)" in platega, "Platega callback registration missing")
require('WEBHOOK_PATH = "/telegram/dz-seller/webhook"' in seller_core, "DZ Seller webhook path drifted")
require("WEBHOOK_PATH," in seller_webhook, "DZ Seller webhook authority import missing")
require("handler.register(app, path=WEBHOOK_PATH)" in seller_webhook, "DZ Seller webhook registration missing")

discovered = set(literal)
discovered.add("POST /payments/platega/callback")
discovered.add("POST /telegram/dz-seller/webhook")
expected = set(manifest.get("canonical_operations") or [])
require(discovered == expected, f"canonical API surface drifted; added={sorted(discovered - expected)}, removed={sorted(expected - discovered)}")

counts = manifest.get("counts") or {}
require(counts.get("canonical_literal_operations") == 44, "manifest literal count changed")
require(counts.get("dynamic_webhook_operations") == 2, "manifest dynamic webhook count changed")
require(counts.get("canonical_operations_total") == 46, "manifest canonical total changed")
require(len(expected) == 46, f"manifest operation set must contain 46 entries, got {len(expected)}")

# Risk groups must partition the canonical operation set exactly once.
risk_groups = manifest.get("risk_groups") or {}
seen: set[str] = set()
for risk, values in risk_groups.items():
    require(isinstance(values, list), f"risk group {risk} must be a list")
    current = set(values)
    require(not (seen & current), f"risk groups overlap: {risk}")
    seen |= current
require(seen == expected, "risk groups do not partition the canonical operation surface")
require(len(risk_groups.get("mutation") or []) == 21, "mutation inventory count drifted")
require(len(risk_groups.get("webhook") or []) == 2, "webhook inventory count drifted")

# Middleware-only legacy tombstones are externally observable but not router resources.
api_server = API_SERVER.read_text(encoding="utf-8")
tombstones = manifest.get("middleware_tombstones") or []
require(len(tombstones) == 3, "legacy tombstone count drifted")
for item in tombstones:
    path = str(item.get("path") or "")
    require(path and f'"{path}"' in api_server, f"legacy tombstone missing from middleware: {path}")
    require(item.get("status") == 410, f"legacy tombstone must remain HTTP 410: {path}")

# OpenAPI is intentionally local-only and must be a strict safe subset.
require(spec.get("openapi") == "3.1.0", "OpenAPI version must remain 3.1.0")
require((spec.get("info") or {}).get("version") == "5.2.0", "safe contract remediation version drifted")
require(spec.get("x-dz-production-fuzzing") is False, "production fuzzing must remain disabled")
require(spec.get("x-dz-execution-policy") == "local_fake_only", "OpenAPI execution policy changed")
servers = spec.get("servers") or []
require(len(servers) == 1, "OpenAPI must expose exactly one local server")
server_url = str(servers[0].get("url") or "")
require(server_url.startswith("http://127.0.0.1:"), "OpenAPI server must remain loopback-only")
serialized_spec = json.dumps(spec, ensure_ascii=False).lower()
for forbidden in ("nevo-api.twc1.net", "partizan005-sella", "sella-chi.vercel.app", "supabase.co"):
    require(forbidden not in serialized_spec, f"production host leaked into OpenAPI: {forbidden}")

# Catalog/home discovery stays unauthenticated. Product color media is lazy and
# Telegram-gated, matching the canonical FastAPI middleware/browser contract.
for path in ("/public-catalog", "/public/home"):
    operation = spec["paths"][path]["get"]
    require(operation.get("x-dz-risk") == "public_read", f"public read risk drifted: {path}")
    require("security" not in operation, f"public discovery incorrectly requires auth: {path}")
media_operation = spec["paths"]["/public/product-media"]["get"]
require(media_operation.get("x-dz-risk") == "public_read", "product media risk drifted")
require(media_operation.get("security") == [{"TelegramInitDataHeader": []}], "product media Telegram header gate missing")
security_schemes = (spec.get("components") or {}).get("securitySchemes") or {}
require(
    security_schemes.get("TelegramInitDataHeader") == {
        "type": "apiKey",
        "in": "header",
        "name": "X-Telegram-Init-Data",
    },
    "product media Telegram header scheme drifted",
)

# seller-products is an unpaginated authenticated read in the current runtime.
seller_request = spec["components"]["schemas"]["SellerProductsRequest"]
seller_request_props = seller_request.get("properties") or {}
require("init_data" in seller_request_props, "seller-products init_data contract missing")
require("limit" not in seller_request_props and "offset" not in seller_request_props, "seller-products invented pagination returned")
seller_response = spec["components"]["schemas"]["SellerProductsResponse"]
required_seller_response = set(seller_response.get("required") or [])
require(required_seller_response == {"ok", "products", "variants"}, "seller-products response requirements drifted")
require("seller_id" not in (seller_response.get("properties") or {}), "seller-products invented seller_id returned")

# Auth-read JSON-object robustness is enforced in production.
api_source = (ROOT / "bot/api.py").read_text(encoding="utf-8")
require(
    "async def _read_json_object(request):" in api_source,
    "shared JSON-object parser missing",
)
require(
    "def _invalid_json_response():" in api_source,
    "shared invalid-JSON response missing",
)

for handler_name, next_handler_name in (
    ("session_context", "verify_seller"),
    ("verify_seller", "notify_seller"),
    ("seller_products", "seller_product_variants"),
):
    start_marker = f"async def {handler_name}(request):"
    end_marker = f"async def {next_handler_name}(request):"
    start = api_source.find(start_marker)
    end = api_source.find(end_marker, start + len(start_marker))
    require(start >= 0 and end > start, f"handler source missing: {handler_name}")
    block = api_source[start:end]
    require(
        "data = await _read_json_object(request)" in block,
        f"JSON-object guard missing: {handler_name}",
    )
    require(
        "return _invalid_json_response()" in block,
        f"invalid JSON rejection missing: {handler_name}",
    )
    require(
        "data = await request.json()" not in block,
        f"direct request.json returned: {handler_name}",
    )

for path in (
    "/session-context",
    "/verify-seller",
    "/seller-products",
):
    responses = spec["paths"][path]["post"]["responses"]
    for status in ("400", "411", "413"):
        require(
            status in responses,
            f"auth-read response {status} missing from OpenAPI: {path}",
        )

# seller_id hints remain typed and server-validated.
require(
    "def _normalize_optional_seller_id_hint(value):" in api_source,
    "seller_id hint validator missing",
)
require(
    "def _invalid_seller_id_response():" in api_source,
    "seller_id rejection response missing",
)

for handler_name, next_handler_name in (
    ("verify_seller", "notify_seller"),
    ("seller_products", "seller_product_variants"),
):
    start_marker = f"async def {handler_name}(request):"
    end_marker = f"async def {next_handler_name}(request):"
    start = api_source.find(start_marker)
    end = api_source.find(end_marker, start + len(start_marker))
    require(start >= 0 and end > start, f"handler missing: {handler_name}")
    block = api_source[start:end]

    require(
        "_normalize_optional_seller_id_hint(" in block,
        f"seller_id type validation missing: {handler_name}",
    )
    require(
        "return _invalid_seller_id_response()" in block,
        f"seller_id rejection missing: {handler_name}",
    )

for schema_name in ("SellerReadRequest", "SellerProductsRequest"):
    seller_id_schema = (
        spec["components"]["schemas"][schema_name]
        ["properties"]["seller_id"]
    )
    allowed_types = {
        item.get("type")
        for item in seller_id_schema.get("anyOf") or []
        if isinstance(item, dict)
    }
    require(
        allowed_types == {"string", "integer", "null"},
        f"seller_id contract types drifted: {schema_name}",
    )

allowed = set(manifest.get("schemathesis_allowed") or [])
contracted = openapi_operations(spec)
require(len(allowed) == 9, f"safe contract allowlist must contain 9 operations, got {len(allowed)}")
require(contracted == allowed, f"OpenAPI safe subset drifted; spec_only={sorted(contracted - allowed)}, manifest_only={sorted(allowed - contracted)}")
require(not (contracted & set(risk_groups.get("mutation") or [])), "mutation route entered fuzzable OpenAPI")
require(not (contracted & set(risk_groups.get("webhook") or [])), "webhook route entered fuzzable OpenAPI")

runtime_manifest = manifest.get("runtime") or {}
require(runtime_manifest.get("entrypoint") == "bot/api_server.py", "manifest API entrypoint changed")
require(runtime_manifest.get("excluded_runtime") == "bot/bot_service.py", "bot_service exclusion changed")

policy = manifest.get("policy") or {}
require(policy.get("production_fuzzing") is False, "manifest production fuzzing must remain false")
require(policy.get("mutation_fuzzing") is False, "manifest mutation fuzzing must remain false")
require(policy.get("webhook_fuzzing") is False, "manifest webhook fuzzing must remain false")
require(policy.get("local_fake_only") is True, "manifest local fake-only policy changed")

print(
    "TOOLING_OPENAPI_CONTRACT_REGRESSION_OK: canonical API surface=46 operations; "
    "3 middleware tombstones preserved; corrected OpenAPI safe subset=9 operations; "
    "public discovery remains unauthenticated; product media is Telegram-header gated; "
    "production, mutation and webhook fuzzing remain forbidden."
)
