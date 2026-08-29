"""Telegram WebApp authentication used by the FastAPI migration runtime."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.parse


INIT_DATA_MAX_AGE_SECONDS = 86400


def parse_and_verify_init_data(
    init_data: str,
    *,
    bot_token: str | None = None,
    now: float | None = None,
) -> tuple[str | None, str | None]:
    """Verify Telegram WebApp initData and return the authenticated Telegram id.

    Semantics intentionally match the proven aiohttp implementation during
    migration so security behavior cannot drift between runtimes.
    """
    if not init_data:
        return None, "Missing init_data"

    token = str(bot_token if bot_token is not None else os.getenv("BOT_TOKEN", ""))
    if not token:
        return None, "Invalid init_data"

    try:
        parsed = dict(
            urllib.parse.parse_qsl(
                str(init_data),
                strict_parsing=True,
            )
        )
        received_hash = parsed.pop("hash", "")
        data_check = "\n".join(
            f"{key}={value}"
            for key, value in sorted(parsed.items())
        )
        secret_key = hmac.new(
            b"WebAppData",
            token.encode(),
            hashlib.sha256,
        ).digest()
        expected_hash = hmac.new(
            secret_key,
            data_check.encode(),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(received_hash, expected_hash):
            return None, "Invalid signature"

        try:
            auth_date = int(parsed.get("auth_date", "0"))
        except (TypeError, ValueError):
            auth_date = 0

        current = time.time() if now is None else float(now)
        if not auth_date or (current - auth_date) > INIT_DATA_MAX_AGE_SECONDS:
            return None, "Init data expired"

        user = json.loads(parsed.get("user", "{}"))
        telegram_id = user.get("id") if isinstance(user, dict) else None
        if telegram_id in (None, ""):
            return None, "No user id"

        return str(telegram_id), None
    except Exception:
        return None, "Invalid init_data"
