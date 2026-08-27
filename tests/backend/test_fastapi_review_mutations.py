from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_review_mutations as review_mutations
from bot.fastapi_review_mutation_service import (
    ReviewMutationServiceError,
    delete_verified_review_sync,
    review_rpc_error,
    save_verified_review_sync,
)
from bot.fastapi_runtime_config import API_VERSION


class _Result:
    def __init__(self, data):
        self.data = data


class _RPC:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = dict(params)

    def execute(self):
        self.client.calls.append((self.name, dict(self.params)))
        error = self.client.errors.get(self.name)
        if error is not None:
            raise error
        return _Result(dict(self.client.results.get(self.name) or {}))


class _FakeClient:
    def __init__(self):
        self.calls = []
        self.errors = {}
        self.results = {
            "nevo_save_verified_review": {
                "review_id": "review-1",
                "verified_purchase": True,
            },
            "nevo_delete_verified_review": {
                "review_id": "review-1",
                "deleted": True,
            },
        }

    def rpc(self, name, params):
        return _RPC(self, name, params)


class _AllowLimiter:
    def __init__(self):
        self.keys = []

    async def check(self, key, **kwargs):
        self.keys.append((key, dict(kwargs)))
        return SimpleNamespace(limited=False, retry_after=60)


def test_review_mutation_service_uses_exact_trusted_rpc_parameters():
    client = _FakeClient()

    saved = save_verified_review_sync(
        client,
        "verified-buyer",
        "order-1",
        "product-1",
        5,
        "Отличный товар",
    )
    assert saved == {"review_id": "review-1", "verified_purchase": True}
    assert client.calls[0] == (
        "nevo_save_verified_review",
        {
            "p_buyer_telegram_id": "verified-buyer",
            "p_order_id": "order-1",
            "p_product_id": "product-1",
            "p_stars": 5,
            "p_comment": "Отличный товар",
        },
    )

    deleted = delete_verified_review_sync(client, "verified-buyer", "review-1")
    assert deleted == {"review_id": "review-1", "deleted": True}
    assert client.calls[1] == (
        "nevo_delete_verified_review",
        {
            "p_buyer_telegram_id": "verified-buyer",
            "p_review_id": "review-1",
        },
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("NEVO_ERROR:INVALID_REVIEW_TARGET", (400, "Некорректный товар или заказ")),
        ("NEVO_ERROR:INVALID_STARS", (400, "Оценка должна быть от 1 до 5")),
        ("NEVO_ERROR:PURCHASE_REQUIRED", (403, "Отзыв можно оставить только после получения товара")),
        ("NEVO_ERROR:PRODUCT_NOT_IN_ORDER", (403, "Этот товар не найден в завершённом заказе")),
        ("NEVO_ERROR:REVIEW_NOT_FOUND", (404, "Отзыв не найден")),
        ("NEVO_ERROR:REVIEW_STORAGE", (503, "Хранилище отзывов обновляется. Повторите через минуту")),
        ("column buyer_telegram_id missing", (503, "Нужно применить SQL Stage 5.3 для совместимости отзывов")),
        ("unexpected database failure", (500, "Не удалось безопасно сохранить отзыв")),
    ],
)
def test_review_rpc_error_mapping_preserves_legacy_contract(raw, expected):
    assert review_rpc_error(RuntimeError(raw)) == expected


def test_submit_review_http_uses_verified_identity_and_preserves_limits(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    limiter = _AllowLimiter()
    review_mutations.register_fastapi_review_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=limiter,
    )
    client = TestClient(app)
    monkeypatch.setattr(
        review_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-buyer", None),
    )

    response = client.post(
        "/submit-review",
        json={
            "init_data": "signed",
            "buyer_telegram_id": "attacker-controlled",
            "order_id": "order-1",
            "product_id": "product-1",
            "stars": "5",
            "comment": "  Хорошо  ",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "review": {"review_id": "review-1", "verified_purchase": True},
        "api_version": API_VERSION,
    }
    assert fake_client.calls[-1][1]["p_buyer_telegram_id"] == "verified-buyer"
    assert fake_client.calls[-1][1]["p_comment"] == "Хорошо"
    assert limiter.keys == [
        ("review-save:verified-buyer", {"max_calls": 15, "window": 60})
    ]


def test_submit_review_rejects_invalid_stars_before_rpc(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    review_mutations.register_fastapi_review_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=_AllowLimiter(),
    )
    client = TestClient(app)
    monkeypatch.setattr(
        review_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-buyer", None),
    )

    response = client.post(
        "/submit-review",
        json={
            "init_data": "signed",
            "order_id": "order-1",
            "product_id": "product-1",
            "stars": 6,
        },
    )

    assert response.status_code == 400
    assert response.json()["error"] == "Invalid stars"
    assert fake_client.calls == []


def test_delete_review_http_preserves_rpc_error_status(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    fake_client.errors["nevo_delete_verified_review"] = RuntimeError(
        "NEVO_ERROR:REVIEW_NOT_FOUND"
    )
    review_mutations.register_fastapi_review_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=_AllowLimiter(),
    )
    client = TestClient(app)
    monkeypatch.setattr(
        review_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-buyer", None),
    )

    response = client.post(
        "/reviews/delete",
        json={"init_data": "signed", "review_id": "review-missing"},
    )

    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "Отзыв не найден"}
    assert fake_client.calls[-1][1]["p_buyer_telegram_id"] == "verified-buyer"
