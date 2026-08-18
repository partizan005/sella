"""Opaque seller contact-routing tokens shared by DZ API and marketplace bot.

The public/browser surface receives only signed opaque tokens. Telegram numeric
seller IDs remain server-side and are resolved only inside trusted runtimes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re


_TOKEN_RE = re.compile(r"^v1_([co])_([0-9a-z]+)_([A-Za-z0-9_-]{16})$")
_BOT_TOKEN_RE = re.compile(r"^v1_b_([0-9a-z]+)_([A-Za-z0-9_-]{16})$")
_SCOPE_TO_CODE = {"catalog": "c", "order": "o"}
_CODE_TO_SCOPE = {value: key for key, value in _SCOPE_TO_CODE.items()}
_DOMAIN = b"dz-seller-contact-v1\x00"


def _routing_secret() -> bytes:
    value = (
        os.getenv("DZ_CONTACT_ROUTE_SECRET", "").strip()
        or os.getenv("BOT_TOKEN", "").strip()
    )
    if not value:
        raise RuntimeError(
            "DZ_CONTACT_ROUTE_SECRET or BOT_TOKEN is required for seller contact routing"
        )
    return value.encode("utf-8")


def _base36_encode(value: int) -> str:
    number = int(value)
    if number <= 0:
        raise ValueError("seller_id must be positive")
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    encoded = ""
    while number:
        number, remainder = divmod(number, 36)
        encoded = alphabet[remainder] + encoded
    return encoded


def _base36_decode(value: str) -> int:
    try:
        number = int(str(value), 36)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid seller id") from error
    if number <= 0:
        raise ValueError("invalid seller id")
    return number


def _signature(payload: str) -> str:
    digest = hmac.new(
        _routing_secret(),
        _DOMAIN + payload.encode("ascii"),
        hashlib.sha256,
    ).digest()[:12]
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def make_contact_token(seller_id: int, *, scope: str) -> str:
    code = _SCOPE_TO_CODE.get(str(scope or "").strip().lower())
    if not code:
        raise ValueError("unsupported contact scope")
    payload = f"{code}_{_base36_encode(seller_id)}"
    return f"v1_{payload}_{_signature(payload)}"


def parse_contact_token(token: str) -> tuple[int, str]:
    match = _TOKEN_RE.fullmatch(str(token or "").strip())
    if not match:
        raise ValueError("invalid contact token")
    code, encoded_id, supplied_signature = match.groups()
    payload = f"{code}_{encoded_id}"
    expected_signature = _signature(payload)
    if not hmac.compare_digest(supplied_signature, expected_signature):
        raise ValueError("invalid contact token")
    return _base36_decode(encoded_id), _CODE_TO_SCOPE[code]


def make_bot_contact_token(seller_id: int) -> str:
    payload = f"b_{_base36_encode(seller_id)}"
    return f"v1_{payload}_{_signature(payload)}"


def parse_bot_contact_token(token: str) -> int:
    match = _BOT_TOKEN_RE.fullmatch(str(token or "").strip())
    if not match:
        raise ValueError("invalid bot contact token")
    encoded_id, supplied_signature = match.groups()
    payload = f"b_{encoded_id}"
    expected_signature = _signature(payload)
    if not hmac.compare_digest(supplied_signature, expected_signature):
        raise ValueError("invalid bot contact token")
    return _base36_decode(encoded_id)
