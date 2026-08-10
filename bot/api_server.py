import asyncio
import os

import aiohttp
from aiohttp import web

from api import API_VERSION, app, parse_and_verify_init_data
from control_plane import register_control_plane
from seller_workspace import register_seller_workspace


# Register optional marketplace-management routes before aiohttp freezes the
# router during AppRunner.setup(). Business logic stays isolated from api.py.
register_control_plane(app)
register_seller_workspace(app)


TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({
    "/public-catalog",
    "/public/home",
})


@web.middleware
async def telegram_only_public_middleware(request, handler):
    """Fail closed for marketplace data outside a signed Telegram Mini App.

    Browser UI checks are only UX. This middleware is the server-side boundary:
    a normal browser cannot fetch the buyer catalog or controlled Home payload
    without initData whose signature validates against the NEVO bot token.
    """
    if request.method == "OPTIONS" or request.path not in TELEGRAM_ONLY_PUBLIC_PATHS:
        return await handler(request)

    init_data = request.headers.get("X-Telegram-Init-Data", "").strip()
    telegram_id, auth_error = parse_and_verify_init_data(init_data)
    if auth_error or not telegram_id:
        return web.json_response(
            {
                "ok": False,
                "error": "Open NEVO inside Telegram",
                "code": "TELEGRAM_ONLY",
                "api_version": API_VERSION,
            },
            status=403,
        )

    request["nevo_telegram_id"] = str(telegram_id)
    return await handler(request)


# Keep the existing CORS middleware outermost; this inner gate executes before
# the protected handler and the CORS layer still decorates its 403 response.
app.middlewares.append(telegram_only_public_middleware)


def resolve_port() -> int:
    raw = os.getenv("PORT", "8080").strip()

    try:
        port = int(raw)
    except ValueError as error:
        raise RuntimeError(
            f"PORT must be an integer, got {raw!r}"
        ) from error

    if not 1 <= port <= 65535:
        raise RuntimeError(f"PORT out of range: {port}")

    return port


async def verify_local_liveness(port: int) -> None:
    url = f"http://127.0.0.1:{port}/health/live"
    timeout = aiohttp.ClientTimeout(total=5)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as response:
            body = await response.text()

            if response.status != 200:
                raise RuntimeError(
                    f"local liveness returned HTTP {response.status}: {body}"
                )

            print(
                f"[api_startup] SELF_HEALTH_OK "
                f"status={response.status} body={body}",
                flush=True,
            )


async def run_api() -> None:
    port = resolve_port()

    print(
        f"[api_startup] ROLE=api host=0.0.0.0 "
        f"port={port} build={API_VERSION}",
        flush=True,
    )

    runner = web.AppRunner(
        app,
        access_log=None,
    )

    await runner.setup()

    site = web.TCPSite(
        runner,
        host="0.0.0.0",
        port=port,
    )

    try:
        await site.start()

        print(
            f"[api_startup] HTTP_BIND_OK "
            f"0.0.0.0:{port} build={API_VERSION}",
            flush=True,
        )

        await verify_local_liveness(port)

        print(
            "[api_startup] TIMEWEB_READY",
            flush=True,
        )

        await asyncio.Event().wait()

    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(run_api())
