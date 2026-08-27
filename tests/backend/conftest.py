from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class _ForbiddenSupabaseClient:
    """Fail closed if a unit test accidentally reaches database I/O."""

    def __getattr__(self, name: str):
        raise AssertionError(
            f"Live Supabase access is forbidden in backend unit tests: {name}"
        )


@pytest.fixture(scope="session")
def api_module():
    """Import bot.api with deterministic secrets and a non-network Supabase client."""

    os.environ["BOT_TOKEN"] = "123456:dz-pytest-only-token"
    os.environ["SUPABASE_SECRET_KEY"] = "sb_secret_dz_pytest_no_network"
    os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)
    os.environ.pop("SUPABASE_KEY", None)

    import supabase as supabase_sdk

    original_create_client = supabase_sdk.create_client
    fake_client = _ForbiddenSupabaseClient()
    create_calls: list[tuple[str, str]] = []

    def fake_create_client(url: str, key: str, *args, **kwargs):
        create_calls.append((str(url), str(key)))
        return fake_client

    supabase_sdk.create_client = fake_create_client
    sys.modules.pop("bot.api", None)
    try:
        module = importlib.import_module("bot.api")
    finally:
        supabase_sdk.create_client = original_create_client

    assert len(create_calls) == 1
    assert create_calls[0][1] == "sb_secret_dz_pytest_no_network"
    assert module.supabase is fake_client
    assert module.SUPABASE_SERVER_KEY_MODE == "secret"
    return module
