"""FastAPI transport adapter for the provider-authoritative Platega callback."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from starlette.responses import Response

from bot.platega_callback_core import (
    PLATEGA_CALLBACK_PATH,
    process_platega_callback,
)


def register_fastapi_platega_webhook(
    app: FastAPI,
    *,
    external_lifecycle_enabled: bool,
) -> None:
    app.state.dz_platega_callback_external_enabled = bool(
        external_lifecycle_enabled
    )

    async def platega_callback(request: Request) -> Response:
        if not bool(
            getattr(
                request.app.state,
                "dz_platega_callback_external_enabled",
                False,
            )
        ):
            return Response(
                status_code=503,
                headers={"Retry-After": "60"},
            )

        supabase = getattr(
            request.app.state,
            "dz_external_supabase",
            None,
        )
        if supabase is None:
            return Response(status_code=503)

        try:
            payload: Any = await request.json()
        except Exception:
            payload = None

        status = await process_platega_callback(
            headers=request.headers,
            payload=payload,
            supabase=supabase,
        )
        return Response(status_code=status)

    app.add_api_route(
        PLATEGA_CALLBACK_PATH,
        platega_callback,
        methods=["POST"],
        include_in_schema=False,
    )
