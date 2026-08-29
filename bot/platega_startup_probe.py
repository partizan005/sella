"""Explicit one-shot Platega sync probe for the isolated FastAPI shadow stand.

This helper exists only to make Timeweb stand verification possible when the
interactive console is unavailable. It is disabled by default and refuses to
run outside the FastAPI ``shadow`` profile.
"""

from __future__ import annotations

import asyncio
import os
import threading
from typing import Any, Awaitable, Callable

from bot.observability import log_event


ENV_NAME = "DZ_PLATEGA_SYNC_ON_STARTUP_ONCE"
_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


def startup_probe_requested() -> bool:
    enabled = os.getenv(ENV_NAME, "").strip().lower() in _TRUE_VALUES
    profile = os.getenv("DZ_FASTAPI_RUNTIME_PROFILE", "shadow").strip().lower()
    return enabled and profile == "shadow"


def _summary_status(summary: dict[str, Any]) -> str:
    """Return a bounded, identifier-free status line for structured logs."""
    return (
        f"ok={int(summary.get('ok') is True)};"
        f"before={int(summary.get('stale_before') or 0)};"
        f"after={int(summary.get('stale_after') or 0)};"
        f"seen={int(summary.get('seen') or 0)};"
        f"pending={int(summary.get('provider_pending') or 0)};"
        f"finalized={int(summary.get('finalized') or 0)};"
        f"errors={int(summary.get('errors') or 0)};"
        f"disabled={int(summary.get('provider_check_disabled') is True)}"
    )


async def run_startup_probe(
    *,
    run_once: Callable[[], Awaitable[tuple[dict[str, Any], int]]] | None = None,
) -> dict[str, Any] | None:
    """Run one provider-authoritative sync only when explicitly requested."""
    if not startup_probe_requested():
        return None

    if run_once is None:
        from bot.pay_sync import run_once as run_once_impl

        run_once = run_once_impl

    try:
        payload, _code = await run_once()
    except Exception as error:
        result = {
            "ok": False,
            "status": "unexpected_error",
            "error_type": type(error).__name__,
        }
        log_event(
            "payments.platega.startup_probe.failed",
            level="error",
            error_type=type(error).__name__,
        )
        return result

    safe_summary = {
        "ok": payload.get("ok") is True,
        "stale_before": int(payload.get("stale_before") or 0),
        "stale_after": int(payload.get("stale_after") or 0),
        "seen": int(payload.get("seen") or 0),
        "provider_pending": int(payload.get("provider_pending") or 0),
        "finalized": int(payload.get("finalized") or 0),
        "errors": int(payload.get("errors") or 0),
        "provider_check_disabled": payload.get("provider_check_disabled") is True,
    }
    log_event(
        "payments.platega.startup_probe.completed",
        status=_summary_status(safe_summary),
    )
    return safe_summary


def start_probe_thread_if_requested() -> threading.Thread | None:
    """Schedule the one-shot probe without delaying Timeweb HTTP readiness."""
    if not startup_probe_requested():
        return None

    def target() -> None:
        asyncio.run(run_startup_probe())

    thread = threading.Thread(
        target=target,
        name="dz-platega-startup-probe",
        daemon=True,
    )
    thread.start()
    log_event(
        "payments.platega.startup_probe.scheduled",
        component="payments",
        state="shadow",
    )
    return thread
