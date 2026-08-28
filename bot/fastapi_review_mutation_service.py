"""Framework-neutral verified-review mutations for DZ FastAPI.

PostgreSQL RPCs remain the sole authority for purchase eligibility, ownership,
review upsert/delete semantics, and rating side effects. The synchronous
Supabase SDK calls in this module must be executed from FastAPI via a worker
thread.
"""

from __future__ import annotations

from typing import Any

from bot.dz_db_contract import (
    DB_ERROR_PREFIX,
    DELETE_VERIFIED_REVIEW_RPC,
    SAVE_VERIFIED_REVIEW_RPC,
)


class ReviewMutationServiceError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)


def _rpc_json_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def review_rpc_error(error: Exception) -> tuple[int, str]:
    raw = str(error or "")
    marker = DB_ERROR_PREFIX
    token = raw.split(marker, 1)[1].split("\n", 1)[0] if marker in raw else ""
    code = token.split(":", 1)[0]
    messages = {
        "INVALID_REVIEW_TARGET": (400, "Некорректный товар или заказ"),
        "INVALID_STARS": (400, "Оценка должна быть от 1 до 5"),
        "PURCHASE_REQUIRED": (403, "Отзыв можно оставить только после получения товара"),
        "PRODUCT_NOT_IN_ORDER": (403, "Этот товар не найден в завершённом заказе"),
        "REVIEW_NOT_FOUND": (404, "Отзыв не найден"),
        "REVIEW_STORAGE": (503, "Хранилище отзывов обновляется. Повторите через минуту"),
    }
    if code in messages:
        return messages[code]

    lowered = raw.lower()
    if (
        "buyer_telegram_id" in lowered
        or "invalid input syntax for type bigint" in lowered
        or "null value in column" in lowered
    ):
        return 503, "Нужно применить SQL Stage 5.3 для совместимости отзывов"
    return 500, "Не удалось безопасно сохранить отзыв"


def save_verified_review_sync(
    client,
    buyer_telegram_id: str,
    order_id: str,
    product_id: str,
    stars: int,
    comment: str | None,
) -> dict[str, Any]:
    try:
        response = client.rpc(
            SAVE_VERIFIED_REVIEW_RPC,
            {
                "p_buyer_telegram_id": str(buyer_telegram_id),
                "p_order_id": order_id,
                "p_product_id": product_id,
                "p_stars": int(stars),
                "p_comment": comment,
            },
        ).execute()
        return _rpc_json_payload(response)
    except Exception as error:
        status, message = review_rpc_error(error)
        raise ReviewMutationServiceError(status, message) from error


def delete_verified_review_sync(
    client,
    buyer_telegram_id: str,
    review_id: str,
) -> dict[str, Any]:
    try:
        response = client.rpc(
            DELETE_VERIFIED_REVIEW_RPC,
            {
                "p_buyer_telegram_id": str(buyer_telegram_id),
                "p_review_id": review_id,
            },
        ).execute()
        return _rpc_json_payload(response)
    except Exception as error:
        status, message = review_rpc_error(error)
        raise ReviewMutationServiceError(status, message) from error
