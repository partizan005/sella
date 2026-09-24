"""Canonical seller activation journey for the first DZ pilot sellers.

PILOT-3 intentionally derives progress from existing authoritative seller,
product, order and audit data. No browser-owned progress flags or new database
state are introduced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from bot.store_merchandising_service import public_product_is_published
from bot.product_color_media import iter_color_media_urls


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


def _https_url(value: Any) -> bool:
    try:
        parsed = urlsplit(_text(value))
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False


def _meaningful(value: Any, minimum: int) -> bool:
    content = _text(value)
    return len(content) >= minimum and len(set(content.casefold()) - set(" .,-_!")) >= 4


def _shop_name(value: Any) -> bool:
    name = _text(value)
    return (
        2 <= len(name) <= 100
        and any(character.isalpha() for character in name)
        and name.casefold() not in {"test", "тест", "тестовый магазин", "ок", "да"}
    )


def seller_shop_name_is_meaningful(value: Any) -> bool:
    """Public registration/readiness authority for seller shop names."""
    return _shop_name(value)


def seller_description_is_meaningful(value: Any) -> bool:
    """Public registration/readiness authority for seller descriptions."""
    return _meaningful(value, 20)


def _positive_price(value: Any) -> bool:
    try:
        if isinstance(value, bool):
            return False
        amount = float(value)
        return amount.is_integer() and 0 < amount <= 10_000_000
    except (TypeError, ValueError, OverflowError):
        return False


def _product_blocker(product: dict[str, Any], variants: list[dict[str, Any]]) -> tuple[str, str] | None:
    if _text(product.get("variant_inventory_status")) == "needs_setup":
        return "variant_setup", "Настройте варианты опубликованного товара"
    if not _positive_price(product.get("price")):
        return "price", "Укажите корректную цену опубликованного товара"
    media = [product.get("photo"), *(product.get("photos") or [] if isinstance(product.get("photos"), list) else [])]
    color_media = product.get("color_media")
    if isinstance(color_media, dict):
        media.extend(iter_color_media_urls(color_media))
    if not any(_https_url(url) for url in media):
        return "media", "Добавьте фото опубликованного товара"
    exact = [row for row in variants if str(row.get("product_id")) == str(product.get("id"))]
    has_options = bool(_text(product.get("sizes")) or _text(product.get("colors")))
    if exact:
        buyable = any(
            row.get("is_unassigned") is False
            and _positive_price(row.get("price_override") if row.get("price_override") is not None else product.get("price"))
            and _positive_price(row.get("stock"))
            for row in exact
        )
    elif has_options:
        buyable = False
    else:
        buyable = _positive_price(product.get("stock"))
    if not buyable:
        return "exact_sku", "Добавьте доступный остаток точного варианта товара"
    return None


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
    variants: list[dict[str, Any]] | None = None,
    pilot10_event: dict[str, Any] | None = None,
    founding_number: int | None = None,
) -> dict[str, Any]:
    seller = seller or {}
    products = [row for row in (products or []) if isinstance(row, dict)]
    orders = [row for row in (orders or []) if isinstance(row, dict)]
    variants = [row for row in (variants or []) if isinstance(row, dict)]

    blockers: list[dict[str, Any]] = []
    def block(task: str, code: str, detail: str, count: int = 0) -> None:
        blockers.append({"task": task, "code": code, "detail": detail,
                         "view": "products" if task == "catalog" else "profile", "count": count})

    if not seller_shop_name_is_meaningful(seller.get("shop_name")):
        block("identity", "shop_name", "Укажите название магазина")
    if not seller_description_is_meaningful(seller.get("description")):
        block("identity", "description", "Опишите магазин подробнее")
    if not _https_url(seller.get("logo")):
        block("identity", "logo", "Загрузите логотип магазина")
    identity_done = not any(row["task"] == "identity" for row in blockers)
    contact_done = bool(_text(seller.get("phone")))
    if not contact_done:
        block("contact", "phone", "Добавьте телефон для заказов")
    fulfillment_done = bool(
        _text(seller.get("delivery_info"))
        or (
            _text(seller.get("pickup_city"))
            and _text(seller.get("pickup_address"))
        )
    )
    if not fulfillment_done:
        block("fulfillment", "delivery_or_pickup", "Укажите доставку или город и адрес самовывоза")
    returns_done = _meaningful(seller.get("return_policy"), 20)
    if not returns_done:
        block("returns", "return_policy", "Опишите условия возврата и обмена")
    published_products = [product for product in products if public_product_is_published(product)]
    product_blockers: dict[str, int] = {}
    ready_products = 0
    for product in published_products:
        problem = _product_blocker(product, variants)
        if problem:
            product_blockers[problem[0]] = product_blockers.get(problem[0], 0) + 1
        else:
            ready_products += 1
    for code, detail in (
        ("variant_setup", "Настройте варианты опубликованных товаров"),
        ("price", "Исправьте цены опубликованных товаров"),
        ("media", "Добавьте фото опубликованных товаров"),
        ("exact_sku", "Добавьте доступные точные остатки товаров"),
    ):
        if product_blockers.get(code):
            block("catalog", code, detail, product_blockers[code])
    if not published_products:
        block("catalog", "no_published_product", "Опубликуйте первый товар")
    catalog_done = bool(ready_products) and not product_blockers

    launch_tasks = [
        SellerActivationTask(
            key="identity",
            title="Оформите магазин",
            done=identity_done,
            action="profile",
            detail=next((row["detail"] for row in blockers if row["task"] == "identity"), "Название, описание и логотип"),
        ),
        SellerActivationTask(
            key="contact",
            title="Добавьте контакт",
            done=contact_done,
            action="profile",
            detail=next((row["detail"] for row in blockers if row["task"] == "contact"), "Телефон для связи по заказам"),
        ),
        SellerActivationTask(
            key="fulfillment",
            title="Настройте получение",
            done=fulfillment_done,
            action="profile",
            detail=next((row["detail"] for row in blockers if row["task"] == "fulfillment"), "Доставка или точка самовывоза"),
        ),
        SellerActivationTask(
            key="returns",
            title="Укажите возврат",
            done=returns_done,
            action="profile",
            detail=next((row["detail"] for row in blockers if row["task"] == "returns"), "Понятные условия для покупателя"),
        ),
        SellerActivationTask(
            key="catalog",
            title="Опубликуйте первый товар",
            done=catalog_done,
            action="products",
            detail=next((row["detail"] for row in blockers if row["task"] == "catalog"), "Минимум одна карточка в продаже"),
        ),
    ]

    active_orders = [order for order in orders if not _cancelled(order.get("status"))]
    has_order = bool(active_orders)
    has_completed_order = any(_completed(order.get("status")) for order in active_orders)

    done_count = sum(1 for task in launch_tasks if task.done)
    next_blocker = blockers[0] if blockers else None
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
        "blockers": blockers,
        "next_blocker": next_blocker,
        "milestones": {
            "first_product": catalog_done,
            "first_order": has_order,
            "first_completed_order": has_completed_order,
        },
        "counts": {
            "products": len(products),
            "published_products": len(published_products),
            "purchase_ready_products": ready_products,
            "blocking_products": sum(product_blockers.values()),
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
