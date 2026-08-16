from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
seller = (ROOT / "bot/dz_seller_bot.py").read_text(encoding="utf-8")


def need(value, message):
    if not value:
        raise SystemExit("STAGE_P2_1_DZ_SELLER_MODERATION: " + message)


need('SELLER_BOT_BUILD = "P2.1.1"' in seller, 'build marker is missing')
need('set_my_short_description' in seller and 'set_my_description' in seller, 'bot profile descriptions are missing')
need('Подписки Business и Pro для продавцов DZ Marketplace.' in seller, 'short profile description changed')
need('Физические товары здесь не продаются' in seller, 'profile must state digital-only boundary')
need('Business · 9 990 ₽ · 30 дней' in seller, 'Business button must show price and period')
need('Pro · 19 990 ₽ · 30 дней' in seller, 'Pro button must show price and period')
need('Оформить доступ' in seller, 'subscription CTA must describe access, not a goods purchase')
need('Условия доступа DZ Seller' in seller, 'self-contained subscription terms are missing')
need('DZ Seller не продаёт физические товары' in seller, 'terms must exclude physical goods')
need('DOCUMENTS_URL' not in seller, 'moderation bot must not send reviewers to marketplace documents')
need('callback.message.edit_text' in seller, 'callback navigation must stay single-card')
need('TelegramBadRequest' in seller, 'single-card edit fallback protection is missing')
need('html.escape' in seller, 'seller-controlled display text must be HTML-escaped')
need('инструменты обработки заказов и статусов' in seller, 'Business features must be framed as software tools')
need('настройка способов получения заказов' in seller, 'fulfilment feature must be framed as a setting')
need('Сейчас списание не выполняется' in seller and 'Platega' in seller, 'pre-provider boundary must remain honest')
need('send_invoice' not in seller and 'Stars' not in seller and 'XTR' not in seller, 'legacy Telegram payments must remain absent')
need('WebAppInfo' not in seller and 'initData' not in seller, 'Mini App flow must remain absent')

print('STAGE_P2_1_DZ_SELLER_MODERATION_OK')
