"""DZ FastAPI migration runtime under construction.

Production continues to use ``api_server.py`` until the 45-operation parity gate
is closed. This module contains only routes already migrated natively to FastAPI;
unmigrated marketplace routes deliberately return 404 when this app is run in
isolation, preventing accidental partial production cutover.
"""

from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Legacy runtime modules still use sibling-style imports (``import observability``).
# Keep both the repository root and bot directory importable during migration so
# package tests and direct Timeweb execution resolve the exact same modules.
BOT_DIR = Path(__file__).resolve().parent
ROOT_DIR = BOT_DIR.parent
for candidate in (str(ROOT_DIR), str(BOT_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import uvicorn
from fastapi import FastAPI

from bot.fastapi_http_policy import DZFastAPIHTTPPolicyMiddleware
from bot.fastapi_readiness import configure_fastapi_readiness, health_ready
from bot.fastapi_runtime_config import health_payload


FASTAPI_FOUNDATION_VERSION = "FAPI.3.2"
CANONICAL_ROUTE_TARGET = 45
NATIVE_ROUTE_COUNT = 3


def resolve_port() -> int:
    """Resolve the HTTP port and fail closed for invalid Timeweb config."""
    raw = os.getenv("PORT", "8080").strip()
    try:
        port = int(raw)
    except ValueError as error:
        raise RuntimeError(f"PORT must be an integer, got {raw!r}") from error
    if not 1 <= port <= 65535:
        raise RuntimeError(f"PORT out of range: {port}")
    return port


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.dz_fastapi_migration_phase = "readiness-foundation"
    yield


def create_app(*, supabase_client=None) -> FastAPI:
    """Build the isolated FastAPI application without importing legacy aiohttp."""
    app = FastAPI(
        title="DZ API",
        version=FASTAPI_FOUNDATION_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(DZFastAPIHTTPPolicyMiddleware)
    configure_fastapi_readiness(app, supabase_client=supabase_client)

    @app.get("/health/live", include_in_schema=False)
    async def health_live() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, object]:
        return health_payload()

    app.add_api_route(
        "/health/ready",
        health_ready,
        methods=["GET"],
        include_in_schema=False,
    )

    @app.get("/__fastapi/health/live", include_in_schema=False)
    async def fastapi_migration_liveness() -> dict[str, object]:
        return {
            "ok": True,
            "service": "dz-api-fastapi-migration",
            "migration_phase": "readiness-foundation",
            "production_authority": False,
            "canonical_route_target": CANONICAL_ROUTE_TARGET,
            "native_route_count": NATIVE_ROUTE_COUNT,
            "foundation_version": FASTAPI_FOUNDATION_VERSION,
        }

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=resolve_port(),
        access_log=False,
        server_header=False,
    )
