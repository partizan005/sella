import asyncio
import os
import sys
from pathlib import Path

from aiohttp import web


BASE_DIR = Path(__file__).resolve().parent
BOT_TARGETS = {
    "marketplace": BASE_DIR / "dz_bot_entrypoint.py",
    "seller": BASE_DIR / "dz_seller_bot.py",
}

STATE = {
    "children": {
        "marketplace": None,
        "seller": None,
    },
    "restart_counts": {
        "marketplace": 0,
        "seller": 0,
    },
}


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


def seller_bot_enabled() -> bool:
    return bool(os.getenv("DZ_SELLER_BOT_TOKEN", "").strip())


def _child_alive(name: str) -> bool:
    child = STATE["children"].get(name)
    return bool(child is not None and child.returncode is None)


async def health_live(_request):
    seller_configured = seller_bot_enabled()
    return web.json_response(
        {
            "ok": True,
            "role": "bot-supervisor",
            # Backward-compatible marketplace fields.
            "child_alive": _child_alive("marketplace"),
            "restart_count": STATE["restart_counts"]["marketplace"],
            # Stage P2 separate seller-bot observability.
            "seller_configured": seller_configured,
            "seller_child_alive": (
                _child_alive("seller") if seller_configured else False
            ),
            "seller_restart_count": STATE["restart_counts"]["seller"],
        }
    )


async def _terminate_child(name: str, child):
    if child is None or child.returncode is not None:
        return

    print(
        f"[bot_service] terminating {name} child pid={child.pid}",
        flush=True,
    )
    child.terminate()

    try:
        await asyncio.wait_for(child.wait(), timeout=12)
    except asyncio.TimeoutError:
        print(
            f"[bot_service] killing {name} child pid={child.pid}",
            flush=True,
        )
        child.kill()
        await child.wait()


async def supervise_bot(name: str, path: Path):
    while True:
        print(
            f"[bot_service] starting {name} child target={path.name}",
            flush=True,
        )

        child = await asyncio.create_subprocess_exec(
            sys.executable,
            str(path),
            cwd=str(BASE_DIR),
        )

        STATE["children"][name] = child
        print(
            f"[bot_service] BOT_CHILD_STARTED name={name} pid={child.pid}",
            flush=True,
        )

        try:
            return_code = await child.wait()
        except asyncio.CancelledError:
            await _terminate_child(name, child)
            raise
        finally:
            if STATE["children"].get(name) is child:
                STATE["children"][name] = None

        STATE["restart_counts"][name] += 1
        print(
            "[bot_service] BOT_CHILD_EXIT "
            f"name={name} code={return_code} "
            f"restart_count={STATE['restart_counts'][name]}",
            flush=True,
        )
        await asyncio.sleep(3)


async def supervisor_context(_app):
    tasks = [
        asyncio.create_task(
            supervise_bot("marketplace", BOT_TARGETS["marketplace"])
        )
    ]

    if seller_bot_enabled():
        tasks.append(
            asyncio.create_task(
                supervise_bot("seller", BOT_TARGETS["seller"])
            )
        )
        print("[bot_service] DZ_SELLER_BOT_ENABLED", flush=True)
    else:
        print(
            "[bot_service] DZ_SELLER_BOT_DISABLED missing DZ_SELLER_BOT_TOKEN",
            flush=True,
        )

    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

        for name, child in list(STATE["children"].items()):
            if child is not None:
                await _terminate_child(name, child)


def create_app():
    app = web.Application()
    app.router.add_get("/health/live", health_live)
    app.cleanup_ctx.append(supervisor_context)
    return app


if __name__ == "__main__":
    port = resolve_port()
    print(
        f"[bot_service] ROLE=bot-supervisor host=0.0.0.0 port={port}",
        flush=True,
    )
    web.run_app(
        create_app(),
        host="0.0.0.0",
        port=port,
        access_log=None,
        print=None,
    )
