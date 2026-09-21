"""Canonical seller activation journey for the first DZ pilot sellers.

PILOT-3 intentionally derives progress from existing authoritative seller,
product, order and audit data. No browser-owned progress flags or new database
state are introduced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


PILOT3_VERSION = "PILOT3.0"
PILOT10_GRANT_REASON = "pilot10"


@dataclass(frozen=True)
class SellerActivationTask:
    key: str
    title: str
    done: bool
    action: str
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "title": self.title,
            "done": self.done,
            "action": self.action,
            "detail": self.detail,
        }


def _text(value: Any) -> str:
    return str(value or "").strip()


def _published(product: dict[str, Any]) -> bool:
    extra = product.get("extra_fields")
    if isinstance(extra, dict) and extra.get("is_published") is False:
        return False
    return True


def _cancelled(status: Any) -> bool:
    value = _text(status).lower()
    return "cancel" in value or "отмен" in value


def _completed(status: Any) -> bool:
    value = _text(status).lower()
    if not value:
        return False
    return any(
        marker in value
        for marker in (
            "done",
            "complete",
            "completed",
            "выполн",
            "заверш",
            "достав",
        )
    )


def _pilot10_success(event: dict[str, Any] | None) -> bool:
    if not event:
        return False
    metadata = event.get("metadata")
    if not isinstance(metadata, dict):
        return False
    return (
        _text(event.get("action")) == "seller.change_plan"
        and _text(event.get("outcome")).lower() == "success"
        and _text(metadata.get("grant_reason")).lower() == PILOT10_GRANT_REASON
    )


def build_seller_activation_summary(
    seller: dict[str, Any] | None,
    products: list[dict[str, Any]] | None,
    orders: list[dict[str, Any]] | None,
    *,
    pilot10_event: dict[str, Any] | None = None,
    founding_number: int | None = None,
) -> dict[str, Any]:
    seller = seller or {}
    products = [row for row in (products or []) if isinstance(row, dict)]
    orders = [row for row in (orders or []) if isinstance(row, dict)]

    identity_done = all(
        (
            _text(seller.get("shop_name")),
            _text(seller.get("description")),
            _text(seller.get("logo")),
        )
    )
    contact_done = bool(_text(seller.get("phone")))
    fulfillment_done = bool(
        _text(seller.get("delivery_info"))
        or (
            _text(seller.get("pickup_city"))
            and _text(seller.get("pickup_address"))
        )
    )
    returns_done = bool(_text(seller.get("return_policy")))
    published_products = [product for product in products if _published(product)]
    catalog_done = bool(published_products)

    launch_tasks = [
        SellerActivationTask(
            key="identity",
            title="Оформите магазин",
            done=identity_done,
            action="profile",
            detail="Название, описание и логотип",
        ),
        SellerActivationTask(
            key="contact",
            title="Добавьте контакт",
            done=contact_done,
            action="profile",
            detail="Телефон для связи по заказам",
        ),
        SellerActivationTask(
            key="fulfillment",
            title="Настройте получение",
            done=fulfillment_done,
            action="profile",
            detail="Доставка или точка самовывоза",
        ),
        SellerActivationTask(
            key="returns",
            title="Укажите возврат",
            done=returns_done,
            action="profile",
            detail="Понятные условия для покупателя",
        ),
        SellerActivationTask(
            key="catalog",
            title="Опубликуйте первый товар",
            done=catalog_done,
            action="products",
            detail="Минимум одна карточка в продаже",
        ),
    ]

    active_orders = [order for order in orders if not _cancelled(order.get("status"))]
    has_order = bool(active_orders)
    has_completed_order = any(_completed(order.get("status")) for order in active_orders)

    done_count = sum(1 for task in launch_tasks if task.done)
    launch_complete = done_count == len(launch_tasks)
    progress = round(done_count / len(launch_tasks) * 100)

    if not launch_complete:
        stage = "launch"
        stage_title = "Запуск магазина"
        next_task = next(task for task in launch_tasks if not task.done)
        next_action = {
            "type": "workspace",
            "view": next_task.action,
            "label": next_task.title,
        }
    elif not has_order:
        stage = "live"
        stage_title = "Магазин готов"
        next_action = {
            "type": "share",
            "view": None,
            "label": "Поделиться магазином",
        }
    elif not has_completed_order:
        stage = "first_order"
        stage_title = "Первый заказ получен"
        next_action = {
            "type": "workspace",
            "view": "orders",
            "label": "Обработать первый заказ",
        }
    else:
        stage = "operating"
        stage_title = "Магазин работает"
        next_action = None

    founding = _pilot10_success(pilot10_event)

    return {
        "version": PILOT3_VERSION,
        "stage": stage,
        "stage_title": stage_title,
        "launch_complete": launch_complete,
        "progress": progress,
        "launch_done": done_count,
        "launch_total": len(launch_tasks),
        "tasks": [task.as_dict() for task in launch_tasks],
        "milestones": {
            "first_product": catalog_done,
            "first_order": has_order,
            "first_completed_order": has_completed_order,
        },
        "counts": {
            "products": len(products),
            "published_products": len(published_products),
            "orders": len(orders),
            "active_orders": len(active_orders),
        },
        "next_action": next_action,
        "founding_seller": founding,
        "founding_seller_number": founding_number if founding else None,
        "founding_granted_at": (
            pilot10_event.get("created_at")
            if founding and pilot10_event
            else None
        ),
    }


def latest_pilot10_success(
    rows: list[dict[str, Any]] | None,
) -> dict[str, Any] | None:
    matches = [row for row in (rows or []) if _pilot10_success(row)]
    if not matches:
        return None
    return max(
        matches,
        key=lambda row: (
            _text(row.get("created_at")),
            int(row.get("id") or 0),
        ),
    )


def founding_seller_numbers(
    rows: list[dict[str, Any]] | None,
) -> dict[str, int]:
    matches = [row for row in (rows or []) if _pilot10_success(row)]
    matches.sort(
        key=lambda row: (
            _text(row.get("created_at")),
            int(row.get("id") or 0),
        )
    )
    result: dict[str, int] = {}
    for row in matches:
        seller_id = _text(row.get("seller_id"))
        if seller_id and seller_id not in result:
            result[seller_id] = len(result) + 1
    return result
