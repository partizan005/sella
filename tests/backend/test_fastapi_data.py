from __future__ import annotations

from bot.fastapi_data import resolve_supabase_server_key


def _clear(monkeypatch):
    for name in (
        "SUPABASE_SECRET_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_fastapi_data_prefers_server_secret(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_dz_fastapi")
    key, mode = resolve_supabase_server_key()
    assert key == "sb_secret_dz_fastapi"
    assert mode == "secret"


def test_fastapi_data_rejects_publishable_key_mode(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_publishable_not_server")
    key, mode = resolve_supabase_server_key()
    assert key == "sb_publishable_not_server"
    assert mode == "publishable-invalid"


def test_fastapi_data_fails_closed_when_server_key_missing(monkeypatch):
    _clear(monkeypatch)
    key, mode = resolve_supabase_server_key()
    assert key == ""
    assert mode == "missing"
