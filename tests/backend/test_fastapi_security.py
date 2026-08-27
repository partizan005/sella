from __future__ import annotations

import hashlib
import hmac
import json
import urllib.parse

from bot.fastapi_security import parse_and_verify_init_data


def _signed(*, token: str, user: dict, auth_date: int) -> str:
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAE2E-SECURITY",
        "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
    }
    check = "\n".join(
        f"{key}={value}" for key, value in sorted(fields.items())
    )
    secret = hmac.new(
        b"WebAppData",
        token.encode(),
        hashlib.sha256,
    ).digest()
    signature = hmac.new(
        secret,
        check.encode(),
        hashlib.sha256,
    ).hexdigest()
    return urllib.parse.urlencode({**fields, "hash": signature})


def test_fastapi_telegram_auth_parity():
    token = "123456:dz-fastapi-test-token"
    payload = _signed(
        token=token,
        user={"id": 900000001},
        auth_date=1_800_000_000,
    )
    telegram_id, error = parse_and_verify_init_data(
        payload,
        bot_token=token,
        now=1_800_000_030,
    )
    assert error is None
    assert telegram_id == "900000001"


def test_fastapi_telegram_auth_rejects_tampering_and_stale_data():
    token = "123456:dz-fastapi-test-token"
    payload = _signed(
        token=token,
        user={"id": 900000001},
        auth_date=1_800_000_000,
    )
    tampered = payload.rsplit("hash=", 1)[0] + "hash=" + ("0" * 64)
    assert parse_and_verify_init_data(
        tampered,
        bot_token=token,
        now=1_800_000_030,
    ) == (None, "Invalid signature")

    assert parse_and_verify_init_data(
        payload,
        bot_token=token,
        now=1_800_086_401,
    ) == (None, "Init data expired")


def test_fastapi_telegram_auth_rejects_missing_identity_and_malformed_data():
    token = "123456:dz-fastapi-test-token"
    payload = _signed(
        token=token,
        user={"username": "missing"},
        auth_date=1_800_000_000,
    )
    assert parse_and_verify_init_data(
        payload,
        bot_token=token,
        now=1_800_000_030,
    ) == (None, "No user id")

    assert parse_and_verify_init_data(
        "auth_date=1800000000&broken-field",
        bot_token=token,
        now=1_800_000_030,
    ) == (None, "Invalid init_data")
