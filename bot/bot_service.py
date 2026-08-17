import asyncio
import os
import sys
import time
from pathlib import Path

from aiohttp import web
from observability import (
    capture_exception,
    capture_operational_event,
    flush_observability,
    init_observability,
    log_event,
    request_observability_middleware,
)


BASE_DIR = Path(__file__).resolve().parent
BOT_TARGET_ENV = "NEVO_BOT_TARGET"
BOT_TARGETS = {
    "marketplace": BASE_DIR / "dz_bot_entrypoint.py",
    "seller": BASE_DIR / "dz_seller_bot.py",
}
TARGET_TOKEN_ENVS = {
    "marketplace": "BOT_TOKEN",
    "seller": "DZ_SELLER_BOT_TOKEN",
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


def resolve_bot_target() -> str:
    target = os.getenv(BOT_TARGET_ENV, "").strip().lower()
    if target not in BOT_TARGETS:
        allowed = ", ".join(sorted(BOT_TARGETS))
        raise RuntimeError(
            f"{BOT_TARGET_ENV} must be explicitly set to one of: {allowed}; "
            "multi-bot runtime is disabled"
        )
    return target


def validate_target_environment(target: str) -> str:
    token_env = TARGET_TOKEN_ENVS[target]
    if not os.getenv(token_env, "").strip():
        raise RuntimeError(
            f"{token_env} environment variable is required for "
            f"{BOT_TARGET_ENV}={target}"
        )
    return token_env


def _child_alive(name: str) -> bool:
    child = STATE["children"].get(name)
    return bool(child is not None and child.returncode is None)


def _health_payload(target: str) -> dict:
    target_alive = _child_alive(target)
    marketplace_alive = _child_alive("marketplace")
    seller_alive = _child_alive("seller")
    return {
        "ok": target_alive,
        "role": "bot-supervisor",
        "target": target,
        "child_alive": target_alive,
        "restart_count": STATE["restart_counts"][target],
        "failure_streak": STATE["failure_streaks"][target],
        "marketplace_child_alive": marketplace_alive,
        "seller_child_alive": seller_alive,
        "ready": target_alive,
    }


async def health_live(request):
    payload = _health_payload(request.app["bot_target"])
    # Liveness answers whether the supervisor process is alive. Child readiness
    # is exposed separately so Timeweb does not kill a recoverable supervisor.
    payload["ok"] = True
    return web.json_response(payload)


async def health_ready(request):
    payload = _health_payload(request.app["bot_target"])
    return web.json_response(payload, status=200 if payload["ready"] else 503)


def _restart_delay(failure_streak: int) -> int:
    index = min(max(failure_streak, 1), len(RESTART_BACKOFF_SECONDS)) - 1
    return RESTART_BACKOFF_SECONDS[index]


async def _terminate_child(name: str, child):
    if child is None or child.returncode is not None:
        return

    log_event(
        "bot.child.terminating",
        target=name,
        pid=child.pid,
    )
    child.terminate()

    try:
        await asyncio.wait_for(child.wait(), timeout=12)
    except asyncio.TimeoutError:
        log_event(
            "bot.child.killing",
            level="warning",
            target=name,
            pid=child.pid,
        )
        child.kill()
        await child.wait()


async def supervise_bot(name: str, path: Path):
    while True:
        log_event(
            "bot.child.starting",
            target=name,
            source=path.name,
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
            log_event(
                "bot.child.start_failed",
                level="error",
                target=name,
                error_type=type(error).__name__,
                failure_streak=STATE["failure_streaks"][name],
                retry_in_seconds=delay,
            )
            capture_exception(
                error,
                event="bot.child.start_failed",
                target=name,
                failure_streak=STATE["failure_streaks"][name],
            )
            await asyncio.sleep(delay)
            continue

        STATE["children"][name] = child
        log_event(
            "bot.child.started",
            target=name,
            pid=child.pid,
            child_alive=True,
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
        log_event(
            "bot.child.exited",
            level="error" if return_code else "warning",
            target=name,
            child_exit_code=return_code,
            runtime_seconds=round(runtime_seconds, 1),
            restart_count=STATE["restart_counts"][name],
            failure_streak=STATE["failure_streaks"][name],
            retry_in_seconds=delay,
        )
        capture_operational_event(
            "bot.child.exited",
            level="error" if return_code else "warning",
            target=name,
            child_exit_code=return_code,
            failure_streak=STATE["failure_streaks"][name],
        )
        await asyncio.sleep(delay)


async def supervisor_context(app):
    target = app["bot_target"]
    task = asyncio.create_task(
        supervise_bot(target, BOT_TARGETS[target])
    )
    log_event(
        "bot.target.enabled",
        target=target,
    )

    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

        child = STATE["children"].get(target)
        if child is not None:
            await _terminate_child(target, child)


def create_app():
    target = resolve_bot_target()
    validate_target_environment(target)

    app = web.Application(
        middlewares=[web.middleware(request_observability_middleware)]
    )
    app["bot_target"] = target
    app.router.add_get("/health/live", health_live)
    app.router.add_get("/health/ready", health_ready)
    app.cleanup_ctx.append(supervisor_context)
    return app


if __name__ == "__main__":
    init_observability(
        service="dz-bot-supervisor",
        runtime_role="bot-supervisor",
        release=os.getenv("SENTRY_RELEASE", "").strip() or "dz-bot@stage17.8",
    )
    try:
        port = resolve_port()
        target = resolve_bot_target()
        token_env = validate_target_environment(target)
        log_event(
            "bot.supervisor.starting",
            target=target,
            token_env_name=token_env,
            host="0.0.0.0",
            port=port,
        )
        web.run_app(
            create_app(),
            host="0.0.0.0",
            port=port,
            access_log=None,
            print=None,
        )
    except Exception as error:
        log_event(
            "bot.supervisor.fatal",
            level="critical",
            error_type=type(error).__name__,
        )
        capture_exception(error, event="bot.supervisor.fatal")
        raise
    finally:
        flush_observability()
