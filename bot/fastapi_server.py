"""DZ FastAPI canonical runtime for the production cutover.

The runtime has full 54-operation parity. External Telegram/payment side effects
still require the explicit ``production`` runtime profile; ``shadow`` and
``workers`` remain side-effect gated by ``fastapi_runtime_policy``.
"""

from __future__ import annotations

import asyncio
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

BOT_DIR = Path(__file__).resolve().parent
ROOT_DIR = BOT_DIR.parent
for candidate in (str(ROOT_DIR), str(BOT_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import uvicorn
from fastapi import FastAPI

from bot.fastapi_account_reads import register_fastapi_account_reads
from bot.fastapi_admin_mutations import register_fastapi_admin_mutations
from bot.fastapi_admin_reads import register_fastapi_admin_reads
from bot.fastapi_ai_description import register_fastapi_ai_description
from bot.fastapi_buyer_mutations import register_fastapi_buyer_mutations
from bot.fastapi_category_control import register_fastapi_category_control
from bot.fastapi_control_mutations import register_fastapi_control_mutations
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_dz_seller_webhook import register_fastapi_dz_seller_webhook
from bot.fastapi_http_policy import DZFastAPIHTTPPolicyMiddleware
from bot.fastapi_media_mutations import register_fastapi_media_mutations
from bot.fastapi_observability import init_fastapi_observability
from bot.fastapi_order_mutations import register_fastapi_order_mutations
from bot.fastapi_platega_webhook import register_fastapi_platega_webhook
from bot.fastapi_product_mutations import register_fastapi_product_mutations
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_readiness import configure_fastapi_readiness, health_ready
from bot.fastapi_review_mutations import register_fastapi_review_mutations
from bot.fastapi_review_reads import register_fastapi_review_reads
from bot.fastapi_return_mutations import register_fastapi_return_mutations  # noqa: E402
from bot.fastapi_return_reads import register_fastapi_return_reads  # noqa: E402
from bot.fastapi_runtime_config import health_payload
from bot.fastapi_safe_reads import register_fastapi_safe_reads
from bot.fastapi_seller_profile_mutations import register_fastapi_seller_profile_mutations
from bot.fastapi_workers import FastAPIBackgroundWorkers
from bot.observability import flush_observability, log_event
from bot.platega_reconciliation import run_platega_reconciliation_loop


FASTAPI_FOUNDATION_VERSION = "FAPI.6.3"
CANONICAL_ROUTE_TARGET = 54
NATIVE_ROUTE_COUNT = 54
PRODUCTION_AUTHORITY = True
MIGRATION_PHASE = "canonical-parity-54-of-54"


def resolve_port() -> int:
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
    external_lifecycle_enabled: bool,
    supabase_client: Any | None,
    worker_client_factory: Any | None,
    worker_config: dict[str, int] | None,
):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.dz_fastapi_migration_phase = MIGRATION_PHASE
        app.state.dz_runtime_lifecycle_enabled = runtime_lifecycle_enabled
        app.state.dz_external_lifecycle_enabled = external_lifecycle_enabled

        worker_manager: FastAPIBackgroundWorkers | None = None
        reconciliation_task: asyncio.Task[Any] | None = None
        seller_controller = getattr(app.state, "dz_seller_webhook_controller", None)

        try:
            if runtime_lifecycle_enabled:
                worker_kwargs: dict[str, Any] = {}
                if worker_client_factory is not None:
                    worker_kwargs["client_factory"] = worker_client_factory
                if worker_config is not None:
                    worker_kwargs["config"] = worker_config
                worker_manager = FastAPIBackgroundWorkers(**worker_kwargs)
                app.state.dz_background_workers = worker_manager
                await worker_manager.start()
            else:
                app.state.dz_background_workers = None

            if external_lifecycle_enabled:
                external_supabase = (
                    supabase_client if supabase_client is not None else create_server_supabase_client()
                )
                app.state.dz_external_supabase = external_supabase

                if seller_controller is not None:
                    await seller_controller.start()

                reconciliation_task = asyncio.create_task(
                    run_platega_reconciliation_loop(external_supabase),
                    name="dz-fastapi-platega-reconciliation",
                )
                app.state.dz_platega_reconciliation_task = reconciliation_task
                log_event(
                    "payments.platega.reconciliation.started",
                    component="payments",
                    state="fastapi_lifecycle",
                )
            else:
                app.state.dz_external_supabase = None
                app.state.dz_platega_reconciliation_task = None

            log_event(
                "api.fastapi_lifespan.started",
                component="runtime",
                state=(
                    "external_enabled"
                    if external_lifecycle_enabled
                    else "workers_enabled"
                    if runtime_lifecycle_enabled
                    else "migration_safe"
                ),
            )
            yield
        finally:
            if reconciliation_task is not None:
                reconciliation_task.cancel()
                await asyncio.gather(reconciliation_task, return_exceptions=True)
                app.state.dz_platega_reconciliation_task = None

            if seller_controller is not None:
                await seller_controller.stop()

            if worker_manager is not None:
                await worker_manager.stop()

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
    external_lifecycle_enabled: bool = False,
    worker_client_factory=None,
    worker_config: dict[str, int] | None = None,
    seller_runtime_loader=None,
    initialize_observability: bool = True,
    safe_read_rate_limiter=None,
    safe_read_client_factory=None,
) -> FastAPI:
    """Build the isolated FastAPI application without importing legacy aiohttp."""

    if initialize_observability:
        init_fastapi_observability()

    app = FastAPI(
        title="DZ API",
        version=FASTAPI_FOUNDATION_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=_build_lifespan(
            runtime_lifecycle_enabled=runtime_lifecycle_enabled,
            external_lifecycle_enabled=external_lifecycle_enabled,
            supabase_client=supabase_client,
            worker_client_factory=worker_client_factory,
            worker_config=worker_config,
        ),
    )
    app.add_middleware(DZFastAPIHTTPPolicyMiddleware)
    configure_fastapi_readiness(app, supabase_client=supabase_client)

    register_fastapi_dz_seller_webhook(
        app,
        external_lifecycle_enabled=external_lifecycle_enabled,
        runtime_loader=seller_runtime_loader,
    )
    register_fastapi_platega_webhook(
        app,
        external_lifecycle_enabled=external_lifecycle_enabled,
    )

    read_client_factory = safe_read_client_factory or create_server_supabase_client
    shared_read_limiter = safe_read_rate_limiter or FastAPIRateLimiter(
        supabase_client=supabase_client,
        client_factory=read_client_factory,
    )
    read_kwargs: dict[str, Any] = {
        "supabase_client": supabase_client,
        "client_factory": read_client_factory,
        "rate_limiter": shared_read_limiter,
    }
    register_fastapi_safe_reads(app, **read_kwargs)
    register_fastapi_account_reads(app, **read_kwargs)
    register_fastapi_review_reads(app, **read_kwargs)
    register_fastapi_return_reads(app, **read_kwargs)
    register_fastapi_admin_reads(app, **read_kwargs)
    register_fastapi_category_control(app, **read_kwargs)
    register_fastapi_buyer_mutations(app, **read_kwargs)
    register_fastapi_order_mutations(app, **read_kwargs)
    register_fastapi_return_mutations(app, **read_kwargs)
    register_fastapi_review_mutations(app, **read_kwargs)
    register_fastapi_seller_profile_mutations(app, **read_kwargs)
    register_fastapi_product_mutations(app, **read_kwargs)
    register_fastapi_media_mutations(app, **read_kwargs)
    register_fastapi_admin_mutations(app, **read_kwargs)
    register_fastapi_ai_description(app, **read_kwargs)
    register_fastapi_control_mutations(app, **read_kwargs)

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
            "external_lifecycle_enabled": external_lifecycle_enabled,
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
