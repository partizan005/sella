import asyncio
import os
import sys
from pathlib import Path

from aiohttp import web


BASE_DIR = Path(__file__).resolve().parent
BOT_PATH = BASE_DIR / "dz_bot_entrypoint.py"

STATE = {
    "child": None,
    "restart_count": 0,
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


async def health_live(_request):
    child = STATE.get("child")
    child_alive = bool(
        child is not None
        and child.returncode is None
    )

    return web.json_response(
        {
            "ok": True,
            "role": "bot-supervisor",
            "child_alive": child_alive,
            "restart_count": STATE["restart_count"],
        }
    )


async def _terminate_child(child):
    if child is None or child.returncode is not None:
        return

    print(
        f"[bot_service] terminating child pid={child.pid}",
        flush=True,
    )
    child.terminate()

    try:
        await asyncio.wait_for(child.wait(), timeout=12)
    except asyncio.TimeoutError:
        print(
            f"[bot_service] killing child pid={child.pid}",
            flush=True,
        )
        child.kill()
        await child.wait()


async def supervise_bot():
    while True:
        print("[bot_service] starting bot child", flush=True)

        child = await asyncio.create_subprocess_exec(
            sys.executable,
            str(BOT_PATH),
            cwd=str(BASE_DIR),
        )

        STATE["child"] = child
        print(
            f"[bot_service] BOT_CHILD_STARTED pid={child.pid}",
            flush=True,
        )

        try:
            return_code = await child.wait()
        except asyncio.CancelledError:
            await _terminate_child(child)
            raise
        finally:
            if STATE.get("child") is child:
                STATE["child"] = None

        STATE["restart_count"] += 1
        print(
            "[bot_service] BOT_CHILD_EXIT "
            f"code={return_code} "
            f"restart_count={STATE['restart_count']}",
            flush=True,
        )
        await asyncio.sleep(3)


async def supervisor_context(_app):
    task = asyncio.create_task(supervise_bot())

    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

        child = STATE.get("child")
        if child is not None:
            await _terminate_child(child)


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
