"""FastAPI adapter for the proven DZ readiness probe."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse

from readiness import ApiReadinessProbe

from bot.dz_db_contract import SERVICE_NAME
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_runtime_config import API_VERSION


def _enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def initial_readiness_state() -> dict[str, Any]:
    seller_webhook_enabled = _enabled("DZ_SELLER_WEBHOOK_ENABLED")
    pending_status = "migration_not_mounted" if seller_webhook_enabled else "disabled"
    return {
        "dz_seller_webhook_enabled": seller_webhook_enabled,
        "dz_seller_webhook_configured": False,
        "dz_seller_webhook_ready": False,
        "dz_seller_webhook_status": pending_status,
        "dz_seller_payment_checkout_enabled": False,
        "dz_seller_payment_checkout_status": pending_status,
        "dz_seller_platega_checkout_enabled": False,
        "dz_seller_platega_checkout_status": pending_status,
    }


def configure_fastapi_readiness(
    app: FastAPI,
    *,
    supabase_client: Any | None = None,
) -> None:
    app.state.dz_readiness_state = initial_readiness_state()
    app.state.dz_readiness_supabase_override = supabase_client
    app.state.dz_readiness_probe = None


def readiness_state(app: FastAPI) -> dict[str, Any]:
    return app.state.dz_readiness_state


def _get_or_create_probe(app: FastAPI) -> ApiReadinessProbe:
    probe = getattr(app.state, "dz_readiness_probe", None)
    if probe is not None:
        return probe

    supabase = getattr(app.state, "dz_readiness_supabase_override", None)
    if supabase is None:
        supabase = create_server_supabase_client()

    probe = ApiReadinessProbe(
        app=readiness_state(app),
        supabase=supabase,
        api_version=API_VERSION,
    )
    app.state.dz_readiness_probe = probe
    return probe


async def health_ready(request: Request) -> JSONResponse:
    try:
        probe = _get_or_create_probe(request.app)
        payload = await probe.snapshot()
    except Exception:
        state = readiness_state(request.app)
        webhook_enabled = bool(state.get("dz_seller_webhook_enabled", False))
        payload = {
            "ok": False,
            "ready": False,
            "service": SERVICE_NAME,
            "api_version": API_VERSION,
            "checks": {
                "database": {
                    "ok": False,
                    "status": "config_invalid",
                    "cached": False,
                },
                "seller_webhook": {
                    "ok": not webhook_enabled,
                    "status": (
                        "config_invalid" if webhook_enabled else "disabled"
                    ),
                    "required": webhook_enabled,
                },
                "seller_payments": {
                    "ok": not webhook_enabled,
                    "status": (
                        "migration_not_mounted"
                        if webhook_enabled
                        else "disabled"
                    ),
                    "required": webhook_enabled,
                    "provider": "telegram_stars",
                },
            },
        }

    payload["request_id"] = getattr(request.state, "request_id", "")
    return JSONResponse(
        payload,
        status_code=200 if payload.get("ready") is True else 503,
    )
