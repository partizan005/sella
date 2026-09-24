"""Shared seller registration/readiness text policy.

This module intentionally has no DZ package imports so the Telegram polling
runtime can import it when bot.py is executed as a standalone module from
/app/bot, while package modules can import it as bot.seller_registration_policy.
"""

from __future__ import annotations

from typing import Any


def _text(value: Any) -> str:
    return str(value or "").strip()


def meaningful_text(value: Any, minimum: int) -> bool:
    content = _text(value)
    return (
        len(content) >= int(minimum)
        and len(set(content.casefold()) - set(" .,-_!")) >= 4
    )


def seller_shop_name_is_meaningful(value: Any) -> bool:
    name = _text(value)
    return (
        2 <= len(name) <= 100
        and any(character.isalpha() for character in name)
        and name.casefold()
        not in {"test", "тест", "тестовый магазин", "ок", "да"}
    )


def seller_description_is_meaningful(value: Any) -> bool:
    return meaningful_text(value, 20)
