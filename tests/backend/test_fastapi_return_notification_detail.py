from __future__ import annotations

import asyncio
import unittest
from pathlib import Path

import bot.fastapi_return_notifications as return_notifications
from bot.fastapi_return_notifications import dispatch_return_notification


enrich_new_request_notification_sync = getattr(
    return_notifications,
    "enrich_new_request_notification_sync",
    None,
)


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.filters = []

    def select(self, fields):
        self.fields = fields
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def order(self, field):
        self.order_field = field
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def execute(self):
        self.client.calls.append((self.table_name, tuple(self.filters)))
        if self.client.fail:
            raise RuntimeError("database unavailable")
        return _Result(self.client.rows.get(self.table_name, []))


class _Client:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.calls = []
        self.rows = {
            "return_requests": [
                {
                    "id": "11111111-1111-4111-8111-111111111111",
                    "order_id": "order-42",
                    "request_type": "exchange",
                    "reason_code": "size",
                    "reason_text": "Размер мал, нужен побольше",
                }
            ],
            "return_request_items": [
                {
                    "product_name": "Кроссовки DZ Runner",
                    "source_size": "42",
                    "source_color": "Белый",
                    "quantity": 1,
                    "exchange_size": "43",
                    "exchange_color": "Чёрный",
                }
            ],
        }

    def table(self, table_name):
        return _Query(self, table_name)


class ReturnNotificationDetailTests(unittest.TestCase):
    def test_committed_snapshot_enricher_exists(self):
        self.assertTrue(
            callable(enrich_new_request_notification_sync),
            "committed return snapshot notification enricher is missing",
        )

    def test_committed_snapshot_enriches_new_request_notification(self):
        self.assertTrue(callable(enrich_new_request_notification_sync))
        client = _Client()
        base = {
            "target_telegram_id": "77777",
            "contact_buyer_telegram_id": "55500",
            "event": "new_exchange_request",
            "request_type": "exchange",
        }

        enriched = enrich_new_request_notification_sync(
            client,
            base,
            "11111111-1111-4111-8111-111111111111",
        )

        self.assertEqual(enriched["order_id"], "order-42")
        self.assertEqual(enriched["product_name"], "Кроссовки DZ Runner")
        self.assertEqual(enriched["source_size"], "42")
        self.assertEqual(enriched["source_color"], "Белый")
        self.assertEqual(enriched["quantity"], 1)
        self.assertEqual(enriched["exchange_size"], "43")
        self.assertEqual(enriched["exchange_color"], "Чёрный")
        self.assertEqual(enriched["reason_code"], "size")
        self.assertEqual(enriched["reason_text"], "Размер мал, нужен побольше")
        self.assertEqual(
            client.calls,
            [
                ("return_requests", (("id", "11111111-1111-4111-8111-111111111111"),)),
                ("return_request_items", (("return_request_id", "11111111-1111-4111-8111-111111111111"),)),
            ],
        )

    def test_rich_exchange_message_contains_saved_details_without_internal_buyer_id(self):
        self.assertTrue(callable(enrich_new_request_notification_sync))
        sent = []

        async def capture(*args, **kwargs):
            sent.append((args, kwargs))

        payload = enrich_new_request_notification_sync(
            _Client(),
            {
                "target_telegram_id": "77777",
                "contact_buyer_telegram_id": "55500",
                "event": "new_exchange_request",
                "request_type": "exchange",
            },
            "11111111-1111-4111-8111-111111111111",
        )

        delivered = asyncio.run(
            dispatch_return_notification(
                payload,
                bot_token="test-token",
                send_message=capture,
            )
        )

        self.assertTrue(delivered)
        text = sent[0][0][2]
        self.assertIn("Новая заявка на обмен", text)
        self.assertIn("<b>Заказ</b>\n<code>#order-42</code>", text)
        self.assertIn("<b>Товар</b>\nКроссовки DZ Runner", text)
        self.assertIn("Сейчас:</b> 42 · Белый", text)
        self.assertIn("На замену:</b> 43 · Чёрный", text)
        self.assertIn("<b>Количество:</b> 1", text)
        self.assertIn("Не подошёл размер", text)
        self.assertIn("Размер мал, нужен побольше", text)
        self.assertIn("Все данные заявки сохранены в DZ.", text)
        self.assertIn("Уточняйте с покупателем только детали передачи товара.", text)
        self.assertNotIn("55500", text)

    def test_snapshot_enrichment_fails_open_to_basic_notification(self):
        self.assertTrue(callable(enrich_new_request_notification_sync))
        base = {
            "target_telegram_id": "77777",
            "contact_buyer_telegram_id": "55500",
            "event": "new_return_request",
            "request_type": "return",
        }
        enriched = enrich_new_request_notification_sync(
            _Client(fail=True),
            base,
            "11111111-1111-4111-8111-111111111111",
        )
        self.assertEqual(enriched, base)

    def test_create_route_enriches_committed_snapshot_before_scheduling_notification(self):
        source = (
            Path(__file__).resolve().parents[2]
            / "bot"
            / "fastapi_return_mutations.py"
        ).read_text(encoding="utf-8")
        self.assertIn("enrich_new_request_notification_sync", source)
        self.assertIn("result.get(\"request_id\")", source)
        self.assertLess(
            source.index("enrich_new_request_notification_sync"),
            source.index("notify(result)", source.index("async def returns_create")),
        )


if __name__ == "__main__":
    unittest.main()
