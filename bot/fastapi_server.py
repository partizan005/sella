"""DZ FastAPI migration runtime under construction.

Production continues to use ``api_server.py`` until the 45-operation parity gate
is closed. This module contains only routes already migrated natively to FastAPI;
unmigrated marketplace routes deliberately return 404 when this app is run in
isolation, preventing accidental partial production cutover.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI


FASTAPI_FOUNDATION_VERSION = "FAPI.2"
CANONICAL_ROUTE_TARGET = 45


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
    app.state.dz_fastapi_migration_phase = "native-route-migration"
    yield


def create_app() -> FastAPI:
    """Build the isolated FastAPI application without importing legacy aiohttp."""
    app = FastAPI(
        title="DZ API",
        version=FASTAPI_FOUNDATION_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    # First canonical operation migrated 1:1 from api.py. Liveness must stay
    # dependency-free: no Supabase, Telegram, Platega, Sentry or external I/O.
    @app.get("/health/live", include_in_schema=False)
    async def health_live() -> dict[str, bool]:
        return {"ok": True}

    # Migration-only endpoint; never part of the canonical public API surface.
    @app.get("/__fastapi/health/live", include_in_schema=False)
    async def fastapi_migration_liveness() -> dict[str, object]:
        return {
            "ok": True,
            "service": "dz-api-fastapi-migration",
            "migration_phase": "native-route-migration",
            "production_authority": False,
            "canonical_route_target": CANONICAL_ROUTE_TARGET,
            "native_route_count": 1,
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
