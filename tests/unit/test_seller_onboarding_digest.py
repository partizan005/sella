from datetime import datetime, timezone

from bot.seller_onboarding_digest import build_admin_digest, collect_admin_digest


NOW = datetime(2026, 10, 3, 12, 0, tzinfo=timezone.utc)


class Query:
    def __init__(self, table, rows_by_table):
        self.table = table
        self.rows_by_table = rows_by_table
        self.filters = {}

    def select(self, _fields):
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def gte(self, field, value):
        self.filters[f"gte:{field}"] = value
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def in_(self, field, values):
        self.filters[field] = {str(value) for value in values}
        return self

    def execute(self):
        rows = list(self.rows_by_table.get(self.table, []))
        for field, value in self.filters.items():
            if field.startswith("gte:"):
                raw_field = field.split(":", 1)[1]
                rows = [row for row in rows if str(row.get(raw_field) or "") >= str(value)]
            elif isinstance(value, set):
                rows = [row for row in rows if str(row.get(field) or "") in value]
            else:
                rows = [row for row in rows if str(row.get(field) or "") == str(value)]
        return type("Result", (), {"data": rows})()


class Client:
    def __init__(self, rows_by_table):
        self.rows_by_table = rows_by_table

    def table(self, name):
        return Query(name, self.rows_by_table)


def test_admin_digest_formats_actionable_groups():
    digest = build_admin_digest(
        abandoned_registrations=[{
            "telegram_id": "1",
            "username": "ivan",
            "full_name": "Иван",
            "created_at": "2026-10-01T10:00:00+00:00",
        }],
        pending_sellers=[{
            "telegram_id": "2",
            "username": "shop_owner",
            "shop_name": "Store",
            "created_at": "2026-10-01T10:00:00+00:00",
        }],
        active_sellers_without_products=[{
            "telegram_id": "3",
            "username": "owner3",
            "shop_name": "Store 3",
            "created_at": "2026-10-01T10:00:00+00:00",
        }],
    )

    assert digest is not None
    assert "Не закончили регистрацию" in digest
    assert "@ivan" in digest
    assert "Заявки ждут больше 24 ч" in digest
    assert "@shop_owner" in digest
    assert "Магазин активен, товаров нет" in digest
    assert "@owner3" in digest


def test_collect_digest_uses_existing_tables_only():
    rows = {
        "sellers": [
            {
                "id": 10,
                "telegram_id": "100",
                "shop_name": "Ready Shop",
                "name": "Owner",
                "username": "ready",
                "status": "active",
                "active": True,
                "created_at": "2026-10-01T10:00:00+00:00",
            },
            {
                "id": 11,
                "telegram_id": "101",
                "shop_name": "Pending Shop",
                "name": "Owner 2",
                "username": "pending",
                "status": "pending",
                "active": False,
                "created_at": "2026-10-01T09:00:00+00:00",
            },
        ],
        "products": [],
        "audit_logs": [
            {
                "id": 1,
                "actor_telegram_id": "102",
                "action": "seller.registration_started",
                "metadata": {"username": "lead", "full_name": "Lead"},
                "created_at": "2026-10-01T08:00:00+00:00",
            },
        ],
    }

    digest = collect_admin_digest(Client(rows), now=NOW)

    assert digest is not None
    assert "@lead" in digest
    assert "Pending Shop" in digest
    assert "Ready Shop" in digest
