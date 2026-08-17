"""Privacy-first runtime observability for DZ services.

The module intentionally has no hard dependency on aiohttp or sentry-sdk at
import time.  Core services must remain available when Sentry is not configured
or when the SDK cannot be initialized.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from typing import Any


REQUEST_ID_HEADER = "X-Request-ID"
REDACTED = "[REDACTED]"
_REQUEST_ID = contextvars.ContextVar("dz_request_id", default="")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
_SAFE_EVENT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,79}$")
_UUID_PATTERN = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}\b"
)
_TELEGRAM_TOKEN_PATTERN = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b")
_JWT_PATTERN = re.compile(
    r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
)
_SUPABASE_KEY_PATTERN = re.compile(r"\bsb_(?:secret|publishable)_[A-Za-z0-9_-]+\b")
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}")
_DSN_PATTERN = re.compile(r"https://[^\s/@:]+(?::[^\s/@]+)?@[^\s/]+/\d+")
_EMAIL_PATTERN = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_PHONE_PATTERN = re.compile(r"(?<!\w)\+?\d(?:[\s().-]*\d){9,14}(?!\w)")
_QUERY_SECRET_PATTERN = re.compile(
    r"(?i)([?&](?:access_token|api[_-]?key|auth|hash|init_data|jwt|password|"
    r"secret|signature|token)=)[^&#\s]+"
)
_LABELED_SECRET_PATTERN = re.compile(
    r"(?i)\b(authorization|cookie|password|secret|token|api[_-]?key|"
    r"init_data)\s*[:=]\s*([^\s,;]+)"
)

_SENSITIVE_KEYS = frozenset({
    "access_token",
    "api_key",
    "apikey",
    "authorization",
    "body",
    "chat_id",
    "cookie",
    "cookies",
    "data",
    "dsn",
    "email",
    "form",
    "headers",
    "init_data",
    "ip",
    "ip_address",
    "jwt",
    "password",
    "phone",
    "query_string",
    "raw_data",
    "remote_addr",
    "request_body",
    "secret",
    "signature",
    "telegram_id",
    "token",
    "user",
    "user_id",
    "username",
})

# Structured stdout is intentionally allowlisted.  Call sites cannot add an
# arbitrary message/body/header field by mistake.
SAFE_LOG_FIELDS = frozenset({
    "build",
    "cached",
    "child_alive",
    "child_exit_code",
    "component",
    "database_status",
    "duration_ms",
    "error_type",
    "failure_streak",
    "host",
    "latency_ms",
    "method",
    "path",
    "pending_updates",
    "pid",
    "port",
    "ready",
    "reason_code",
    "request_id",
    "restart_count",
    "retry_in_seconds",
    "runtime_seconds",
    "seller_webhook_status",
    "sentry_enabled",
    "source",
    "state",
    "status",
    "target",
    "token_env_name",
    "webhook_enabled",
})

_ORIGINAL_STDOUT = sys.stdout
_ORIGINAL_STDERR = sys.stderr
_WRITE_LOCK = threading.Lock()
_STREAMS_WRAPPED = False
_STATE: dict[str, Any] = {
    "initialized": False,
    "service": "sella",
    "runtime_role": "unknown",
    "release": "unknown",
    "environment": "production",
    "sentry_enabled": False,
}


def _utc_timestamp() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def redact_text(value: Any) -> str:
    """Return a bounded string with common secrets and direct PII removed."""

    text = str(value or "")[:4000]
    text = _TELEGRAM_TOKEN_PATTERN.sub("[REDACTED_TELEGRAM_TOKEN]", text)
    text = _JWT_PATTERN.sub("[REDACTED_JWT]", text)
    text = _SUPABASE_KEY_PATTERN.sub("[REDACTED_SUPABASE_KEY]", text)
    text = _BEARER_PATTERN.sub("Bearer [REDACTED]", text)
    text = _DSN_PATTERN.sub("[REDACTED_DSN]", text)
    text = _QUERY_SECRET_PATTERN.sub(r"\1[REDACTED]", text)
    text = _LABELED_SECRET_PATTERN.sub(r"\1=[REDACTED]", text)
    text = _EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    text = _PHONE_PATTERN.sub("[REDACTED_PHONE]", text)
    text = _UUID_PATTERN.sub("[REDACTED_ID]", text)
    return text


def redact_payload(value: Any, *, key: str = "", depth: int = 0) -> Any:
    """Recursively scrub an event before it can leave the process."""

    normalized_key = str(key or "").strip().lower().replace("-", "_")
    if normalized_key in _SENSITIVE_KEYS:
        return REDACTED
    if depth > 8:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        return {
            str(item_key)[:120]: redact_payload(
                item_value,
                key=str(item_key),
                depth=depth + 1,
            )
            for item_key, item_value in list(value.items())[:200]
        }
    if isinstance(value, (list, tuple)):
        return [
            redact_payload(item, depth=depth + 1)
            for item in list(value)[:200]
        ]
    if isinstance(value, str):
        return redact_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return redact_text(value)


def normalize_request_id(candidate: Any) -> str:
    value = str(candidate or "").strip()
    if _REQUEST_ID_PATTERN.fullmatch(value):
        return value
    return uuid.uuid4().hex


def current_request_id() -> str:
    return _REQUEST_ID.get("")


def sanitize_path(value: Any) -> str:
    """Keep route diagnostics while dropping query data and opaque IDs."""

    raw = str(value or "/").split("?", 1)[0].split("#", 1)[0]
    raw = _UUID_PATTERN.sub(":id", raw)
    segments = []
    for segment in raw.split("/"):
        decoded = urllib.parse.unquote(segment)
        if len(decoded) > 64:
            segments.append(":value")
        else:
            segments.append(redact_text(decoded))
    result = "/".join(segments)[:240]
    return result or "/"


def _safe_field_value(name: str, value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if name == "path":
        return sanitize_path(value)
    if name == "request_id":
        return normalize_request_id(value)
    return redact_text(value)[:240]


def build_log_record(event: str, level: str = "info", **fields: Any) -> dict[str, Any]:
    event_name = str(event or "invalid_event").strip().lower()
    if not _SAFE_EVENT_PATTERN.fullmatch(event_name):
        event_name = "invalid_event"
    normalized_level = str(level or "info").strip().lower()
    if normalized_level not in {"debug", "info", "warning", "error", "critical"}:
        normalized_level = "info"

    record: dict[str, Any] = {
        "timestamp": _utc_timestamp(),
        "level": normalized_level,
        "event": event_name,
        "service": _STATE["service"],
        "runtime_role": _STATE["runtime_role"],
        "release": _STATE["release"],
        "environment": _STATE["environment"],
    }
    inherited_request_id = current_request_id()
    if inherited_request_id:
        record["request_id"] = inherited_request_id

    for name, value in fields.items():
        if name in SAFE_LOG_FIELDS and value is not None:
            record[name] = _safe_field_value(name, value)
    return record


def log_event(event: str, level: str = "info", **fields: Any) -> None:
    record = build_log_record(event, level, **fields)
    stream = _ORIGINAL_STDERR if record["level"] in {"error", "critical"} else _ORIGINAL_STDOUT
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with _WRITE_LOCK:
        stream.write(line + "\n")
        stream.flush()


class _RedactingStream:
    """Preserve legacy stdout formatting while applying the same scrubber."""

    def __init__(self, stream: Any):
        self._stream = stream

    def write(self, data: Any) -> int:
        raw = str(data)
        scrubbed = redact_text(raw)
        self._stream.write(scrubbed)
        return len(raw)

    def flush(self) -> None:
        self._stream.flush()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


def install_stream_redaction() -> None:
    global _STREAMS_WRAPPED
    if _STREAMS_WRAPPED:
        return
    sys.stdout = _RedactingStream(_ORIGINAL_STDOUT)
    sys.stderr = _RedactingStream(_ORIGINAL_STDERR)
    _STREAMS_WRAPPED = True


def _bounded_sample_rate(raw: Any, default: float = 0.05) -> float:
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return min(1.0, max(0.0, value))


def _sanitized_request(request: Any) -> dict[str, Any]:
    if not isinstance(request, dict):
        return {}
    safe: dict[str, Any] = {}
    method = request.get("method")
    if method:
        safe["method"] = redact_text(method)[:16]
    raw_url = str(request.get("url") or "")
    if raw_url:
        parsed = urllib.parse.urlsplit(raw_url)
        safe["url"] = urllib.parse.urlunsplit(
            (parsed.scheme, parsed.netloc, sanitize_path(parsed.path), "", "")
        )
    return safe


def _before_send(event: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any] | None:
    event.pop("user", None)
    event.pop("server_name", None)
    if event.get("transaction"):
        event["transaction"] = sanitize_path(event["transaction"])
    event["request"] = _sanitized_request(event.get("request"))
    event["breadcrumbs"] = {"values": []}
    return redact_payload(event)


_TRACE_DROP_PATHS = (
    "/health",
    "/health/live",
    "/health/ready",
    "/telegram/dz-seller/webhook",
)


def _before_send_transaction(
    event: dict[str, Any],
    hint: dict[str, Any],
) -> dict[str, Any] | None:
    transaction = str(event.get("transaction") or "")
    request_url = str((event.get("request") or {}).get("url") or "")
    if any(path in transaction or path in request_url for path in _TRACE_DROP_PATHS):
        return None
    if transaction:
        event["transaction"] = sanitize_path(transaction)
    event["request"] = _sanitized_request(event.get("request"))
    # Outgoing HTTP and database span descriptions may contain identifiers or
    # filter values. Endpoint-level timing is sufficient for Stage 17.8.
    event["spans"] = []
    event.pop("user", None)
    event.pop("server_name", None)
    return redact_payload(event)


def init_observability(
    *,
    service: str,
    runtime_role: str,
    release: str,
    install_redaction: bool = True,
) -> bool:
    """Initialize structured stdout and optional Sentry, always fail-open."""

    if _STATE["initialized"]:
        return bool(_STATE["sentry_enabled"])

    _STATE.update({
        "initialized": True,
        "service": redact_text(service)[:80] or "sella",
        "runtime_role": redact_text(runtime_role)[:80] or "unknown",
        "release": redact_text(release)[:160] or "unknown",
        "environment": redact_text(
            os.getenv("SENTRY_ENVIRONMENT", "production")
        )[:80] or "production",
        "sentry_enabled": False,
    })

    if install_redaction:
        install_stream_redaction()

    dsn = os.getenv("SENTRY_DSN", "").strip()
    if not dsn:
        log_event(
            "observability.initialized",
            sentry_enabled=False,
            reason_code="dsn_not_configured",
        )
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.aiohttp import AioHttpIntegration
        from sentry_sdk.integrations.asyncio import AsyncioIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration

        trace_rate = _bounded_sample_rate(
            os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.05")
        )
        sentry_sdk.init(
            dsn=dsn,
            environment=_STATE["environment"],
            release=_STATE["release"],
            send_default_pii=False,
            include_local_variables=False,
            include_source_context=False,
            max_request_body_size="never",
            max_breadcrumbs=0,
            max_value_length=1000,
            sample_rate=1.0,
            traces_sample_rate=trace_rate,
            profiles_sample_rate=0.0,
            integrations=[AioHttpIntegration(), AsyncioIntegration()],
            disabled_integrations=[LoggingIntegration],
            auto_enabling_integrations=False,
            before_send=_before_send,
            before_send_transaction=_before_send_transaction,
            ignore_errors=[asyncio.CancelledError],
            shutdown_timeout=2,
        )
        sentry_sdk.set_tag("service", _STATE["service"])
        sentry_sdk.set_tag("runtime_role", _STATE["runtime_role"])
        _STATE["sentry_enabled"] = True
        log_event("observability.initialized", sentry_enabled=True)
        if os.getenv("SENTRY_STARTUP_CHECK", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }:
            capture_operational_event(
                "observability.startup_check",
                level="info",
            )
            log_event("observability.startup_check_sent", sentry_enabled=True)
        return True
    except Exception as error:
        log_event(
            "observability.initialization_failed",
            level="error",
            sentry_enabled=False,
            error_type=type(error).__name__,
            reason_code="fail_open",
        )
        return False


def observability_status() -> dict[str, Any]:
    return {
        "structured_logs": True,
        "request_id": True,
        "stdout_redaction": True,
        "sentry": "enabled" if _STATE["sentry_enabled"] else "disabled",
    }


def capture_exception(error: BaseException, *, event: str, **tags: Any) -> None:
    if not _STATE["sentry_enabled"]:
        return
    try:
        import sentry_sdk

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("event", redact_text(event)[:80])
            request_id = current_request_id()
            if request_id:
                scope.set_tag("request_id", request_id)
            for name, value in tags.items():
                if name in SAFE_LOG_FIELDS:
                    scope.set_tag(name, _safe_field_value(name, value))
            sentry_sdk.capture_exception(error)
    except Exception:
        # Telemetry must never affect the application path it observes.
        return


def capture_operational_event(event: str, *, level: str = "error", **tags: Any) -> None:
    if not _STATE["sentry_enabled"]:
        return
    try:
        import sentry_sdk

        with sentry_sdk.new_scope() as scope:
            for name, value in tags.items():
                if name in SAFE_LOG_FIELDS:
                    scope.set_tag(name, _safe_field_value(name, value))
            sentry_sdk.capture_message(redact_text(event)[:120], level=level)
    except Exception:
        return


def flush_observability(timeout: float = 2.0) -> None:
    if not _STATE["sentry_enabled"]:
        return
    try:
        import sentry_sdk

        sentry_sdk.flush(timeout=max(0.0, min(float(timeout), 5.0)))
    except Exception:
        return


def _route_path(request: Any) -> str:
    try:
        route = request.match_info.route
        canonical = getattr(getattr(route, "resource", None), "canonical", "")
        if canonical:
            return sanitize_path(canonical)
    except Exception:
        pass
    return sanitize_path(getattr(request, "path", "/"))


_QUIET_PATHS = frozenset({
    "/health/live",
    "/health/ready",
    "/telegram/dz-seller/webhook",
})


async def request_observability_middleware(request: Any, handler: Any) -> Any:
    """aiohttp middleware: correlate, time and safely report each request."""

    from aiohttp import web

    external_id = request.headers.get(REQUEST_ID_HEADER, "")
    request_id = normalize_request_id(external_id)
    request["request_id"] = request_id
    context_token = _REQUEST_ID.set(request_id)
    started_at = time.monotonic()
    path = _route_path(request)
    status = 500

    try:
        try:
            import sentry_sdk

            if _STATE["sentry_enabled"]:
                sentry_sdk.set_tag("request_id", request_id)
        except Exception:
            pass

        try:
            response = await handler(request)
            status = int(getattr(response, "status", 200))
        except web.HTTPException as error:
            status = int(error.status)
            error.headers[REQUEST_ID_HEADER] = request_id
            raise
        except asyncio.CancelledError:
            status = 499
            raise
        except Exception as error:
            capture_exception(
                error,
                event="http.request.unhandled_exception",
                method=request.method,
                path=path,
                status=500,
            )
            log_event(
                "http.request.failed",
                level="error",
                method=request.method,
                path=path,
                status=500,
                error_type=type(error).__name__,
            )
            response = web.json_response(
                {
                    "ok": False,
                    "code": "INTERNAL_ERROR",
                    "request_id": request_id,
                },
                status=500,
            )
            status = 500

        if not getattr(response, "prepared", False):
            response.headers[REQUEST_ID_HEADER] = request_id
        return response
    finally:
        duration_ms = round((time.monotonic() - started_at) * 1000, 1)
        if path not in _QUIET_PATHS or status >= 400 or duration_ms >= 2000:
            log_event(
                "http.request.completed",
                level="error" if status >= 500 else "warning" if status >= 400 else "info",
                method=request.method,
                path=path,
                status=status,
                duration_ms=duration_ms,
                source="external" if external_id == request_id else "generated",
            )
        _REQUEST_ID.reset(context_token)
