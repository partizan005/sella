import asyncio
import os

import aiohttp
from aiohttp import web

from api import API_VERSION, app
from control_plane import register_control_plane
from seller_workspace import register_seller_workspace
from telegram_only import register_telegram_only


# Register optional marketplace-management routes and the buyer Telegram-only
# boundary before aiohttp freezes the application during AppRunner.setup().
register_control_plane(app)
register_seller_workspace(app)
register_telegram_only(app)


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
