from __future__ import annotations

import asyncio
import unittest
from pathlib import Path

import bot.fastapi_return_notifications as return_notifications
from bot.fastapi_return_notifications import dispatch_return_notification
from bot.fastapi_return_notifications import seller_contact_url
from bot.fastapi_return_read_service import (
    buyer_returns_list_sync,
    seller_returns_list_sync,
)
from bot.fastapi_return_service import (
    ReturnServiceError,
    buyer_return_action_sync,
    create_return_request_sync,
    return_rpc_error,
    seller_return_action_sync,
)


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
        return _Result(self.client.results.get(self.name))


class _Client:
    def __init__(self):
        self.calls = []
        self.errors = {}
        self.results = {
            "dz_list_buyer_returns": [{"id": "return-1", "status": "requested"}],
            "dz_list_seller_returns": [{"id": "return-1", "status": "requested"}],
            "dz_create_return_request": {"ok": True, "request_id": "return-1", "created": True},
            "dz_buyer_return_action": {"ok": True, "request_id": "return-1", "status": "cancelled"},
            "dz_seller_return_action": {"ok": True, "request_id": "return-1", "status": "approved"},
        }

    def rpc(self, name, params):
        return _RPC(self, name, params)


class ReturnServiceTests(unittest.TestCase):
    def test_seller_contact_uses_owned_return_bot_bridge(self):
        self.assertEqual(
            seller_contact_url("55500"),
            "https://t.me/dz_app_bot?start=seller_contact_55500",
        )
        source = (Path(__file__).resolve().parents[2] / "bot" / "bot.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("'seller_contact_' in message.text", source)
        self.assertEqual(source.count("resolve_seller_return_contact_sync("), 2)
        self.assertIn("reply_buyer_id=buyer_telegram_id", source)
        self.assertIn('f"seller-return-contact:{message.from_user.id}"', source)

    def test_seller_contact_resolver_rechecks_active_owner_relationship(self):
        resolver = getattr(
            return_notifications,
            "resolve_seller_return_contact_sync",
            None,
        )
        self.assertTrue(callable(resolver), "seller contact resolver is missing")

        class Query:
            def __init__(self):
                self.filters = []

            def select(self, fields):
                self.filters.append(("select", fields))
                return self

            def eq(self, field, value):
                self.filters.append((field, value))
                return self

            def limit(self, value):
                self.filters.append(("limit", value))
                return self

            def execute(self):
                return _Result([{"id": "return-1"}])

        class ContactClient:
            def __init__(self):
                self.query = Query()

            def table(self, name):
                self.query.filters.append(("table", name))
                return self.query

        seller = {
            "id": 77,
            "telegram_id": "111",
            "shop_name": "DZ Owner",
            "status": "active",
            "active": True,
        }
        lookups = []

        def seller_lookup(telegram_id, *, fields):
            lookups.append((telegram_id, fields))
            return seller, [seller]

        client = ContactClient()
        resolved, error = resolver(client, seller_lookup, "111", "55500")
        self.assertIsNone(error)
        self.assertEqual(resolved, seller)
        self.assertEqual(lookups[0][0], "111")
        self.assertIn(("seller_id", 77), client.query.filters)
        self.assertIn(("buyer_telegram_id", "55500"), client.query.filters)

        denied_states = (
            ("blocked", True),
            ("rejected", True),
            ("pending", True),
            ("active", False),
        )
        for status, active in denied_states:
            with self.subTest(status=status, active=active):
                seller["status"] = status
                seller["active"] = active
                resolved, error = resolver(client, seller_lookup, "111", "55500")
                self.assertIsNone(resolved)
                self.assertEqual(error, "seller_inactive")

    def test_new_request_notification_offers_owned_buyer_contact_bridge(self):
        sent = []

        async def capture(*args, **kwargs):
            sent.append((args, kwargs))

        delivered = asyncio.run(
            dispatch_return_notification(
                {
                    "target_telegram_id": "77777",
                    "contact_buyer_telegram_id": "55500",
                    "event": "new_return_request",
                },
                bot_token="test-token",
                send_message=capture,
            )
        )
        self.assertTrue(delivered)
        buttons = sent[0][1]["reply_markup"]["inline_keyboard"]
        self.assertEqual(
            buttons[-1][0]["url"],
            "https://t.me/dz_app_bot?start=seller_contact_55500",
        )

    def test_buyer_reads_are_scoped_only_by_verified_telegram_identity(self):
        client = _Client()
        rows = buyer_returns_list_sync(client, "verified-buyer", 50, 0)
        self.assertEqual(rows[0]["id"], "return-1")
        self.assertEqual(
            client.calls[-1],
            (
                "dz_list_buyer_returns",
                {"p_buyer_telegram_id": "verified-buyer", "p_limit": 50, "p_offset": 0},
            ),
        )

    def test_seller_reads_use_only_server_resolved_seller(self):
        client = _Client()
        rows = seller_returns_list_sync(client, "77", 50, 0)
        self.assertEqual(rows[0]["id"], "return-1")
        self.assertEqual(
            client.calls[-1],
            (
                "dz_list_seller_returns",
                {"p_seller_id": "77", "p_limit": 50, "p_offset": 0},
            ),
        )

    def test_create_uses_verified_buyer_and_server_snapshot_rpc(self):
        client = _Client()
        result = create_return_request_sync(
            client,
            buyer_telegram_id="verified-buyer",
            order_id="order-1",
            item_index=0,
            quantity=1,
            request_type="exchange",
            reason_code="size",
            reason_text="Нужен другой размер",
            idempotency_key="11111111-1111-4111-8111-111111111111",
            exchange_size="L",
            exchange_color="Black",
        )
        self.assertTrue(result["created"])
        name, params = client.calls[-1]
        self.assertEqual(name, "dz_create_return_request")
        self.assertEqual(params["p_buyer_telegram_id"], "verified-buyer")
        self.assertEqual(params["p_order_id"], "order-1")
        self.assertNotIn("p_seller_id", params)
        self.assertNotIn("p_product_id", params)
        self.assertNotIn("p_unit_price", params)

    def test_action_allowlists_reject_arbitrary_status_before_rpc(self):
        client = _Client()
        with self.assertRaises(ReturnServiceError) as buyer_error:
            buyer_return_action_sync(
                client, "verified-buyer", "return-1", "completed"
            )
        self.assertEqual(buyer_error.exception.status, 400)
        with self.assertRaises(ReturnServiceError) as seller_error:
            seller_return_action_sync(
                client, "77", "verified-seller", "return-1", "completed", None, None
            )
        self.assertEqual(seller_error.exception.status, 400)
        self.assertEqual(client.calls, [])

    def test_create_rejects_fractional_item_index_and_quantity_before_rpc(self):
        client = _Client()
        base = {
            "buyer_telegram_id": "verified-buyer",
            "order_id": "order-1",
            "item_index": 0,
            "quantity": 1,
            "request_type": "return",
            "reason_code": "other",
            "reason_text": None,
            "idempotency_key": "11111111-1111-4111-8111-111111111111",
        }
        for field, value in (("item_index", 0.5), ("quantity", 1.5)):
            payload = {**base, field: value}
            with self.assertRaises(ReturnServiceError):
                create_return_request_sync(client, **payload)
        self.assertEqual(client.calls, [])

    def test_seller_action_passes_resolved_seller_not_frontend_authority(self):
        client = _Client()
        request_id = "22222222-2222-4222-8222-222222222222"
        seller_return_action_sync(
            client,
            "77",
            "verified-seller",
            request_id,
            "approve",
            None,
            "Проверено",
        )
        self.assertEqual(
            client.calls[-1],
            (
                "dz_seller_return_action",
                {
                    "p_seller_id": "77",
                    "p_actor_telegram_id": "verified-seller",
                    "p_return_request_id": request_id,
                    "p_action": "approve",
                    "p_restock_disposition": None,
                    "p_note": "Проверено",
                },
            ),
        )

    def test_rpc_errors_preserve_domain_codes(self):
        status, message, code = return_rpc_error(
            RuntimeError("DZ_ERROR:EXCHANGE_VARIANT_UNAVAILABLE")
        )
        self.assertEqual((status, code), (409, "EXCHANGE_VARIANT_UNAVAILABLE"))
        self.assertIn("вариант", message.lower())

    def test_notification_failure_is_isolated_from_completed_mutation(self):
        attempts = []

        async def fail_send(*args, **kwargs):
            attempts.append((args, kwargs))
            raise RuntimeError("telegram unavailable")

        delivered = asyncio.run(
            dispatch_return_notification(
                {
                    "target_telegram_id": "500",
                    "event": "approved",
                    "request_type": "return",
                },
                bot_token="test-token",
                send_message=fail_send,
            )
        )
        self.assertFalse(delivered)
        self.assertEqual(len(attempts), 1)


if __name__ == "__main__":
    unittest.main()
