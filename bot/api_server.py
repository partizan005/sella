import os

from aiohttp import web

from api import API_VERSION, app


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


if __name__ == "__main__":
    port = resolve_port()

    print(
        f"[api_startup] ROLE=api host=0.0.0.0 "
        f"port={port} build={API_VERSION}",
        flush=True,
    )

    web.run_app(
        app,
        host="0.0.0.0",
        port=port,
        access_log=None,
        print=None,
    )
