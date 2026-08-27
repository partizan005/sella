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
from typing import Any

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

from bot.observability import flush_observability, log_event

from bot.fastapi_http_policy import DZFastAPIHTTPPolicyMiddleware
from bot.fastapi_observability import init_fastapi_observability
from bot.fastapi_readiness import configure_fastapi_readiness, health_ready
from bot.fastapi_runtime_config import health_payload
from bot.fastapi_workers import FastAPIBackgroundWorkers


FASTAPI_FOUNDATION_VERSION = "FAPI.3.3"
CANONICAL_ROUTE_TARGET = 45
NATIVE_ROUTE_COUNT = 3
PRODUCTION_AUTHORITY = False
MIGRATION_PHASE = "core-runtime-foundation"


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


def _build_lifespan(
    *,
    runtime_lifecycle_enabled: bool,
    worker_client_factory: Any | None,
    worker_config: dict[str, int] | None,
):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.dz_fastapi_migration_phase = MIGRATION_PHASE
        app.state.dz_runtime_lifecycle_enabled = runtime_lifecycle_enabled
        manager: FastAPIBackgroundWorkers | None = None

        if runtime_lifecycle_enabled:
            worker_kwargs: dict[str, Any] = {}
            if worker_client_factory is not None:
                worker_kwargs["client_factory"] = worker_client_factory
            if worker_config is not None:
                worker_kwargs["config"] = worker_config
            manager = FastAPIBackgroundWorkers(**worker_kwargs)
            app.state.dz_background_workers = manager
            await manager.start()
        else:
            # F3.3 wires the lifecycle but keeps side effects off until the final
            # production-authority cutover. This prevents a shadow FastAPI
            # process from racing the proven aiohttp housekeeping workers.
            app.state.dz_background_workers = None

        log_event(
            "api.fastapi_lifespan.started",
            component="runtime",
            state=("workers_enabled" if runtime_lifecycle_enabled else "migration_safe"),
        )

        try:
            yield
        finally:
            if manager is not None:
                await manager.stop()
            log_event(
                "api.fastapi_lifespan.stopped",
                component="runtime",
                state="stopped",
            )
            flush_observability()

    return lifespan


def create_app(
    *,
    supabase_client=None,
    runtime_lifecycle_enabled: bool = False,
    worker_client_factory=None,
    worker_config: dict[str, int] | None = None,
    initialize_observability: bool = True,
) -> FastAPI:
    """Build the isolated FastAPI application without importing legacy aiohttp."""

    if initialize_observability:
        # Sentry framework integrations must be installed before FastAPI builds
        # its routing/middleware stack.
        init_fastapi_observability()

    app = FastAPI(
        title="DZ API",
        version=FASTAPI_FOUNDATION_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=_build_lifespan(
            runtime_lifecycle_enabled=runtime_lifecycle_enabled,
            worker_client_factory=worker_client_factory,
            worker_config=worker_config,
        ),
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
            "migration_phase": MIGRATION_PHASE,
            "production_authority": PRODUCTION_AUTHORITY,
            "canonical_route_target": CANONICAL_ROUTE_TARGET,
            "native_route_count": NATIVE_ROUTE_COUNT,
            "runtime_lifecycle_enabled": runtime_lifecycle_enabled,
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
