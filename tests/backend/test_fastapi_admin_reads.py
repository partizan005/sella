from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_admin_reads as admin_reads
from bot.fastapi_admin_read_service import (
    HOME_BANNER_LIMIT,
    control_home_list_sync,
    superadmin_data_sync,
)
from bot.fastapi_read_service import ADMIN_CHAT_ID, CONTROL_PLANE_VERSION
from bot.fastapi_runtime_config import API_VERSION


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.filters = []

    def select(self, *args, **kwargs):
        return self

    def eq(self, key, value):
        self.filters.append(("eq", key, value))
        return self

    def is_(self, key, value):
        self.filters.append(("is", key, value))
        return self

    def in_(self, key, value):
        self.filters.append(("in", key, value))
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        return _Result(self.client.resolve(self.table_name, self.filters))


class _FakeClient:
    def __init__(self):
        audiences = ["men", "women", "kids", "all"]
        self.banner_rows = [
            {
                "id": f"banner-{index}",
                "kicker": "DZ",
                "title": f"Banner {index}",
                "subtitle": "Subtitle",
                "image_url": f"https://example.test/{index}.jpg",
                "media_asset_id": None,
                "cta_label": "Смотреть",
                "target_type": "none",
                "target_value": None,
                "audience": audiences[index - 1],
                "position": index,
                "is_active": True,
                "starts_at": None,
                "ends_at": None,
                "version": 1,
                "created_at": "2026-08-27T00:00:00Z",
                "updated_at": "2026-08-27T00:00:00Z",
                "archived_at": None,
            }
            for index in range(1, 5)
        ]
        self.promo_rows = [
            {
                "id": f"discounts:{audience}",
                "audience": audience,
                "is_enabled": True,
                "eyebrow": "Выгодно сейчас",
                "headline_prefix": "Скидки до",
                "subtitle": "На товары со сниженной ценой",
                "cta_label": "Смотреть",
                "min_discount_percent": 1,
                "min_product_count": 2,
                "product_limit": 8,
                "starts_at": None,
                "ends_at": None,
                "version": 1,
                "created_at": "2026-09-19T00:00:00Z",
                "updated_at": "2026-09-19T00:00:00Z",
            }
            for audience in ("men", "women", "kids", "all")
        ]
        self.pending_rows = [
            {
                "id": "seller-pending",
                "telegram_id": "111",
                "shop_name": "Pending shop",
                "status": "pending",
            }
        ]

    def table(self, name):
        return _Query(self, name)

    def rpc(self, name, params):
        assert name == "nevo_online_user_count"
        assert 20 <= int(params["p_window_seconds"]) <= 3600
        return SimpleNamespace(execute=lambda: _Result(7))

    def resolve(self, table_name, filters):
        if table_name == "home_banners":
            return list(self.banner_rows)
        if table_name == "home_promo_settings":
            return [dict(row) for row in self.promo_rows]
        if table_name == "audit_logs":
            return [{"id": 10, "action": "seller.approve"}]
        if table_name == "orders":
            return [
                {
                    "id": "order-1",
                    "seller_id": "seller-active",
                    "total": 1000,
                    "status": "completed",
                },
                {
                    "id": "order-2",
                    "seller_id": "seller-active",
                    "total": 500,
                    "status": "cancelled",
                },
            ]
        if table_name == "sellers":
            if ("eq", "status", "pending") in filters:
                return list(self.pending_rows)
            if any(item[0] == "in" and item[1] == "status" for item in filters):
                return [
                    {
                        "telegram_id": "111",
                        "status": "rejected",
                        "shop_name": "Old shop",
                    }
                ]
            return [
                {
                    "id": "seller-active",
                    "telegram_id": "222",
                    "shop_name": "Active shop",
                    "name": "Owner",
                    "status": "active",
                    "plan": "pro",
                },
                *self.pending_rows,
            ]
        raise AssertionError(f"unexpected table: {table_name}")


class _AllowLimiter:
    async def check(self, *args, **kwargs):
        return SimpleNamespace(limited=False, retry_after=60)


def test_control_home_list_sync_preserves_four_slot_contract():
    payload = control_home_list_sync(_FakeClient())

    assert payload["slot_count"] == HOME_BANNER_LIMIT == 4
    assert payload["slots_complete"] is True
    assert len(payload["banners"]) == 4
    assert payload["banners"][0]["title"] == "Banner 1"
    assert "archived_at" not in payload["banners"][0]
    assert [row["audience"] for row in payload["banners"]] == ["men", "women", "kids", "all"]
    assert [row["audience"] for row in payload["promos"]] == ["men", "women", "kids", "all"]
    assert payload["promo"]["id"] == "discounts:all"
    assert payload["promo"]["headline_prefix"] == "Скидки до"


def test_superadmin_service_preserves_overview_pending_online_and_audit_contracts():
    client = _FakeClient()

    overview = superadmin_data_sync(client, "overview")
    assert overview["stats"] == {
        "active_sellers": 1,
        "orders": 2,
        "revenue": 1000.0,
        "pending": 1,
    }
    assert overview["top_sellers"][0]["order_count"] == 2

    pending = superadmin_data_sync(client, "pending")
    assert pending["sellers"][0]["telegram_id"] == "111"
    assert pending["flagged"] == {"111": ["rejected"]}

    online = superadmin_data_sync(client, "online")
    assert online["count"] == 7
    assert 20 <= online["window_seconds"] <= 3600

    audit = superadmin_data_sync(client, "audit")
    assert audit["events"] == [{"id": 10, "action": "seller.approve"}]


def test_admin_http_surface_requires_verified_single_superadmin(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    admin_reads.register_fastapi_admin_reads(
        app,
        supabase_client=fake_client,
        rate_limiter=_AllowLimiter(),
    )
    client = TestClient(app)

    monkeypatch.setattr(
        admin_reads,
        "parse_and_verify_init_data",
        lambda value: ("999", None),
    )
    forbidden = client.post(
        "/control/home/banners/list",
        json={"init_data": "signed"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "Forbidden"

    monkeypatch.setattr(
        admin_reads,
        "parse_and_verify_init_data",
        lambda value: (str(ADMIN_CHAT_ID), None),
    )
    allowed = client.post(
        "/control/home/banners/list",
        json={"init_data": "signed"},
    )
    payload = allowed.json()
    assert allowed.status_code == 200
    assert payload["telegram_id"] == str(ADMIN_CHAT_ID)
    assert payload["slot_count"] == 4
    assert [row["audience"] for row in payload["promos"]] == ["men", "women", "kids", "all"]
    assert payload["promo"]["id"] == "discounts:all"
    assert payload["control_plane_version"] == CONTROL_PLANE_VERSION
    assert payload["api_version"] == API_VERSION


def test_superadmin_access_is_auth_only_and_invalid_section_fails_closed(monkeypatch):
    app = FastAPI()
    admin_reads.register_fastapi_admin_reads(
        app,
        supabase_client=_FakeClient(),
        rate_limiter=_AllowLimiter(),
    )
    client = TestClient(app)
    monkeypatch.setattr(
        admin_reads,
        "parse_and_verify_init_data",
        lambda value: (str(ADMIN_CHAT_ID), None),
    )

    access = client.post(
        "/superadmin-data",
        json={"init_data": "signed", "section": "access"},
    )
    assert access.status_code == 200
    assert access.json() == {
        "ok": True,
        "telegram_id": str(ADMIN_CHAT_ID),
        "api_version": API_VERSION,
    }

    invalid = client.post(
        "/superadmin-data",
        json={"init_data": "signed", "section": "root-shell"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"] == "Invalid section"
