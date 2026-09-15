from __future__ import annotations

import asyncio
import re
import unittest
from pathlib import Path

from bot.fastapi_return_notifications import dispatch_return_notification


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260915_launch2_return_lifecycle_notifications.sql"


class Launch2ReturnLifecycleNotificationTests(unittest.TestCase):
    def test_handover_notification_reaches_seller_with_buyer_contact_bridge(self):
        sent = []

        async def capture(*args, **kwargs):
            sent.append((args, kwargs))

        delivered = asyncio.run(
            dispatch_return_notification(
                {
                    "target_telegram_id": "77777",
                    "contact_buyer_telegram_id": "55500",
                    "event": "buyer_return_handed_over",
                    "request_type": "exchange",
                },
                bot_token="test-token",
                send_message=capture,
            )
        )

        self.assertTrue(delivered)
        self.assertIn("Покупатель передал товар", sent[0][0][2])
        buttons = sent[0][1]["reply_markup"]["inline_keyboard"]
        self.assertEqual(
            buttons[-1][0]["url"],
            "https://t.me/dz_app_bot?start=seller_contact_55500",
        )

    def test_buyer_lifecycle_mutations_emit_seller_notifications(self):
        sql = re.sub(r"\s+", " ", MIGRATION.read_text(encoding="utf-8").lower())
        expected_events = (
            "buyer_request_cancelled",
            "buyer_return_handed_over",
            "buyer_refund_problem",
            "buyer_exchange_received",
            "buyer_refund_confirmed",
        )
        for event in expected_events:
            self.assertIn(f"'event', '{event}'", sql)
        self.assertIn("'contact_buyer_telegram_id', p_buyer_telegram_id", sql)
        self.assertIn("set search_path = public, pg_temp", sql)
        self.assertRegex(
            sql,
            r"revoke all on function public\.dz_buyer_return_action\([^;]+ from public, anon, authenticated",
        )
        self.assertRegex(
            sql,
            r"grant execute on function public\.dz_buyer_return_action\([^;]+ to service_role",
        )


if __name__ == "__main__":
    unittest.main()
