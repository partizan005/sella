from __future__ import annotations

import asyncio
import unittest

from bot.fastapi_return_notifications import dispatch_return_notification


class ReturnNotificationReadabilityTests(unittest.TestCase):
    def test_new_return_uses_safe_html_sections_and_copy_order_button(self):
        sent = []

        async def capture(*args, **kwargs):
            sent.append((args, kwargs))

        delivered = asyncio.run(
            dispatch_return_notification(
                {
                    "target_telegram_id": "77777",
                    "contact_buyer_telegram_id": "55500",
                    "event": "new_return_request",
                    "request_type": "return",
                    "order_id": "NV-FFC506B3A4",
                    "product_name": "Рубашка <DZ> & Co",
                    "source_size": "S",
                    "source_color": "Чёрный",
                    "quantity": 1,
                    "reason_code": "quality",
                    "reason_text": "Шов <разошёлся> & нитка торчит",
                },
                bot_token="test-token",
                send_message=capture,
            )
        )

        self.assertTrue(delivered)
        text = sent[0][0][2]
        kwargs = sent[0][1]
        self.assertEqual(kwargs.get("parse_mode"), "HTML")
        self.assertIn("↩️ <b>Новая заявка на возврат</b>", text)
        self.assertIn("<b>Заказ</b>\n<code>#NV-FFC506B3A4</code>", text)
        self.assertIn("<b>Товар</b>\nРубашка &lt;DZ&gt; &amp; Co", text)
        self.assertIn("<b>Причина</b>\nКачество или дефект", text)
        self.assertIn(
            "<b>Комментарий покупателя</b>\nШов &lt;разошёлся&gt; &amp; нитка торчит",
            text,
        )
        self.assertIn("<b>Все данные заявки сохранены в DZ.</b>", text)
        self.assertNotIn("55500", text)

        buttons = kwargs["reply_markup"]["inline_keyboard"]
        copy_buttons = [
            button
            for row in buttons
            for button in row
            if "copy_text" in button
        ]
        self.assertEqual(len(copy_buttons), 1)
        self.assertEqual(copy_buttons[0]["text"], "📋 Скопировать номер заказа")
        self.assertEqual(copy_buttons[0]["copy_text"]["text"], "#NV-FFC506B3A4")

    def test_new_exchange_keeps_readable_source_and_target_variants(self):
        sent = []

        async def capture(*args, **kwargs):
            sent.append((args, kwargs))

        delivered = asyncio.run(
            dispatch_return_notification(
                {
                    "target_telegram_id": "77777",
                    "event": "new_exchange_request",
                    "request_type": "exchange",
                    "order_id": "order-42",
                    "product_name": "Кроссовки",
                    "source_size": "42",
                    "source_color": "Белый",
                    "exchange_size": "43",
                    "exchange_color": "Чёрный",
                    "quantity": 1,
                    "reason_code": "size",
                    "reason_text": "Нужен размер побольше",
                },
                bot_token="test-token",
                send_message=capture,
            )
        )

        self.assertTrue(delivered)
        text = sent[0][0][2]
        self.assertIn("🔄 <b>Новая заявка на обмен</b>", text)
        self.assertIn("<b>Сейчас:</b> 42 · Белый", text)
        self.assertIn("<b>На замену:</b> 43 · Чёрный", text)


if __name__ == "__main__":
    unittest.main()
