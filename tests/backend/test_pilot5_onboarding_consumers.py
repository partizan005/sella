from types import SimpleNamespace

from bot import fastapi_review_read_service as analytics
from bot.fastapi_admin_read_service import superadmin_data_sync


SELLER = {
    "id": 8, "status": "active", "shop_name": "WindRose",
    "description": "Одежда для города и путешествий",
    "logo": "https://example.com/logo.png", "phone": "+79990000000",
    "delivery_info": "Доставка по городу", "return_policy": "Обмен и возврат товара в течение 14 дней",
}
PRODUCT = {
    "id": 44, "seller_id": 8, "name": "Куртка", "price": 4990,
    "stock": 0, "sizes": "M", "photo": "https://example.com/44.jpg",
    "variant_inventory_status": "ready", "extra_fields": {"is_published": True},
}
VARIANT = {
    "id": "sku", "product_id": "44", "seller_id": "8", "size": "M",
    "stock": 1, "is_unassigned": False, "price_override": None,
}


class Query:
    def __init__(self, table, data):
        self.table = table
        self.data = data
    def select(self, fields):
        if self.table == "products":
            for needed in ("price", "photo", "sizes", "variant_inventory_status"):
                assert needed in fields
        return self
    def __getattr__(self, name):
        if name in {"eq", "in_", "order", "limit", "range"}:
            return lambda *args, **kwargs: self
        raise AttributeError(name)
    def execute(self):
        return SimpleNamespace(data=self.data)


class Client:
    def table(self, name):
        return Query(name, {
            "sellers": [SELLER], "products": [PRODUCT],
            "product_variants": [VARIANT], "orders": [],
            "audit_logs": [], "product_events": [], "favorites": [],
        }[name])


def test_analytics_and_superadmin_use_same_exact_sku_readiness(monkeypatch):
    monkeypatch.setattr(analytics, "resolve_seller_for_user_sync", lambda *args: (SELLER, None))
    mine = analytics.seller_analytics_sync(Client(), "trusted-user", None)["onboarding"]
    board = superadmin_data_sync(Client(), "sellers")["sellers"][0]["onboarding"]
    for result in (mine, board):
        assert result["launch_complete"] is True
        assert result["counts"]["purchase_ready_products"] == 1
        assert result["counts"]["blocking_products"] == 0
        assert "buyer_phone" not in repr(result)
    assert mine["tasks"] == board["tasks"]
