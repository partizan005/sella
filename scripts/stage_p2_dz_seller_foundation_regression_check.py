from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
seller = (ROOT / "bot/dz_seller_bot.py").read_text(encoding="utf-8")
service = (ROOT / "bot/bot_service.py").read_text(encoding="utf-8")
marketplace = (ROOT / "bot/bot.py").read_text(encoding="utf-8")


def need(value, message):
    if not value:
        raise SystemExit("STAGE_P2_DZ_SELLER_REGRESSION: " + message)


need('DZ_SELLER_BOT_TOKEN' in seller, 'seller bot token env is missing')
need('os.getenv("BOT_TOKEN"' not in seller, 'seller bot must not reuse marketplace BOT_TOKEN')
need('SELLER_RUNTIME_LEASE_NAME = "telegram-polling-dz-seller"' in seller, 'isolated seller polling lease')
need('BOT_RUNTIME_LEASE_NAME = "telegram-polling"' in marketplace, 'marketplace polling lease changed')
need('MARKETPLACE_BOT_USERNAME = "dz_app_bot"' in seller, 'marketplace destination is missing')
need('Business' in seller and '9 990 ₽' in seller, 'Business public tariff')
need('Pro' in seller and '19 990 ₽' in seller, 'Pro public tariff')
need('"internal_plan": "basic"' in seller and '"internal_plan": "pro"' in seller, 'public-to-internal plan map')
need('Физические товары этой оплатой не приобретаются' in seller, 'physical-goods exclusion is missing')
need('доступ к программным функциям тарифа' in seller, 'software access disclosure is missing')
need('@{MARKETPLACE_BOT_USERNAME}' in seller, 'target bot disclosure is missing')
need('send_invoice' not in seller and 'XTR' not in seller and 'Stars' not in seller, 'legacy Telegram payment flow leaked into DZ Seller')
need('WebAppInfo' not in seller and 'initData' not in seller, 'unneeded Mini App auth leaked into bot-only project')
need('callback.from_user.id' in seller and 'message.from_user.id' in seller, 'Telegram server-side seller identity')
need('supabase.table("sellers")' in seller, 'authoritative seller lookup is missing')
need('nevo_claim_runtime_lease' in seller and 'nevo_renew_runtime_lease' in seller and 'nevo_release_runtime_lease' in seller, 'distributed singleton protection')
need('DZ_SELLER_BOT_TOKEN' in service and 'dz_seller_bot.py' in service, 'seller bot supervisor integration')
need('BOT_TARGET_ENV = "NEVO_BOT_TARGET"' in service, 'explicit isolated runtime target is missing')
need('"seller": "DZ_SELLER_BOT_TOKEN"' in service, 'seller target token contract is missing')
need('supervise_bot(target, BOT_TARGETS[target])' in service, 'seller supervisor must use the selected isolated target')
need('seller_bot_enabled' not in service, 'seller token must not implicitly start a second child')
need('seller_child_alive' in service, 'seller bot health observability is missing')
need('Platega' in seller and 'Сейчас списание не выполняется' in seller, 'honest pre-provider readiness boundary')
need('service_role' not in seller.lower() or 'SUPABASE_SERVICE_ROLE_KEY' in seller, 'unexpected privileged client pattern')

print('STAGE_P2_DZ_SELLER_FOUNDATION_OK')
