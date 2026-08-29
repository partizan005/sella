"""aiohttp transport adapter for the provider-authoritative Platega callback.

The financial validation/finalization authority lives in
``platega_callback_core.py`` and is shared with the FastAPI adapter during the
migration. This module remains the production transport until final cutover.
"""

from __future__ import annotations

from typing import Any

from aiohttp import web

from platega_callback_core import (
    PLATEGA_CALLBACK_PATH,
    process_platega_callback,
)


async def platega_callback(request: web.Request) -> web.Response:
    try:
        payload: Any = await request.json()
    except Exception:
        payload = None

    status = await process_platega_callback(
        headers=request.headers,
        payload=payload,
        supabase=request.app["dz_platega_supabase"],
    )
    return web.Response(status=status)


def register_platega_webhook(app: web.Application, *, supabase) -> None:
    if app.get("dz_platega_webhook_registered"):
        return
    app["dz_platega_supabase"] = supabase
    app.router.add_post(PLATEGA_CALLBACK_PATH, platega_callback)
    app["dz_platega_webhook_registered"] = True
