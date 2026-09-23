"""Framework-neutral order mutation services for the DZ FastAPI migration."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.dz_db_contract import (
    CREATE_CHECKOUT_RESERVATION_RPC,
    DB_ERROR_PREFIX,
    TRANSITION_ORDER_STATUS_RPC,
)
from bot.fastapi_read_service import (
    ADMIN_CHAT_ID,
    _fetch_product_variant_rows_sync,
    resolve_seller_for_user_sync,
)

ORDER_RESERVATION_HOURS = 24

ALLOWED_ORDER_STATUSES = frozenset({
    "pending", "📦 В сборке", "🏪 Готов к выдаче", "🚚 Отправлен", "✔️ Выполнен", "❌ Отменён",
    "accepted", "shipped", "done", "cancelled",
    "Принят", "Отправлен", "Выполнен", "Отменён", "✅ Принят",
})


class OrderMutationError(RuntimeError):
    def __init__(
        self,
        status: int,
        message: str,
        *,
        code: str | None = None,
        current_status: str | None = None,
        inventory_state: str | None = None,
        reload: bool = False,
    ) -> None:
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code
        self.current_status = current_status
        self.inventory_state = inventory_state
        self.reload = bool(reload)


@dataclass(frozen=True)
class CreatedOrder:
    order_id: str
    seller_id: str
    shop_name: str
    telegram_id: str | None
    total: int
    items: list[dict[str, Any]]
    pickup_city: str
    pickup_address: str
    reservation_expires_at: str | None
    inventory_state: str


@dataclass(frozen=True)
class CheckoutResult:
    reused: bool
    checkout_id: str
    reservation_expires_at: str | None
    reservation_hours: int
    orders: tuple[CreatedOrder, ...]
    total: int
    order_id: str
    buyer_telegram_id: str
    buyer_name: str
    buyer_phone: str
    delivery_method: str
    payment_method: str
    delivery_address: str


@dataclass(frozen=True)
class OrderTransitionResult:
    order_id: str
    seller_id: str
    seller_shop_name: str
    buyer_telegram_id: str | None
    buyer_address: str
    delivery_method: str
    status: str
    inventory_state: str | None
    reservation_expires_at: str | None
    unchanged: bool = False


def _rpc_json_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def _checkout_rpc_error(error: Exception) -> OrderMutationError:
    raw = str(error or "")
    marker = DB_ERROR_PREFIX
    token = raw.split(marker, 1)[1].split("\n", 1)[0] if marker in raw else ""
    code = token.split(":", 1)[0]
    messages = {
        "AUTH_REQUIRED": (403, "Откройте DZ через Telegram"),
        "INVALID_CHECKOUT_ID": (400, "Некорректный идентификатор оформления"),
        "CHECKOUT_ID_CONFLICT": (409, "Оформление уже принадлежит другому пользователю"),
        "INVALID_ITEMS": (400, "Корзина содержит некорректные товары"),
        "INVALID_QUANTITY": (400, "Некорректное количество товара"),
        "PRODUCT_NOT_FOUND": (409, "Один из товаров больше недоступен"),
        "PRODUCT_UNAVAILABLE": (409, "Один из товаров временно скрыт"),
        "SELLER_NOT_FOUND": (409, "Магазин больше недоступен"),
        "SELLER_INACTIVE": (409, "Магазин временно не принимает заказы"),
        "INVALID_SIZE": (409, "Выбранный размер больше недоступен"),
        "INVALID_COLOR": (409, "Выбранный цвет больше недоступен"),
        "INVALID_VARIANT": (409, "Выбранная комбинация размера и цвета больше недоступна"),
        "INSUFFICIENT_STOCK": (409, "Один из товаров уже закончился или его осталось меньше"),
        "PICKUP_UNAVAILABLE": (409, "Самовывоз для одного из магазинов недоступен"),
        "BUYER_ACTIVE_RESERVATION_LIMIT": (429, "У вас уже слишком много активных резервов. Завершите или отмените один из них"),
        "BUYER_ACTIVE_RESERVED_UNITS_LIMIT": (429, "Достигнут лимит товаров в активных резервах. Завершите или отмените один из них"),
        "ORDER_NOT_FOUND": (404, "Заказ не найден"),
    }
    status, message = messages.get(code, (500, "Не удалось безопасно оформить заказ"))
    return OrderMutationError(status, message, code=code or "CHECKOUT_FAILED")


def _order_transition_rpc_error(error: Exception) -> tuple[int, str, str]:
    raw = str(error or "")
    marker = DB_ERROR_PREFIX
    token = raw.split(marker, 1)[1].split("\n", 1)[0] if marker in raw else ""
    code = token.split(":", 1)[0]
    if code in {"ORDER_STATUS_TERMINAL", "INVALID_ORDER_STATUS_TRANSITION", "UNKNOWN_ORDER_STATUS"}:
        return 409, "Заказ уже изменён на другом устройстве", "ORDER_STATUS_CONFLICT"
    return 500, "Не удалось изменить статус заказа", "ORDER_STATUS_FAILED"


def _normalize_checkout_items(items_input: Any) -> list[dict[str, Any]]:
    if not isinstance(items_input, list) or not items_input or len(items_input) > 50:
        raise OrderMutationError(400, "Invalid items")
    aggregated: dict[tuple[str, str, str], dict[str, Any]] = {}
    for raw in items_input:
        if not isinstance(raw, dict):
            raise OrderMutationError(400, "Invalid item")
        product_id = str(raw.get("id") or "").strip()
        if not product_id:
            raise OrderMutationError(400, "Item missing id")
        try:
            qty = int(raw.get("qty", 0))
        except (TypeError, ValueError) as error:
            raise OrderMutationError(400, "Invalid qty") from error
        if qty < 1 or qty > 100:
            raise OrderMutationError(400, "Bad qty")
        size = str(raw.get("size") or "").strip()[:30]
        color = str(raw.get("color") or "").strip()[:30]
        key = (product_id, size.casefold(), color.casefold())
        row = aggregated.setdefault(key, {
            "id": product_id,
            "qty": 0,
            "size": size or None,
            "color": color or None,
        })
        row["qty"] += qty
        if row["qty"] > 100:
            raise OrderMutationError(400, "Bad qty")
    return list(aggregated.values())


def checkout_create_sync(client, buyer_telegram_id: str, data: dict[str, Any]) -> CheckoutResult:
    buyer_telegram_id = str(buyer_telegram_id or "").strip()
    buyer_name = str(data.get("buyer_name") or "").strip()
    buyer_phone = str(data.get("buyer_phone") or "").strip()
    delivery_method = str(data.get("delivery_method") or "").strip()
    payment_method = str(data.get("payment_method") or "").strip()
    delivery_address = str(data.get("delivery_address") or "").strip()

    if not buyer_name or len(buyer_name) > 100:
        raise OrderMutationError(400, "Invalid name")
    if not buyer_phone or len(buyer_phone) > 30:
        raise OrderMutationError(400, "Invalid phone")
    if delivery_method not in {"pickup", "ozon", "cdek"}:
        raise OrderMutationError(400, "Invalid delivery method")
    if payment_method not in {"online", "on_delivery", "ask_seller"}:
        raise OrderMutationError(400, "Invalid payment method")
    if delivery_method in {"ozon", "cdek"} and (not delivery_address or len(delivery_address) > 300):
        raise OrderMutationError(400, "Invalid delivery address")

    raw_checkout_id = str(data.get("checkout_id") or "").strip()
    if raw_checkout_id:
        try:
            checkout_id = str(uuid.UUID(raw_checkout_id))
        except (ValueError, AttributeError, TypeError) as error:
            raise OrderMutationError(400, "Invalid checkout_id") from error
    else:
        checkout_id = str(uuid.uuid4())

    items = _normalize_checkout_items(data.get("items"))
    product_ids = sorted({str(item["id"]) for item in items})
    products_response = (
        client.table("products")
        .select("id,name,price,seller_id,stock,size_stock,photo,sizes,colors,extra_fields")
        .in_("id", product_ids)
        .execute()
    )
    products = [row for row in (products_response.data or []) if isinstance(row, dict)]
    if len(products) != len(product_ids):
        raise OrderMutationError(400, "Product not found")
    products_by_id = {str(row["id"]): row for row in products}

    variants = _fetch_product_variant_rows_sync(
        client,
        product_ids=product_ids,
        include_unassigned=False,
        max_rows=10_000,
    )
    variants_by_key = {
        (
            str(row.get("product_id") or ""),
            str(row.get("size") or "").strip().casefold(),
            str(row.get("color") or "").strip().casefold(),
        ): row
        for row in variants
        if isinstance(row, dict)
    }

    seller_ids: set[str] = set()
    canonical_items: list[dict[str, Any]] = []
    total_calculated = 0
    for item in items:
        product_id = str(item["id"])
        product = products_by_id.get(product_id)
        if not product:
            raise OrderMutationError(400, "Product not found")
        try:
            price = int(product.get("price"))
        except (TypeError, ValueError) as error:
            raise OrderMutationError(500, "Bad product price") from error
        if price < 0 or price > 10_000_000:
            raise OrderMutationError(400, "Suspicious price")
        extra = product.get("extra_fields") if isinstance(product.get("extra_fields"), dict) else {}
        if extra.get("is_published") is False:
            raise OrderMutationError(409, f'Товар "{product.get("name") or ""}" временно недоступен')

        allowed_sizes = [v.strip() for v in str(product.get("sizes") or "").split(",") if v.strip()]
        allowed_colors = [v.strip() for v in str(product.get("colors") or "").split(",") if v.strip()]
        size_lookup = {v.casefold(): v for v in allowed_sizes}
        color_lookup = {v.casefold(): v for v in allowed_colors}
        requested_size = str(item.get("size") or "").strip()
        requested_color = str(item.get("color") or "").strip()

        if allowed_sizes:
            size = size_lookup.get(requested_size.casefold()) if requested_size else None
            if not size:
                raise OrderMutationError(400, f'Выберите доступный размер товара "{product.get("name") or ""}"')
        elif requested_size:
            raise OrderMutationError(400, "Invalid size")
        else:
            size = ""

        if allowed_colors:
            color = color_lookup.get(requested_color.casefold()) if requested_color else None
            if not color:
                raise OrderMutationError(400, f'Выберите доступный цвет товара "{product.get("name") or ""}"')
        elif requested_color:
            raise OrderMutationError(400, "Invalid color")
        else:
            color = ""

        variant = variants_by_key.get((product_id, size.casefold(), color.casefold()))
        if not variant:
            raise OrderMutationError(409, f'Выбранный вариант товара "{product.get("name") or ""}" недоступен')
        raw_price_override = variant.get("price_override")
        if raw_price_override not in (None, ""):
            try:
                price = int(raw_price_override)
            except (TypeError, ValueError) as error:
                raise OrderMutationError(500, "Bad variant price") from error
            if price < 1 or price > 10_000_000:
                raise OrderMutationError(500, "Bad variant price")
        try:
            stock = max(0, int(variant.get("stock") or 0))
        except (TypeError, ValueError):
            stock = 0
        qty = int(item["qty"])
        label = " / ".join(value for value in (size, color) if value)
        suffix = f" ({label})" if label else ""
        if stock <= 0:
            raise OrderMutationError(409, f'Товар "{product.get("name") or ""}"{suffix} закончился')
        if qty > stock:
            raise OrderMutationError(409, f'Недостаточно товара "{product.get("name") or ""}"{suffix}: осталось {stock} шт.')

        seller_id = str(product.get("seller_id") or "").strip()
        if not seller_id:
            raise OrderMutationError(400, "No valid sellers")
        seller_ids.add(seller_id)
        total_calculated += price * qty
        canonical_items.append({
            "id": product_id,
            "qty": qty,
            "size": size or None,
            "color": color or None,
        })

    sellers_response = (
        client.table("sellers")
        .select("id,telegram_id,shop_name,active,status,plan,plan_expires_at,pickup_city,pickup_address")
        .in_("id", sorted(seller_ids))
        .execute()
    )
    sellers = [row for row in (sellers_response.data or []) if isinstance(row, dict)]
    if len(sellers) != len(seller_ids):
        raise OrderMutationError(400, "Seller not found")
    for seller in sellers:
        if seller.get("active") is not True:
            raise OrderMutationError(403, "Seller inactive")
    if delivery_method == "pickup":
        missing = [str(s.get("shop_name") or "Магазин") for s in sellers if not str(s.get("pickup_address") or "").strip()]
        if missing:
            raise OrderMutationError(400, f"Самовывоз недоступен для: {', '.join(missing)}")
    sellers_by_id = {str(s["id"]): s for s in sellers}

    try:
        response = client.rpc(CREATE_CHECKOUT_RESERVATION_RPC, {
            "p_buyer_telegram_id": buyer_telegram_id,
            "p_checkout_id": checkout_id,
            "p_buyer_name": buyer_name,
            "p_buyer_phone": buyer_phone,
            "p_delivery_method": delivery_method,
            "p_payment_method": payment_method,
            "p_delivery_address": delivery_address,
            "p_items": canonical_items,
            "p_reservation_hours": ORDER_RESERVATION_HOURS,
        }).execute()
        payload = _rpc_json_payload(response)
    except Exception as error:
        raise _checkout_rpc_error(error) from error

    if payload.get("ok") is not True:
        raise OrderMutationError(500, "Не удалось создать резерв")
    rpc_orders = payload.get("orders")
    if not isinstance(rpc_orders, list) or not rpc_orders:
        raise OrderMutationError(500, "Заказы не были созданы")

    created: list[CreatedOrder] = []
    for row in rpc_orders:
        if not isinstance(row, dict):
            continue
        seller_id = str(row.get("seller_id") or "")
        seller = sellers_by_id.get(seller_id)
        if not seller:
            continue
        try:
            total = int(float(row.get("total") or 0))
        except (TypeError, ValueError):
            total = 0
        created.append(CreatedOrder(
            order_id=str(row.get("order_id") or ""),
            seller_id=seller_id,
            shop_name=str(seller.get("shop_name") or "Магазин"),
            telegram_id=str(seller.get("telegram_id")) if seller.get("telegram_id") not in (None, "") else None,
            total=total,
            items=[dict(item) for item in row.get("items", []) if isinstance(item, dict)],
            pickup_city=str(seller.get("pickup_city") or "").strip(),
            pickup_address=str(seller.get("pickup_address") or "").strip(),
            reservation_expires_at=row.get("reservation_expires_at"),
            inventory_state=str(row.get("inventory_state") or "reserved"),
        ))
    if not created:
        raise OrderMutationError(500, "Не удалось получить созданные заказы")

    try:
        total = int(float(payload.get("total") or total_calculated))
    except (TypeError, ValueError):
        total = total_calculated
    reservation_expires_at = payload.get("reservation_expires_at") or created[0].reservation_expires_at
    return CheckoutResult(
        reused=bool(payload.get("reused")),
        checkout_id=checkout_id,
        reservation_expires_at=reservation_expires_at,
        reservation_hours=ORDER_RESERVATION_HOURS,
        orders=tuple(created),
        total=total,
        order_id=created[0].order_id,
        buyer_telegram_id=buyer_telegram_id,
        buyer_name=buyer_name,
        buyer_phone=buyer_phone,
        delivery_method=delivery_method,
        payment_method=payment_method,
        delivery_address=delivery_address,
    )


def _order_row_sync(client, order_id: str, seller_id: str):
    response = (
        client.table("orders")
        .select("id,seller_id,buyer_telegram_id,status,inventory_state,delivery_method,buyer_address")
        .eq("id", str(order_id))
        .eq("seller_id", str(seller_id))
        .limit(1)
        .execute()
    )
    return response.data[0] if response.data else None


def order_status_update_sync(
    client,
    caller_telegram_id: str,
    requested_seller_id: str | None,
    order_id: str,
    status: str,
    client_address: str | None,
) -> OrderTransitionResult:
    order_id = str(order_id or "").strip()
    status = str(status or "").strip()
    if not order_id or not status:
        raise OrderMutationError(400, "Missing order_id or status")
    if status not in ALLOWED_ORDER_STATUSES:
        raise OrderMutationError(400, "Invalid status")

    seller, _ = resolve_seller_for_user_sync(client, caller_telegram_id, requested_seller_id)
    if not seller:
        raise OrderMutationError(403, "Seller not found")
    seller_id = str(seller["id"])
    order = _order_row_sync(client, order_id, seller_id)
    if not order:
        raise OrderMutationError(403, "Order not found or not yours")
    old_status = str(order.get("status") or "")
    if old_status == status:
        return OrderTransitionResult(
            order_id=order_id,
            seller_id=seller_id,
            seller_shop_name=str(seller.get("shop_name") or "Магазин"),
            buyer_telegram_id=str(order.get("buyer_telegram_id")) if order.get("buyer_telegram_id") not in (None, "") else None,
            buyer_address=str(order.get("buyer_address") or ""),
            delivery_method=str(order.get("delivery_method") or ""),
            status=status,
            inventory_state=order.get("inventory_state"),
            reservation_expires_at=None,
            unchanged=True,
        )

    role = "superadmin" if str(caller_telegram_id) == str(ADMIN_CHAT_ID) else "seller"
    request_id = append_audit_event_sync(
        client,
        actor_telegram_id=caller_telegram_id,
        actor_role=role,
        seller_id=seller_id,
        action="order.status_change",
        entity_type="order",
        entity_id=order_id,
        outcome="requested",
        client_address=client_address,
        metadata={"from_status": old_status, "to_status": status},
        required=True,
    )
    if not request_id:
        raise OrderMutationError(503, "Audit log unavailable", code="AUDIT_UNAVAILABLE")

    try:
        response = client.rpc(TRANSITION_ORDER_STATUS_RPC, {
            "p_order_id": order_id,
            "p_seller_id": seller_id,
            "p_new_status": status,
        }).execute()
        transition = _rpc_json_payload(response)
    except Exception as error:
        status_code, message, error_code = _order_transition_rpc_error(error)
        current = _order_row_sync(client, order_id, seller_id) or order
        current_status = str(current.get("status") or old_status)
        current_inventory = current.get("inventory_state")
        append_audit_event_sync(
            client,
            actor_telegram_id=caller_telegram_id,
            actor_role=role,
            seller_id=seller_id,
            action="order.status_change",
            entity_type="order",
            entity_id=order_id,
            outcome="failure",
            request_id=request_id,
            client_address=client_address,
            metadata={
                "from_status": old_status,
                "to_status": status,
                "current_status": current_status,
                "error_code": error_code,
            },
        )
        raise OrderMutationError(
            status_code,
            message,
            code=error_code,
            current_status=current_status,
            inventory_state=current_inventory,
            reload=error_code == "ORDER_STATUS_CONFLICT",
        ) from error

    if transition.get("ok") is not True:
        raise OrderMutationError(500, "Не удалось изменить статус заказа", code="ORDER_STATUS_FAILED")

    append_audit_event_sync(
        client,
        actor_telegram_id=caller_telegram_id,
        actor_role=role,
        seller_id=seller_id,
        action="order.status_change",
        entity_type="order",
        entity_id=order_id,
        outcome="success",
        request_id=request_id,
        client_address=client_address,
        metadata={
            "from_status": old_status,
            "to_status": status,
            "inventory_state": transition.get("inventory_state"),
        },
    )
    return OrderTransitionResult(
        order_id=order_id,
        seller_id=seller_id,
        seller_shop_name=str(seller.get("shop_name") or "Магазин"),
        buyer_telegram_id=str(order.get("buyer_telegram_id")) if order.get("buyer_telegram_id") not in (None, "") else None,
        buyer_address=str(order.get("buyer_address") or ""),
        delivery_method=str(order.get("delivery_method") or ""),
        status=status,
        inventory_state=transition.get("inventory_state"),
        reservation_expires_at=transition.get("reservation_expires_at"),
        unchanged=False,
    )
