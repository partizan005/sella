"""Canonical DZ external-brand primitives."""
from __future__ import annotations


DZ_BOT_USERNAME = "dz_app_bot"
DZ_MINI_APP_BASE_URL = f"https://t.me/{DZ_BOT_USERNAME}"


def dz_mini_app_url(start_param: str = "") -> str:
    """Build the canonical DZ Main Mini App link."""
    from urllib.parse import quote

    value = str(start_param or "").strip()
    if not value:
        return DZ_MINI_APP_BASE_URL
    return f"{DZ_MINI_APP_BASE_URL}?startapp={quote(value, safe='')}"
