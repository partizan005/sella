from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest


class FakeRequest:
    """Minimal request surface used by the handlers under test."""

    def __init__(
        self,
        payload: dict[str, Any],
        *,
        remote: str = "203.0.113.10",
        headers: dict[str, str] | None = None,
    ) -> None:
        self._payload = payload
        self.remote = remote
        self.headers = headers or {}

    async def json(self) -> dict[str, Any]:
        return dict(self._payload)


def response_json(response) -> dict[str, Any]:
    return json.loads(response.text)


@pytest.mark.asyncio
async def test_session_context_uses_verified_identity_not_client_role_claims(
    api_module,
    monkeypatch,
):
    resolved: list[tuple[str, Any]] = []

    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)

    def resolve(telegram_id, requested_seller_id=None):
        resolved.append((str(telegram_id), requested_seller_id))
        return ({"id": 77, "telegram_id": "555000111", "shop_name": "DZ Test"}, 1)

    monkeypatch.setattr(api_module, "resolve_seller_for_user", resolve)

    response = await api_module.session_context(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "telegram_id": api_module.ADMIN_CHAT_ID,
                "is_superadmin": True,
                "seller_id": "attacker-shop",
            }
        )
    )
    payload = response_json(response)

    assert response.status == 200
    assert payload["ok"] is True
    assert payload["telegram_id"] == "555000111"
    assert payload["is_superadmin"] is False
    assert payload["seller"]["id"] == 77
    assert resolved == [("555000111", None)]


@pytest.mark.asyncio
async def test_session_context_rejects_invalid_telegram_auth_before_seller_lookup(
    api_module,
    monkeypatch,
):
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: (None, "Invalid signature"),
    )
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)

    def forbidden_resolve(*args, **kwargs):
        raise AssertionError("seller lookup must not run before Telegram auth")

    monkeypatch.setattr(api_module, "resolve_seller_for_user", forbidden_resolve)

    response = await api_module.session_context(FakeRequest({"init_data": "tampered"}))
    payload = response_json(response)

    assert response.status == 403
    assert payload["ok"] is False
    assert payload["error"] == "Invalid signature"


@pytest.mark.asyncio
async def test_verify_seller_treats_frontend_seller_id_only_as_server_resolved_hint(
    api_module,
    monkeypatch,
):
    calls: list[tuple[str, str]] = []

    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)

    def resolve(telegram_id, requested_seller_id=None):
        calls.append((str(telegram_id), str(requested_seller_id or "")))
        return None, 0

    monkeypatch.setattr(api_module, "resolve_seller_for_user", resolve)

    response = await api_module.verify_seller(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "seller_id": "attacker-shop",
                "telegram_id": api_module.ADMIN_CHAT_ID,
            }
        )
    )
    payload = response_json(response)

    assert response.status == 404
    assert payload["ok"] is False
    assert payload["telegram_id"] == "555000111"
    assert calls == [("555000111", "attacker-shop")]


@pytest.mark.asyncio
async def test_send_order_rejects_invalid_auth_before_database_access(
    api_module,
    monkeypatch,
):
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: (None, "Invalid signature"),
    )

    response = await api_module.send_order(
        FakeRequest(
            {
                "init_data": "tampered",
                "buyer_name": "Buyer",
                "buyer_phone": "+79991234567",
                "delivery_method": "pickup",
                "payment_method": "ask_seller",
                "items": [{"id": "product-1", "qty": 1, "size": "M", "color": "Чёрный"}],
            }
        )
    )
    payload = response_json(response)

    assert response.status == 403
    assert payload == {"ok": False, "error": "Auth required"}


@pytest.mark.asyncio
async def test_send_order_rejects_invalid_checkout_id_before_database_access(
    api_module,
    monkeypatch,
):
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )

    response = await api_module.send_order(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "buyer_name": "Buyer",
                "buyer_phone": "+79991234567",
                "delivery_method": "pickup",
                "payment_method": "ask_seller",
                "checkout_id": "not-a-uuid",
                "items": [{"id": "product-1", "qty": 1, "size": "M", "color": "Чёрный"}],
            }
        )
    )
    payload = response_json(response)

    assert response.status == 400
    assert payload == {"ok": False, "error": "Invalid checkout_id"}


@dataclass
class _FakeResult:
    data: Any


class _CheckoutTable:
    def __init__(self, owner: "CheckoutSupabase", name: str) -> None:
        self.owner = owner
        self.name = name
        self.filters: dict[str, Any] = {}

    def select(self, *args, **kwargs):
        return self

    def in_(self, field, values):
        self.filters[field] = list(values)
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        if self.name == "products":
            return _FakeResult([dict(self.owner.product)])
        if self.name == "sellers":
            return _FakeResult([dict(self.owner.seller)])
        raise AssertionError(f"unexpected table access in handler test: {self.name}")


class _CheckoutRpc:
    def __init__(self, owner: "CheckoutSupabase", name: str, params: dict[str, Any]) -> None:
        self.owner = owner
        self.name = name
        self.params = params

    def execute(self):
        if self.name != "nevo_create_checkout_reservation":
            raise AssertionError(f"unexpected RPC in handler test: {self.name}")
        self.owner.checkout_rpc_calls.append(dict(self.params))
        return _FakeResult(
            {
                "ok": True,
                "reused": True,
                "total": 29700,
                "reservation_expires_at": "2099-01-01T00:00:00+00:00",
                "orders": [
                    {
                        "order_id": "DZ-HANDLER-ORDER-1",
                        "seller_id": 77,
                        "total": 29700,
                        "items": [
                            {
                                "id": "product-1",
                                "name": "DZ Handler Hoodie",
                                "qty": 3,
                                "price": 9900,
                                "size": "M",
                                "color": "Чёрный",
                            }
                        ],
                        "inventory_state": "reserved",
                        "reservation_expires_at": "2099-01-01T00:00:00+00:00",
                    }
                ],
            }
        )


class CheckoutSupabase:
    def __init__(self) -> None:
        self.product = {
            "id": "product-1",
            "name": "DZ Handler Hoodie",
            "price": 9900,
            "seller_id": 77,
            "stock": 0,
            "size_stock": {"M": 5},
            "photo": None,
            "sizes": "M,L",
            "colors": "Чёрный,Белый",
            "extra_fields": {"is_published": True},
        }
        self.seller = {
            "id": 77,
            "telegram_id": "777000111",
            "shop_name": "DZ Test Shop",
            "active": True,
            "plan": "free",
            "plan_expires_at": None,
            "pickup_city": "Махачкала",
            "pickup_address": "ул. Тестовая, 1",
        }
        self.checkout_rpc_calls: list[dict[str, Any]] = []

    def table(self, name: str):
        return _CheckoutTable(self, name)

    def rpc(self, name: str, params: dict[str, Any]):
        return _CheckoutRpc(self, name, params)


@pytest.mark.asyncio
async def test_send_order_aggregates_exact_sku_and_uses_server_price_authority(
    api_module,
    monkeypatch,
):
    fake_supabase = CheckoutSupabase()

    monkeypatch.setattr(api_module, "supabase", fake_supabase)
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(
        api_module,
        "_fetch_product_variant_rows",
        lambda **kwargs: [
            {
                "id": "variant-1",
                "product_id": "product-1",
                "size": "M",
                "color": "Чёрный",
                "stock": 5,
                "is_unassigned": False,
                "stock_pool_id": None,
            }
        ],
    )

    response = await api_module.send_order(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "buyer_name": "DZ Handler Buyer",
                "buyer_phone": "+79991234567",
                "delivery_method": "pickup",
                "payment_method": "ask_seller",
                "checkout_id": "11111111-1111-4111-8111-111111111111",
                "items": [
                    {
                        "id": "product-1",
                        "qty": 1,
                        "size": "m",
                        "color": "чёрный",
                        "price": 1,
                        "seller_id": "attacker-shop",
                    },
                    {
                        "id": "product-1",
                        "qty": 2,
                        "size": "M",
                        "color": "ЧЁРНЫЙ",
                        "price": 1,
                    },
                ],
            }
        )
    )
    payload = response_json(response)

    assert response.status == 200
    assert payload["ok"] is True
    assert payload["reused"] is True
    assert payload["total"] == 29700
    assert len(fake_supabase.checkout_rpc_calls) == 1

    rpc_payload = fake_supabase.checkout_rpc_calls[0]
    assert rpc_payload["p_buyer_telegram_id"] == "555000111"
    assert rpc_payload["p_checkout_id"] == "11111111-1111-4111-8111-111111111111"
    assert len(rpc_payload["p_items"]) == 1
    rpc_item = rpc_payload["p_items"][0]
    assert rpc_item["id"] == "product-1"
    assert rpc_item["qty"] == 3
    assert str(rpc_item["size"]).casefold() == "m"
    assert str(rpc_item["color"]).casefold() == "чёрный"
    assert "price" not in rpc_item
    assert "seller_id" not in rpc_item


@pytest.mark.asyncio
async def test_send_order_blocks_insufficient_exact_sku_before_checkout_rpc(
    api_module,
    monkeypatch,
):
    fake_supabase = CheckoutSupabase()

    monkeypatch.setattr(api_module, "supabase", fake_supabase)
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(
        api_module,
        "_fetch_product_variant_rows",
        lambda **kwargs: [
            {
                "product_id": "product-1",
                "size": "M",
                "color": "Чёрный",
                "stock": 2,
            }
        ],
    )

    response = await api_module.send_order(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "buyer_name": "DZ Handler Buyer",
                "buyer_phone": "+79991234567",
                "delivery_method": "pickup",
                "payment_method": "ask_seller",
                "checkout_id": "22222222-2222-4222-8222-222222222222",
                "items": [
                    {
                        "id": "product-1",
                        "qty": 3,
                        "size": "M",
                        "color": "Чёрный",
                    }
                ],
            }
        )
    )
    payload = response_json(response)

    assert response.status == 409
    assert payload["ok"] is False
    assert "осталось 2" in payload["error"]
    assert fake_supabase.checkout_rpc_calls == []



class _InvalidJsonShapeRequest:
    def __init__(self, payload):
        self._payload = payload

    async def json(self):
        return self._payload


class _MalformedJsonRequest:
    async def json(self):
        raise ValueError("malformed json")


@pytest.mark.parametrize(
    "handler_name",
    ("session_context", "verify_seller", "seller_products"),
)
@pytest.mark.parametrize(
    "payload",
    ([None, None], 7, None),
)
@pytest.mark.asyncio
async def test_auth_read_handlers_reject_non_object_json_before_auth(
    api_module,
    monkeypatch,
    handler_name,
    payload,
):
    def forbidden(*args, **kwargs):
        raise AssertionError("auth/database flow must not run for invalid JSON shape")

    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        forbidden,
    )
    monkeypatch.setattr(
        api_module,
        "check_rate_limit",
        forbidden,
    )

    handler = getattr(api_module, handler_name)
    response = await handler(_InvalidJsonShapeRequest(payload))
    body = response_json(response)

    assert response.status == 400
    assert body["ok"] is False
    assert body["error"] == "Invalid JSON"
    assert body["code"] == "INVALID_JSON"
    assert body["api_version"] == api_module.API_VERSION


@pytest.mark.parametrize(
    "handler_name",
    ("session_context", "verify_seller", "seller_products"),
)
@pytest.mark.asyncio
async def test_auth_read_handlers_reject_malformed_json_before_auth(
    api_module,
    monkeypatch,
    handler_name,
):
    def forbidden(*args, **kwargs):
        raise AssertionError("auth/database flow must not run for malformed JSON")

    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        forbidden,
    )
    monkeypatch.setattr(
        api_module,
        "check_rate_limit",
        forbidden,
    )

    handler = getattr(api_module, handler_name)
    response = await handler(_MalformedJsonRequest())
    body = response_json(response)

    assert response.status == 400
    assert body["ok"] is False
    assert body["error"] == "Invalid JSON"
    assert body["code"] == "INVALID_JSON"
    assert body["api_version"] == api_module.API_VERSION



@pytest.mark.parametrize(
    "handler_name",
    ("verify_seller", "seller_products"),
)
@pytest.mark.parametrize(
    "seller_id",
    (1.5, True, [], {}),
)
@pytest.mark.asyncio
async def test_auth_read_handlers_reject_invalid_seller_id_type_before_resolution(
    api_module,
    monkeypatch,
    handler_name,
    seller_id,
):
    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(
        api_module,
        "check_rate_limit",
        lambda *args, **kwargs: False,
    )

    def forbidden_resolve(*args, **kwargs):
        raise AssertionError(
            "seller resolution must not run for invalid seller_id type"
        )

    monkeypatch.setattr(
        api_module,
        "resolve_seller_for_user",
        forbidden_resolve,
    )

    handler = getattr(api_module, handler_name)

    response = await handler(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "seller_id": seller_id,
            }
        )
    )

    body = response_json(response)

    assert response.status == 400
    assert body["ok"] is False
    assert body["error"] == "Invalid seller_id"
    assert body["code"] == "INVALID_SELLER_ID"
    assert body["api_version"] == api_module.API_VERSION


@pytest.mark.parametrize(
    "handler_name",
    ("verify_seller", "seller_products"),
)
@pytest.mark.asyncio
async def test_auth_read_handlers_normalize_integer_seller_id_hint(
    api_module,
    monkeypatch,
    handler_name,
):
    calls = []

    monkeypatch.setattr(
        api_module,
        "parse_and_verify_init_data",
        lambda value: ("555000111", None),
    )
    monkeypatch.setattr(
        api_module,
        "check_rate_limit",
        lambda *args, **kwargs: False,
    )

    def resolve(telegram_id, requested_seller_id=None):
        calls.append((str(telegram_id), requested_seller_id))
        return None, 0

    monkeypatch.setattr(
        api_module,
        "resolve_seller_for_user",
        resolve,
    )

    handler = getattr(api_module, handler_name)

    response = await handler(
        FakeRequest(
            {
                "init_data": "signed-by-telegram",
                "seller_id": 77,
            }
        )
    )

    assert response.status in {403, 404}
    assert calls == [("555000111", "77")]
