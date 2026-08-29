"""ASGI observability adapter for the DZ FastAPI migration.

The proven privacy/redaction implementation remains in ``observability.py``.
This adapter changes only framework integration: Starlette + FastAPI replace the
legacy aiohttp integration while keeping the same fail-open telemetry policy,
request-body suppression, redaction callbacks and structured log state.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from bot import observability as _core

from bot.fastapi_runtime_config import API_VERSION


_FASTAPI_CONFIGURED = False


def _release() -> str:
    return os.getenv("SENTRY_RELEASE", "").strip() or f"nevo-api@{API_VERSION}"


def init_fastapi_observability(*, install_redaction: bool = True) -> bool:
    """Initialize privacy-first Sentry for FastAPI, always fail-open.

    ``observability.py`` predates the framework migration and owns the shared
    sanitizers/state. Access to its private state is deliberately isolated in
    this one adapter so request code never depends on those internals. Once the
    aiohttp runtime is retired, both adapters can be collapsed into one public
    framework-neutral initializer without changing call sites.
    """

    global _FASTAPI_CONFIGURED

    if _FASTAPI_CONFIGURED:
        return bool(_core._STATE["sentry_enabled"])

    # A FastAPI process must own observability initialization. If some other
    # runtime initialized the shared module first, do not silently reinitialize
    # Sentry with competing integrations in the same process.
    if _core._STATE["initialized"]:
        _core.log_event(
            "observability.fastapi.already_initialized",
            level="warning",
            sentry_enabled=bool(_core._STATE["sentry_enabled"]),
            reason_code="shared_state_preinitialized",
        )
        return bool(_core._STATE["sentry_enabled"])

    _core._STATE.update({
        "initialized": True,
        "service": "nevo-api",
        "runtime_role": "api",
        "release": _core.redact_text(_release())[:160] or "unknown",
        "environment": _core.redact_text(
            os.getenv("SENTRY_ENVIRONMENT", "production")
        )[:80] or "production",
        "sentry_enabled": False,
    })

    if install_redaction:
        _core.install_stream_redaction()

    dsn = os.getenv("SENTRY_DSN", "").strip()
    if not dsn:
        _FASTAPI_CONFIGURED = True
        _core.log_event(
            "observability.initialized",
            sentry_enabled=False,
            reason_code="dsn_not_configured",
        )
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.asyncio import AsyncioIntegration
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration

        trace_rate = _core._bounded_sample_rate(
            os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.05")
        )
        sentry_sdk.init(
            dsn=dsn,
            environment=_core._STATE["environment"],
            release=_core._STATE["release"],
            send_default_pii=False,
            include_local_variables=False,
            include_source_context=False,
            max_request_body_size="never",
            max_breadcrumbs=0,
            max_value_length=1000,
            sample_rate=1.0,
            traces_sample_rate=trace_rate,
            profiles_sample_rate=0.0,
            integrations=[
                StarletteIntegration(
                    transaction_style="url",
                    middleware_spans=False,
                ),
                FastApiIntegration(
                    transaction_style="url",
                    middleware_spans=False,
                ),
                AsyncioIntegration(),
            ],
            disabled_integrations=[LoggingIntegration],
            auto_enabling_integrations=False,
            before_send=_core._before_send,
            before_send_transaction=_core._before_send_transaction,
            ignore_errors=[asyncio.CancelledError],
            shutdown_timeout=2,
        )
        sentry_sdk.set_tag("service", _core._STATE["service"])
        sentry_sdk.set_tag("runtime_role", _core._STATE["runtime_role"])
        _core._STATE["sentry_enabled"] = True
        _FASTAPI_CONFIGURED = True
        _core.log_event("observability.initialized", sentry_enabled=True)

        if os.getenv("SENTRY_STARTUP_CHECK", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }:
            _core.capture_operational_event(
                "observability.startup_check",
                level="info",
            )
            _core.log_event(
                "observability.startup_check_sent",
                sentry_enabled=True,
            )
        return True
    except Exception as error:
        _FASTAPI_CONFIGURED = True
        _core.log_event(
            "observability.initialization_failed",
            level="error",
            sentry_enabled=False,
            error_type=type(error).__name__,
            reason_code="fail_open",
        )
        return False


def bind_request_context(request_id: str) -> Any:
    """Bind one request id to shared logs and the current Sentry isolation scope."""

    token = _core._REQUEST_ID.set(request_id)
    try:
        import sentry_sdk

        if _core._STATE["sentry_enabled"]:
            sentry_sdk.get_isolation_scope().set_tag("request_id", request_id)
    except Exception:
        # Telemetry context must never affect the request path.
        pass
    return token


def reset_request_context(token: Any) -> None:
    try:
        _core._REQUEST_ID.reset(token)
    except Exception:
        # A context reset is telemetry-only and must remain fail-open.
        pass
