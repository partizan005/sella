"""DZ FastAPI migration foundation.

This module is deliberately non-authoritative until the migration parity gate is
closed. Production continues to use ``api_server.py`` while routes are moved to
FastAPI in controlled waves. Running this module manually exposes only a
namespaced migration liveness endpoint and cannot serve marketplace traffic.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI


FASTAPI_FOUNDATION_VERSION = "FAPI.1"
CANONICAL_ROUTE_TARGET = 45


def resolve_port() -> int:
    """Resolve a safe HTTP port without reusing production runtime helpers."""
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
    app.state.dz_fastapi_migration_phase = "foundation"
    yield


def create_app() -> FastAPI:
    """Build the isolated FastAPI foundation without importing legacy aiohttp."""
    app = FastAPI(
        title="DZ API",
        version=FASTAPI_FOUNDATION_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @app.get("/__fastapi/health/live", include_in_schema=False)
    async def fastapi_foundation_liveness() -> dict[str, object]:
        return {
            "ok": True,
            "service": "dz-api-fastapi-foundation",
            "migration_phase": "foundation",
            "production_authority": False,
            "canonical_route_target": CANONICAL_ROUTE_TARGET,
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
