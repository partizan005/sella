#!/usr/bin/env python3
"""Static regression gate for NEVO Stage 13.13 order-status conflict UX."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "bot" / "api.py"
BOT = ROOT / "bot" / "bot.py"
ADMIN = ROOT / "webapp" / "admin.html"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def function_body(source: str, start_marker: str, end_marker: str) -> str:
    require(start_marker in source, f"Missing function marker: {start_marker}")
    tail = source.split(start_marker, 1)[1]
    require(end_marker in tail, f"Missing function boundary after: {start_marker}")
    return tail.split(end_marker, 1)[0]


def main() -> int:
    api_text = API.read_text(encoding="utf-8")
    bot_text = BOT.read_text(encoding="utf-8")
    admin_text = ADMIN.read_text(encoding="utf-8")

    compile(api_text, str(API), "exec")
    compile(bot_text, str(BOT), "exec")

    require('API_VERSION = "3C.20.1"' in api_text, "API version was not bumped")
    require('BOT_BUILD = "3C.10.1"' in bot_text, "Bot version was not bumped")

    api_status_body = function_body(
        api_text,
        "async def update_order_status(request):",
        "\nasync def add_product(request):",
    )
    for token in (
        "_order_transition_rpc_error",
        '"ORDER_STATUS_CONFLICT"',
        '"current_status"',
        '"reload"',
        "rejected safely",
        'outcome="failure"',
    ):
        require(token in api_status_body, f"API conflict handling missing: {token}")
    require(
        "_checkout_rpc_error(transition_error)" not in api_status_body,
        "Order transition still uses checkout error mapping",
    )
    require(
        "atomic transition failed: {transition_error}" not in api_status_body,
        "Raw database transition error is still logged",
    )

    bot_status_body = function_body(
        bot_text,
        '@dp.callback_query(lambda c: c.data.startswith("order_status_"))',
        '\n@dp.message(F.text == "💬 Поддержка")',
    )
    for token in (
        "_order_transition_error_code",
        "_order_status_reply_markup",
        "ORDER_STATUS_TERMINAL",
        "INVALID_ORDER_STATUS_TRANSITION",
        "Заказ уже изменён на другом устройстве. Статус обновлён.",
        "rejected safely",
    ):
        require(token in bot_status_body, f"Bot conflict handling missing: {token}")
    require(
        "await bot.send_message" not in bot_status_body.split("except Exception as error:", 1)[1].split(
            "# Получаем заказ и shop_name", 1
        )[0],
        "Rejected bot transition may notify the buyer",
    )

    admin_status_body = function_body(
        admin_text,
        "async function updateOrderStatus(orderId, status, btn) {",
        "\nlet editingProductId = null;",
    )
    for token in (
        "ORDER_STATUS_CONFLICT",
        "result.current_status",
        "Заказ уже изменён на другом устройстве",
        "await loadOrders(ordersPage)",
    ):
        require(token in admin_status_body, f"Admin conflict UX missing: {token}")
    require(
        admin_status_body.index("showToast('Заказ уже изменён на другом устройстве')")
        < admin_status_body.index("await loadOrders(ordersPage)"),
        "Conflict message should be shown before the refresh",
    )

    print("Stage 13.13 order status conflict UX: PASSED")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print(f"Stage 13.13 order status conflict UX: FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
