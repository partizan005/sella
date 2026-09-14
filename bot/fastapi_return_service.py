"""Trusted PostgreSQL mutation adapters for returns and exchanges.

The browser supplies intent only. Buyer identity is Telegram-verified by the
transport, seller identity is server-resolved, and product/order snapshots plus
all inventory math remain inside the PostgreSQL RPCs.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


CREATE_RETURN_REQUEST_RPC = "dz_create_return_request"
BUYER_RETURN_ACTION_RPC = "dz_buyer_return_action"
SELLER_RETURN_ACTION_RPC = "dz_seller_return_action"

BUYER_RETURN_ACTIONS = frozenset(
    {
        "cancel_requested",
        "mark_return_handed_over",
        "confirm_refund_received",
        "report_refund_problem",
        "confirm_exchange_received",
    }
)
SELLER_RETURN_ACTIONS = frozenset(
    {
        "approve",
        "reject",
        "mark_received",
        "mark_refunded",
        "mark_exchange_preparing",
        "mark_exchange_handed_over",
    }
)
RETURN_TYPES = frozenset({"return", "exchange"})


@dataclass(frozen=True)
class ReturnServiceError(Exception):
    status: int
    message: str
    code: str = "RETURN_REQUEST_INVALID"

    def __str__(self) -> str:
        return self.message


def seller_has_normal_return_authority(seller) -> bool:
    return (
        isinstance(seller, dict)
        and seller.get("active") is True
        and str(seller.get("status") or "").strip().lower() == "active"
    )


def _bounded_text(value, *, field: str, maximum: int, required: bool = False):
    text = str(value or "").strip()
    if required and not text:
        raise ReturnServiceError(400, f"Missing {field}", f"INVALID_{field.upper()}")
    if len(text) > maximum:
        raise ReturnServiceError(400, f"Invalid {field}", f"INVALID_{field.upper()}")
    return text or None


def _relation_id(value, field: str) -> str:
    normalized = _bounded_text(value, field=field, maximum=100, required=True)
    if not all(char.isalnum() or char in "-_" for char in normalized):
        raise ReturnServiceError(400, f"Invalid {field}", f"INVALID_{field.upper()}")
    return normalized


def _uuid(value, field: str) -> str:
    try:
        return str(UUID(str(value or "")))
    except (TypeError, ValueError, AttributeError) as error:
        raise ReturnServiceError(400, f"Invalid {field}", f"INVALID_{field.upper()}") from error


def _positive_quantity(value) -> int:
    if isinstance(value, bool):
        raise ReturnServiceError(400, "Invalid quantity", "INVALID_QUANTITY")
    if isinstance(value, float) and not value.is_integer():
        raise ReturnServiceError(400, "Invalid quantity", "INVALID_QUANTITY")
    try:
        quantity = int(value)
    except (TypeError, ValueError) as error:
        raise ReturnServiceError(400, "Invalid quantity", "INVALID_QUANTITY") from error
    if quantity <= 0 or quantity > 10_000:
        raise ReturnServiceError(400, "Invalid quantity", "INVALID_QUANTITY")
    return quantity


def _rpc_payload(response) -> dict:
    data = getattr(response, "data", None)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        data = data[0]
    if not isinstance(data, dict):
        raise ReturnServiceError(500, "Некорректный ответ хранилища", "RETURN_STORAGE_INVALID")
    return dict(data)


def return_rpc_error(error: Exception) -> tuple[int, str, str]:
    raw = str(error or "").upper()
    mappings = {
        "AUTH_REQUIRED": (403, "Откройте DZ через Telegram"),
        "ORDER_NOT_FOUND": (403, "Заказ не найден или принадлежит другому покупателю"),
        "RETURN_ORDER_NOT_DONE": (409, "Возврат доступен только для завершённого заказа"),
        "RETURN_ITEM_NOT_FOUND": (404, "Товар в заказе не найден"),
        "RETURN_QUANTITY_EXCEEDED": (409, "Указанное количество уже возвращается или возвращено"),
        "DUPLICATE_IDEMPOTENCY_CONFLICT": (409, "Повторный запрос не совпадает с исходным"),
        "EXCHANGE_VARIANT_REQUIRED": (400, "Выберите вариант для обмена"),
        "EXCHANGE_SAME_VARIANT": (400, "Для обмена выберите другой размер или цвет"),
        "EXCHANGE_VARIANT_UNAVAILABLE": (409, "Нужного варианта сейчас нет в наличии"),
        "RETURN_REQUEST_NOT_FOUND": (404, "Заявка не найдена"),
        "RETURN_ACTION_NOT_ALLOWED": (409, "Действие недоступно на текущем этапе"),
        "RESTOCK_DISPOSITION_REQUIRED": (400, "Укажите состояние полученного товара"),
    }
    for code, (status, message) in mappings.items():
        if code in raw:
            return status, message, code
    return 500, "Не удалось безопасно обновить заявку", "RETURN_STORAGE_ERROR"


def _execute_rpc(client, name: str, params: dict) -> dict:
    try:
        return _rpc_payload(client.rpc(name, params).execute())
    except ReturnServiceError:
        raise
    except Exception as error:
        status, message, code = return_rpc_error(error)
        raise ReturnServiceError(status, message, code) from error


def create_return_request_sync(
    client,
    *,
    buyer_telegram_id: str,
    order_id: str,
    item_index,
    quantity,
    request_type: str,
    reason_code,
    reason_text,
    idempotency_key,
    exchange_size=None,
    exchange_color=None,
) -> dict:
    buyer = _bounded_text(
        buyer_telegram_id,
        field="buyer_telegram_id",
        maximum=64,
        required=True,
    )
    kind = str(request_type or "").strip().lower()
    if kind not in RETURN_TYPES:
        raise ReturnServiceError(400, "Invalid request_type", "INVALID_REQUEST_TYPE")
    if isinstance(item_index, bool):
        raise ReturnServiceError(400, "Invalid item_index", "INVALID_ITEM_INDEX")
    if isinstance(item_index, float) and not item_index.is_integer():
        raise ReturnServiceError(400, "Invalid item_index", "INVALID_ITEM_INDEX")
    try:
        index = int(item_index)
    except (TypeError, ValueError) as error:
        raise ReturnServiceError(400, "Invalid item_index", "INVALID_ITEM_INDEX") from error
    if index < 0 or index > 999:
        raise ReturnServiceError(400, "Invalid item_index", "INVALID_ITEM_INDEX")

    params = {
        "p_buyer_telegram_id": buyer,
        "p_order_id": _relation_id(order_id, "order_id"),
        "p_order_item_index": index,
        "p_quantity": _positive_quantity(quantity),
        "p_request_type": kind,
        "p_reason_code": _bounded_text(reason_code, field="reason_code", maximum=80, required=True),
        "p_reason_text": _bounded_text(reason_text, field="reason_text", maximum=1000),
        "p_idempotency_key": _uuid(idempotency_key, "idempotency_key"),
        "p_exchange_size": _bounded_text(exchange_size, field="exchange_size", maximum=80),
        "p_exchange_color": _bounded_text(exchange_color, field="exchange_color", maximum=80),
    }
    return _execute_rpc(client, CREATE_RETURN_REQUEST_RPC, params)


def buyer_return_action_sync(
    client,
    buyer_telegram_id: str,
    return_request_id,
    action: str,
) -> dict:
    normalized_action = str(action or "").strip().lower()
    if normalized_action not in BUYER_RETURN_ACTIONS:
        raise ReturnServiceError(400, "Invalid action", "INVALID_RETURN_ACTION")
    return _execute_rpc(
        client,
        BUYER_RETURN_ACTION_RPC,
        {
            "p_buyer_telegram_id": _bounded_text(
                buyer_telegram_id,
                field="buyer_telegram_id",
                maximum=64,
                required=True,
            ),
            "p_return_request_id": _uuid(return_request_id, "return_request_id"),
            "p_action": normalized_action,
        },
    )


def seller_return_action_sync(
    client,
    seller_id: str,
    actor_telegram_id: str,
    return_request_id,
    action: str,
    restock_disposition,
    note,
) -> dict:
    normalized_action = str(action or "").strip().lower()
    if normalized_action not in SELLER_RETURN_ACTIONS:
        raise ReturnServiceError(400, "Invalid action", "INVALID_RETURN_ACTION")
    disposition = str(restock_disposition or "").strip().lower() or None
    if disposition not in {None, "restock", "non_sellable"}:
        raise ReturnServiceError(400, "Invalid restock_disposition", "INVALID_RESTOCK_DISPOSITION")
    return _execute_rpc(
        client,
        SELLER_RETURN_ACTION_RPC,
        {
            "p_seller_id": _relation_id(seller_id, "seller_id"),
            "p_actor_telegram_id": _bounded_text(
                actor_telegram_id,
                field="actor_telegram_id",
                maximum=64,
                required=True,
            ),
            "p_return_request_id": _uuid(return_request_id, "return_request_id"),
            "p_action": normalized_action,
            "p_restock_disposition": disposition,
            "p_note": _bounded_text(note, field="note", maximum=1000),
        },
    )
