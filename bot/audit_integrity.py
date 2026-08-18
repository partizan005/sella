"""Request-scoped audit terminal integrity for DZ trusted mutations.

The existing audit RPC remains the only persistence authority. This module wraps
`api.record_audit_event` so a successful `requested` record is tracked on the
current aiohttp request. If the handler returns or raises without writing a
matching `success`/`failure`, the middleware appends a sanitized failure record.

No request bodies, raw IPs, phone numbers, emails, tokens, or arbitrary metadata
are retained by this guard.
"""

from __future__ import annotations

from aiohttp import web


_PENDING_KEY = "dz_audit_pending_requests"
_INSTALLED_KEY = "dz_audit_integrity_installed"
_TERMINAL_OUTCOMES = frozenset({"success", "failure"})


def _pending(request) -> dict:
    current = request.get(_PENDING_KEY)
    if isinstance(current, dict):
        return current
    current = {}
    request[_PENDING_KEY] = current
    return current


def install(app: web.Application, *, api_module) -> None:
    """Install once before the aiohttp application is frozen."""
    if app.get(_INSTALLED_KEY):
        return

    original = api_module.record_audit_event
    if getattr(original, "_dz_audit_integrity_wrapped", False):
        app[_INSTALLED_KEY] = True
        return

    def tracked_record(request, *args, **kwargs):
        outcome = str(kwargs.get("outcome") or "").strip().lower()
        request_id = str(kwargs.get("request_id") or "").strip()
        result = original(request, *args, **kwargs)

        if request is None:
            return result

        if outcome == "requested" and result:
            correlation_id = str(result)
            _pending(request)[correlation_id] = {
                "actor_telegram_id": kwargs.get("actor_telegram_id"),
                "actor_role": kwargs.get("actor_role"),
                "seller_id": kwargs.get("seller_id"),
                "action": kwargs.get("action"),
                "entity_type": kwargs.get("entity_type"),
                "entity_id": kwargs.get("entity_id"),
            }
        elif outcome in _TERMINAL_OUTCOMES and request_id and result:
            _pending(request).pop(request_id, None)

        return result

    tracked_record._dz_audit_integrity_wrapped = True
    tracked_record._dz_audit_integrity_original = original
    api_module.record_audit_event = tracked_record

    def close_pending(request, http_status: int, *, exception_type: str = "") -> None:
        pending = dict(_pending(request))
        if not pending:
            return

        for request_id, context in pending.items():
            metadata = {
                "error_code": "AUDIT_TERMINAL_OUTCOME_MISSING",
                "http_status": int(http_status or 500),
            }
            if exception_type:
                metadata["exception_type"] = str(exception_type)[:80]
            try:
                original(
                    request,
                    actor_telegram_id=context.get("actor_telegram_id"),
                    actor_role=context.get("actor_role"),
                    seller_id=context.get("seller_id"),
                    action=context.get("action"),
                    entity_type=context.get("entity_type"),
                    entity_id=context.get("entity_id"),
                    outcome="failure",
                    request_id=request_id,
                    metadata=metadata,
                    required=False,
                )
            finally:
                _pending(request).pop(request_id, None)

    @web.middleware
    async def audit_terminal_middleware(request, handler):
        try:
            response = await handler(request)
        except Exception as error:
            close_pending(
                request,
                500,
                exception_type=type(error).__name__,
            )
            raise

        close_pending(request, getattr(response, "status", 500))
        return response

    app.middlewares.append(audit_terminal_middleware)
    app[_INSTALLED_KEY] = True
