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
FOUNDATION = ROOT / "bot/fastapi_server.py"
FASTAPI_CONFIG = ROOT / "bot/fastapi_runtime_config.py"
FASTAPI_POLICY = ROOT / "bot/fastapi_http_policy.py"
FASTAPI_SECURITY = ROOT / "bot/fastapi_security.py"
FASTAPI_OBSERVABILITY = ROOT / "bot/fastapi_observability.py"
FASTAPI_WORKERS = ROOT / "bot/fastapi_workers.py"
SURFACE = ROOT / "tooling/api-contract-surface.json"
STATUS = ROOT / "tooling/fastapi-migration-status.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_FOUNDATION_REGRESSION: {message}")


requirements = REQUIREMENTS.read_text(encoding="utf-8")
runtime = RUNTIME.read_text(encoding="utf-8")
legacy_api = LEGACY_API.read_text(encoding="utf-8")
legacy_server = LEGACY_SERVER.read_text(encoding="utf-8")
foundation = FOUNDATION.read_text(encoding="utf-8")
fastapi_config = FASTAPI_CONFIG.read_text(encoding="utf-8")
fastapi_policy = FASTAPI_POLICY.read_text(encoding="utf-8")
fastapi_security = FASTAPI_SECURITY.read_text(encoding="utf-8")
fastapi_observability = FASTAPI_OBSERVABILITY.read_text(encoding="utf-8")
fastapi_workers = FASTAPI_WORKERS.read_text(encoding="utf-8")
surface = json.loads(SURFACE.read_text(encoding="utf-8"))
status = json.loads(STATUS.read_text(encoding="utf-8"))

require("fastapi==0.141.0" in requirements, "audited FastAPI pin changed")
require("uvicorn==0.52.0" in requirements, "audited Uvicorn pin changed")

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
require(len(canonical) == 45, "canonical route inventory drifted")
require(
    (surface.get("counts") or {}).get("canonical_operations_total") == 45,
    "canonical route target drifted",
)
require(
    len(surface.get("middleware_tombstones") or []) == 3,
    "legacy tombstone inventory drifted",
)
require(
    native <= canonical,
    f"non-canonical native operations declared: {sorted(native - canonical)}",
)
require(
    native == {"GET /health/live", "GET /health", "GET /health/ready"},
    "F3.3 native operation set drifted",
)
require(
    status.get("production_authority") is False,
    "migration marked production-authoritative too early",
)

for source_name, source in (
    ("fastapi_server.py", foundation),
    ("fastapi_runtime_config.py", fastapi_config),
    ("fastapi_http_policy.py", fastapi_policy),
    ("fastapi_security.py", fastapi_security),
    ("fastapi_observability.py", fastapi_observability),
    ("fastapi_workers.py", fastapi_workers),
):
    require(
        "from aiohttp" not in source and "import aiohttp" not in source,
        f"{source_name} imported aiohttp",
    )

require("FastAPI(" in foundation, "FastAPI application factory missing")
require('"/health/live"' in foundation, "canonical FastAPI liveness missing")
require('"/health"' in foundation, "canonical FastAPI health missing")
require('"/health/ready"' in foundation, "canonical FastAPI readiness missing")
require(
    "DZFastAPIHTTPPolicyMiddleware" in foundation,
    "FastAPI HTTP policy middleware missing",
)
require(
    'PRODUCTION_AUTHORITY = False' in foundation
    and '"production_authority": PRODUCTION_AUTHORITY' in foundation,
    "migration lost non-authoritative guard",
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
    "asyncio.to_thread(self._database_query)" in (ROOT / "bot/readiness.py").read_text(encoding="utf-8"),
    "readiness database probe lost thread offload",
)
require(
    'DATABASE_CHECK_TABLE = "nevo_runtime_leases"' in (ROOT / "bot/readiness.py").read_text(encoding="utf-8"),
    "readiness database authority drifted",
)
require(
    "create_server_supabase_client" in (ROOT / "bot/fastapi_readiness.py").read_text(encoding="utf-8"),
    "FastAPI readiness server Supabase factory missing",
)

# F3.3 observability must use the ASGI integrations supported by the pinned
# Sentry SDK while preserving the existing privacy-first callbacks.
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
    require(privacy_guard in fastapi_observability, f"Sentry privacy guard missing: {privacy_guard}")
require(
    "bind_request_context" in fastapi_policy
    and "reset_request_context" in fastapi_policy,
    "FastAPI request-id context inheritance missing",
)

# Housekeeping RPCs keep their PostgreSQL authority and every blocking Supabase
# call remains behind asyncio.to_thread. Side effects stay disabled in the
# migration app until the final production-authority cutover.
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
    "FastAPIBackgroundWorkers" in foundation
    and "runtime_lifecycle_enabled: bool = False" in foundation,
    "FastAPI worker lifecycle or migration side-effect gate missing",
)
require(
    'MIGRATION_PHASE = "core-runtime-foundation"' in foundation
    and 'FASTAPI_FOUNDATION_VERSION = "FAPI.3.3"' in foundation,
    "F3.3 runtime marker drifted",
)

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=3/45 core-runtime=ready")
