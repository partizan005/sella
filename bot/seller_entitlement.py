"""Server-authoritative DZ seller entitlement and free-mode helpers.

The single source of truth is the PostgreSQL function
``public.seller_effective_entitlement`` (backed by ``platform_flags``).
This module only transports its values to Python callers; when the RPC is not
available (older test doubles or pre-migration local databases) it falls back
to the static plan capability table without inventing a second switch.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from bot.seller_plan_capabilities import (
    get_seller_plan_capability,
    seller_effective_plan,
)


logger = logging.getLogger(__name__)

RPC_SELLER_EFFECTIVE_ENTITLEMENT = "seller_effective_entitlement"
RPC_SELLER_FREE_MODE_ENABLED = "seller_free_mode_enabled"
RPC_AI_QUOTA_RESERVE = "dz_ai_quota_reserve"
RPC_AI_QUOTA_COMMIT = "dz_ai_quota_commit"
RPC_AI_QUOTA_REFUND = "dz_ai_quota_refund"
RPC_AI_QUOTA_MARK_AMBIGUOUS = "dz_ai_quota_mark_ambiguous"
RPC_ADMIN_SET_SELLER_FREE_MODE = "dz_admin_set_seller_free_mode"

AI_GENERATION_MAX_INPUT_BYTES = 16 * 1024
AI_GENERATION_MAX_OUTPUT_TOKENS = 800
AI_GENERATION_MAX_IMAGE_BYTES = 3 * 1024 * 1024

_RPC_UNAVAILABLE_MARKERS = (
    "pgrst202",
    "could not find the function",
    "does not exist",
    "schema cache",
)

_QUOTA_ERROR_CODES = {
    "AI_DAILY_LIMIT": (429, "Дневной лимит AI-генераций исчерпан. Попробуйте завтра"),
    "AI_GLOBAL_LIMIT": (429, "Общий дневной лимит AI на платформе исчерпан. Попробуйте завтра"),
    "AI_DISABLED": (403, "AI-генерация сейчас недоступна"),
    "AI_INPUT_TOO_LARGE": (413, "Слишком большой объём данных для AI-генерации"),
    "AI_OUTPUT_LIMIT_INVALID": (400, "Недопустимый лимит вывода AI-генерации"),
    "AI_RESERVATION_CONFLICT": (409, "Конфликт резервирования AI-генерации"),
}


class AIQuotaError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def _rpc_error_text(error: Exception) -> str:
    return " ".join(
        part
        for part in (
            str(error),
            str(getattr(error, "message", "") or ""),
            str(getattr(error, "details", "") or ""),
        )
        if part
    ).lower()


def _is_rpc_unavailable(error: Exception) -> bool:
    text = _rpc_error_text(error)
    return any(marker in text for marker in _RPC_UNAVAILABLE_MARKERS)


def _response_data(response: Any) -> Any:
    return getattr(response, "data", response)


def _first_row(data: Any) -> dict[str, Any] | None:
    if isinstance(data, list):
        if not data:
            return None
        data = data[0]
    return data if isinstance(data, dict) else None


def _seller_is_active(seller: dict[str, Any] | None) -> bool:
    if not isinstance(seller, dict):
        return True
    if "status" in seller and str(seller.get("status") or "").strip().lower() != "active":
        return False
    if "active" in seller and seller.get("active") is not True:
        return False
    return True


def _inactive_entitlement(seller: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "free_mode": False,
        "effective_plan": seller_effective_plan(seller),
        "product_limit": 0,
        "ai_enabled": False,
        "ai_daily_limit": 0,
    }


def _normalize_entitlement(row: dict[str, Any], seller: dict[str, Any]) -> dict[str, Any]:
    if not _seller_is_active(seller):
        return _inactive_entitlement(seller)
    product_limit = row.get("product_limit")
    if product_limit is not None:
        try:
            product_limit = max(0, int(product_limit))
        except (TypeError, ValueError):
            product_limit = None
    free_mode = bool(row.get("free_mode"))
    effective_plan = str(row.get("effective_plan") or "free").strip().lower()
    ai_daily_limit = row.get("ai_daily_limit")
    if ai_daily_limit is not None:
        try:
            ai_daily_limit = max(0, int(ai_daily_limit))
        except (TypeError, ValueError):
            ai_daily_limit = None
    return {
        "free_mode": free_mode,
        "effective_plan": effective_plan,
        "product_limit": product_limit,
        "ai_enabled": bool(row.get("ai_enabled", False)),
        "ai_daily_limit": ai_daily_limit,
    }


def _legacy_entitlement(seller: dict[str, Any] | None) -> dict[str, Any]:
    if not _seller_is_active(seller):
        return _inactive_entitlement(seller)
    plan = seller_effective_plan(seller)
    capability = get_seller_plan_capability(plan)
    return {
        "free_mode": False,
        "effective_plan": plan,
        "product_limit": capability.product_limit,
        "ai_enabled": capability.ai_description,
        "ai_daily_limit": None,
    }


def _seller_id(seller: dict[str, Any] | int | str | None) -> int | None:
    value = seller.get("id") if isinstance(seller, dict) else seller
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def fetch_seller_entitlement_sync(client: Any, seller: Any) -> dict[str, Any] | None:
    seller_id = _seller_id(seller)
    if seller_id is None or client is None or not hasattr(client, "rpc"):
        return None
    try:
        response = client.rpc(
            RPC_SELLER_EFFECTIVE_ENTITLEMENT,
            {"p_seller_id": seller_id},
        ).execute()
    except Exception as error:
        if _is_rpc_unavailable(error):
            return None
        logger.warning("seller_effective_entitlement RPC failed: %s", type(error).__name__)
        return None
    row = _first_row(_response_data(response))
    if row is None:
        return None
    return _normalize_entitlement(row, seller if isinstance(seller, dict) else {})


def seller_effective_entitlement_sync(client: Any, seller: Any) -> dict[str, Any]:
    entitlement = fetch_seller_entitlement_sync(client, seller)
    if entitlement is not None:
        return entitlement
    return _legacy_entitlement(seller if isinstance(seller, dict) else None)


def apply_seller_entitlement(
    seller: dict[str, Any] | None,
    entitlement: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not isinstance(seller, dict) or not isinstance(entitlement, dict):
        return seller
    result = dict(seller)
    result["__entitlement"] = entitlement
    return result


def seller_effective_product_limit_sync(client: Any, seller: Any) -> int | None:
    entitlement = seller_effective_entitlement_sync(client, seller)
    return entitlement["product_limit"]


def seller_effective_ai_sync(client: Any, seller: Any) -> tuple[bool, int | None]:
    entitlement = seller_effective_entitlement_sync(client, seller)
    return bool(entitlement["ai_enabled"]), entitlement["ai_daily_limit"]


def seller_free_mode_enabled_sync(client: Any) -> bool:
    # Payment switch fails closed: only an explicit boolean from the RPC
    # disables or enables paid subscriptions. Missing RPC, access errors and
    # malformed answers keep subscriptions blocked.
    if client is None or not hasattr(client, "rpc"):
        return True
    try:
        response = client.rpc(RPC_SELLER_FREE_MODE_ENABLED, {}).execute()
    except Exception as error:
        if _is_rpc_unavailable(error):
            return True
        logger.warning("seller_free_mode_enabled RPC failed: %s", type(error).__name__)
        return True
    data = _response_data(response)
    if isinstance(data, list):
        if len(data) != 1:
            return True
        data = data[0]
    if isinstance(data, dict):
        if "seller_free_mode_enabled" in data:
            data = data["seller_free_mode_enabled"]
        elif "enabled" in data:
            data = data["enabled"]
        else:
            return True
    if isinstance(data, bool):
        return data
    if isinstance(data, str) and data.strip().lower() in ("true", "false"):
        return data.strip().lower() == "true"
    return True


def payments_blocked_by_free_mode_sync(client: Any) -> bool:
    return seller_free_mode_enabled_sync(client)


def _quota_call(client: Any, rpc_name: str, params: dict[str, Any]) -> dict[str, Any]:
    if client is None or not hasattr(client, "rpc"):
        return {"changed": False, "skipped": True}
    try:
        response = client.rpc(rpc_name, params).execute()
    except Exception as error:
        text = _rpc_error_text(error)
        if _is_rpc_unavailable(error):
            return {"changed": False, "skipped": True}
        for code, (status, message) in _QUOTA_ERROR_CODES.items():
            if code.lower() in text:
                raise AIQuotaError(status, message, code=code) from error
        raise
    data = _response_data(response)
    if isinstance(data, list):
        data = data[0] if data else {}
    if isinstance(data, dict):
        return data
    if isinstance(data, str):
        try:
            import json

            parsed = json.loads(data)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


def reserve_ai_generation_sync(
    client: Any,
    seller_id: int,
    *,
    reservation_id: str | None = None,
    input_bytes: int,
    max_output_tokens: int = AI_GENERATION_MAX_OUTPUT_TOKENS,
) -> str:
    if int(input_bytes) > AI_GENERATION_MAX_INPUT_BYTES:
        raise AIQuotaError(
            413,
            _QUOTA_ERROR_CODES["AI_INPUT_TOO_LARGE"][1],
            code="AI_INPUT_TOO_LARGE",
        )
    if int(max_output_tokens) > AI_GENERATION_MAX_OUTPUT_TOKENS:
        raise AIQuotaError(
            400,
            _QUOTA_ERROR_CODES["AI_OUTPUT_LIMIT_INVALID"][1],
            code="AI_OUTPUT_LIMIT_INVALID",
        )
    reservation = str(reservation_id or uuid.uuid4())
    try:
        result = _quota_call(
            client,
            RPC_AI_QUOTA_RESERVE,
            {
                "p_seller_id": int(seller_id),
                "p_reservation_id": reservation,
                "p_input_bytes": max(1, int(input_bytes)),
                "p_max_output_tokens": max(1, int(max_output_tokens)),
            },
        )
    except AIQuotaError:
        raise
    except Exception as error:
        logger.warning("AI quota reserve RPC failed: %s", type(error).__name__)
        raise AIQuotaError(
            503,
            "Сервис AI-квот временно недоступен. Попробуйте позже",
            code="AI_QUOTA_UNAVAILABLE",
        ) from error
    if (
        not isinstance(result, dict)
        or result.get("skipped")
        or result.get("ok") is not True
    ):
        # Fail closed: without a confirmed reservation the provider must not
        # be called and the platform budget is not spent.
        raise AIQuotaError(
            503,
            "Сервис AI-квот временно недоступен. Попробуйте позже",
            code="AI_QUOTA_UNAVAILABLE",
        )
    return reservation


def commit_ai_generation_sync(client: Any, reservation_id: str) -> dict[str, Any]:
    return _quota_call(
        client,
        RPC_AI_QUOTA_COMMIT,
        {"p_reservation_id": str(reservation_id)},
    )


def refund_ai_generation_sync(
    client: Any,
    reservation_id: str,
    reason: str | None = None,
) -> dict[str, Any]:
    return _quota_call(
        client,
        RPC_AI_QUOTA_REFUND,
        {"p_reservation_id": str(reservation_id), "p_reason": reason},
    )


def mark_ai_generation_ambiguous_sync(
    client: Any,
    reservation_id: str,
    reason: str | None = None,
) -> dict[str, Any]:
    return _quota_call(
        client,
        RPC_AI_QUOTA_MARK_AMBIGUOUS,
        {"p_reservation_id": str(reservation_id), "p_reason": reason},
    )


def set_seller_free_mode_sync(
    client: Any,
    *,
    enabled: bool,
    actor_telegram_id: str,
    reason: str | None = None,
    ai_daily_limit: int | None = None,
    ai_daily_global_limit: int | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "p_enabled": bool(enabled),
        "p_actor_telegram_id": str(actor_telegram_id),
        "p_reason": reason,
    }
    if ai_daily_limit is not None:
        params["p_ai_daily_limit_per_seller"] = int(ai_daily_limit)
    if ai_daily_global_limit is not None:
        params["p_ai_daily_global_limit"] = int(ai_daily_global_limit)
    response = client.rpc(RPC_ADMIN_SET_SELLER_FREE_MODE, params).execute()
    data = _response_data(response)
    if isinstance(data, list):
        data = data[0] if data else {}
    return data if isinstance(data, dict) else {}


def is_definite_provider_failure(code: str | None) -> bool:
    """True only when the provider provably did not start generation."""
    return str(code or "") in {
        "AI_NOT_CONFIGURED",
        "AI_RATE_LIMITED",
        "AI_ACCESS_REQUIRED",
        "AI_BILLING_REQUIRED",
        "AI_MODEL_UNAVAILABLE",
        "AI_PROVIDER_PRECONDITION",
        "AI_PROVIDER_IMAGE_REJECTED",
        "AI_PROVIDER_INVALID_REQUEST",
        "AI_PROVIDER_NOT_CONFIGURED",
    }
