from __future__ import annotations

import hashlib
import hmac
import json
import urllib.parse


def _signed_init_data(api, *, user: dict, auth_date: int, extra: dict | None = None) -> str:
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAE2E-PYTEST",
        "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
    }
    fields.update(extra or {})
    data_check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(
        b"WebAppData",
        api.BOT_TOKEN.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    signature = hmac.new(
        secret_key,
        data_check.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return urllib.parse.urlencode({**fields, "hash": signature})


def test_valid_telegram_init_data_returns_server_verified_identity(api_module, monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(api_module.time, "time", lambda: now)
    init_data = _signed_init_data(
        api_module,
        user={"id": 900000001, "username": "dz_pytest"},
        auth_date=now - 30,
    )

    telegram_id, error = api_module.parse_and_verify_init_data(init_data)

    assert error is None
    assert telegram_id == "900000001"


def test_tampered_signature_is_rejected(api_module, monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(api_module.time, "time", lambda: now)
    init_data = _signed_init_data(
        api_module,
        user={"id": 900000001},
        auth_date=now - 30,
    )
    init_data = init_data.rsplit("hash=", 1)[0] + "hash=" + ("0" * 64)

    telegram_id, error = api_module.parse_and_verify_init_data(init_data)

    assert telegram_id is None
    assert error == "Invalid signature"


def test_stale_telegram_init_data_is_rejected(api_module, monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(api_module.time, "time", lambda: now)
    init_data = _signed_init_data(
        api_module,
        user={"id": 900000001},
        auth_date=now - 86_401,
    )

    telegram_id, error = api_module.parse_and_verify_init_data(init_data)

    assert telegram_id is None
    assert error == "Init data expired"


def test_signed_payload_without_user_id_is_rejected(api_module, monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(api_module.time, "time", lambda: now)
    init_data = _signed_init_data(
        api_module,
        user={"username": "missing_id"},
        auth_date=now - 30,
    )

    telegram_id, error = api_module.parse_and_verify_init_data(init_data)

    assert telegram_id is None
    assert error == "No user id"


def test_malformed_init_data_fails_closed(api_module):
    telegram_id, error = api_module.parse_and_verify_init_data(
        "auth_date=1800000000&broken-field"
    )

    assert telegram_id is None
    assert error == "Invalid init_data"


def test_missing_init_data_fails_closed(api_module):
    telegram_id, error = api_module.parse_and_verify_init_data("")

    assert telegram_id is None
    assert error == "Missing init_data"
