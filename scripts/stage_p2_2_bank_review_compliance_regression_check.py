from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
seller = (ROOT / "bot/dz_seller_bot.py").read_text(encoding="utf-8")
documents = (ROOT / "webapp/documents.html").read_text(encoding="utf-8")
terms = (ROOT / "webapp/terms.html").read_text(encoding="utf-8")
privacy = (ROOT / "webapp/privacy.html").read_text(encoding="utf-8")
support = (ROOT / "webapp/support.html").read_text(encoding="utf-8")


def need(value, message):
    if not value:
        raise SystemExit("STAGE_P2_2_BANK_REVIEW_COMPLIANCE: " + message)


need('SELLER_BOT_BUILD = "P2.2"' in seller, 'P2.2 build marker is missing')
need('BANK_REVIEW_CODE = "Plaтега"' in seller, 'bank review code changed or is missing')
need('_button("Документы", callback_data="dzs_documents")' in seller, 'Documents entry is missing from DZ Seller')
need('Пользовательское соглашение' in seller and 'url=TERMS_URL' in seller, 'User Agreement button is missing')
need('Политика конфиденциальности' in seller and 'url=PRIVACY_URL' in seller, 'Privacy Policy button is missing')
need('dzs_access_terms' in seller and 'Условия доступа DZ Seller' in seller, 'seller access terms are missing')
need('Код проверки банка:' in seller, 'bank review code is not visible in the bot')
need('Документы и код проверки' in seller, '/documents command description is incomplete')
need('Business · 9 990 ₽ · 30 дней' in seller and 'Pro · 19 990 ₽ · 30 дней' in seller, 'public tariff buttons changed')
need('Физические товары этой оплатой не приобретаются.' in seller, 'digital purchase boundary changed')
need('Сейчас списание не выполняется' in seller, 'provider-ready fail-closed boundary changed')
need('send_invoice' not in seller, 'DZ Seller must not start a Telegram invoice in this stage')
need('Plaтега' in documents and 'Plaтега' in terms and 'Plaтега' in support, 'published bank review code is missing')
need('Политика конфиденциальности' in documents and 'Пользовательское соглашение' in documents, 'published documents hub is incomplete')
need('Business — 9 990 ₽ за 30 дней.' in terms and 'Pro — 19 990 ₽ за 30 дней.' in terms, 'published tariff prices changed')
need('Telegram ID' in privacy and 'платёжным провайдерам' in privacy, 'privacy policy payment/data coverage changed')

print('STAGE_P2_2_BANK_REVIEW_COMPLIANCE_OK')
