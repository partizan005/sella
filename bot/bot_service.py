import asyncio
import os
import sys
import time
from pathlib import Path

from aiohttp import web


BASE_DIR = Path(__file__).resolve().parent
BOT_TARGETS = {
    "marketplace": BASE_DIR / "dz_bot_entrypoint.py",
    "seller": BASE_DIR / "dz_seller_bot.py",
}
RESTART_BACKOFF_SECONDS = (3, 6, 12, 24, 30)
CHILD_STABLE_RESET_SECONDS = 120

STATE = {
    "children": {
        "marketplace": None,
        "seller": None,
    },
    "restart_counts": {
        "marketplace": 0,
        "seller": 0,
    },
    "failure_streaks": {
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


def _health_payload() -> dict:
    seller_configured = seller_bot_enabled()
    marketplace_alive = _child_alive("marketplace")
    seller_alive = _child_alive("seller") if seller_configured else False
    ready = marketplace_alive and (not seller_configured or seller_alive)
    return {
        "ok": ready,
        "role": "bot-supervisor",
        # Backward-compatible marketplace fields.
        "child_alive": marketplace_alive,
        "restart_count": STATE["restart_counts"]["marketplace"],
        "failure_streak": STATE["failure_streaks"]["marketplace"],
        # Stage P2 separate seller-bot observability.
        "seller_configured": seller_configured,
        "seller_child_alive": seller_alive,
        "seller_restart_count": STATE["restart_counts"]["seller"],
        "seller_failure_streak": STATE["failure_streaks"]["seller"],
        "ready": ready,
    }


async def health_live(_request):
    payload = _health_payload()
    # Liveness answers whether the supervisor process is alive. Child readiness
    # is exposed separately so Timeweb does not kill a recoverable supervisor.
    payload["ok"] = True
    return web.json_response(payload)


async def health_ready(_request):
    payload = _health_payload()
    return web.json_response(payload, status=200 if payload["ready"] else 503)


def _restart_delay(failure_streak: int) -> int:
    index = min(max(failure_streak, 1), len(RESTART_BACKOFF_SECONDS)) - 1
    return RESTART_BACKOFF_SECONDS[index]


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

        started_at = time.monotonic()
        try:
            child = await asyncio.create_subprocess_exec(
                sys.executable,
                str(path),
                cwd=str(BASE_DIR),
            )
        except asyncio.CancelledError:
            raise
        except Exception as error:
            STATE["restart_counts"][name] += 1
            STATE["failure_streaks"][name] += 1
            delay = _restart_delay(STATE["failure_streaks"][name])
            print(
                "[bot_service] BOT_CHILD_START_FAILED "
                f"name={name} type={type(error).__name__} "
                f"failure_streak={STATE['failure_streaks'][name]} "
                f"retry_in={delay}s: {error}",
                flush=True,
            )
            await asyncio.sleep(delay)
            continue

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

        runtime_seconds = max(0.0, time.monotonic() - started_at)
        if runtime_seconds >= CHILD_STABLE_RESET_SECONDS:
            STATE["failure_streaks"][name] = 0

        STATE["restart_counts"][name] += 1
        STATE["failure_streaks"][name] += 1
        delay = _restart_delay(STATE["failure_streaks"][name])
        print(
            "[bot_service] BOT_CHILD_EXIT "
            f"name={name} code={return_code} "
            f"runtime_seconds={runtime_seconds:.1f} "
            f"restart_count={STATE['restart_counts'][name]} "
            f"failure_streak={STATE['failure_streaks'][name]} "
            f"retry_in={delay}s",
            flush=True,
        )
        await asyncio.sleep(delay)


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
    app.router.add_get("/health/ready", health_ready)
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
