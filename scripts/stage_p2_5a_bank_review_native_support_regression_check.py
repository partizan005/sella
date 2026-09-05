from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
seller = (ROOT / "bot/dz_seller_bot.py").read_text(encoding="utf-8")
support = (ROOT / "bot/dz_seller_support.py").read_text(encoding="utf-8")


def need(value, message):
    if not value:
        raise SystemExit("STAGE_P2_5A_BANK_REVIEW_NATIVE_SUPPORT: " + message)


# Bank-visible entry points.
need('callback_data="dzs_support_write"' in seller, 'native support button is missing')
need('BotCommand(command="support"' in seller, '/support is missing from command menu')
need('install_native_support(dp=dp, bot=bot)' in seller, 'native support is not installed')
need('Оператор ответит вам здесь же' in seller, 'bank-visible native support disclosure is missing')

# Server-only authority and safe routing.
need('SUPPORT_CHAT_ENV = "DZ_SELLER_SUPPORT_CHAT_ID"' in support, 'support operator env is missing')
need('configured_support_chat_id()' in support, 'server support operator resolver is missing')
need('user.id != support_chat_id' in support, 'operator sender authority check is missing')
need('message.chat.id != support_chat_id' in support, 'operator private-chat authority check is missing')
need('not reply.from_user.is_bot' in support, 'operator ticket must be bot-authored')
need('SUPPORT_TICKET_RE' in support and 'reply_to_message' in support, 'reply ticket routing is missing')
need('dp.message.register(operator_reply, _is_operator_ticket_reply)' in support, 'operator handler is not filter-bound')
need('dp.message.register(user_support_message, _is_support_prompt_reply)' in support, 'user support handler is not prompt-bound')

# Abuse and privacy boundaries.
need('ForceReply(' in support, 'stateless ForceReply support prompt is missing')
need('SUPPORT_MAX_MESSAGE_CHARS = 2000' in support, 'support message length bound changed')
need('SUPPORT_RATE_LIMIT_COUNT = 3' in support, 'support rate limit count changed')
need('SUPPORT_RATE_LIMIT_WINDOW_SECONDS = 10 * 60' in support, 'support rate limit window changed')
need('SUPPORT_RATE_LIMIT_MAX_BUCKETS = 5000' in support, 'support rate limiter is not memory-bounded')
need('html.escape(response' in support and 'html.escape(text' in support, 'support relay HTML escaping is missing')
need('пароли, коды подтверждения и платёжные секреты' in support, 'secret-handling warning is missing')
need('.table(' not in support and '.rpc(' not in support, 'bank support must not mutate Supabase')

# Payment/bank-review boundaries must stay untouched. Exact price values are
# owned by the later P3.5D payment-contract guard; P2.5A protects only that this
# support surface does not become a second tariff authority.
need(
    'from dz_seller_plans import PLAN_BUSINESS, PLAN_PRO, get_seller_plan_offer' in seller,
    'central seller plan authority is missing',
)
need(
    '_BUSINESS_OFFER = get_seller_plan_offer(PLAN_BUSINESS)' in seller,
    'Business plan no longer resolves through central authority',
)
need(
    '_PRO_OFFER = get_seller_plan_offer(PLAN_PRO)' in seller,
    'Pro plan no longer resolves through central authority',
)
need('Сейчас списание не выполняется' in seller, 'Platega fail-closed checkout boundary changed')
need('BANK_REVIEW_CODE = "Plaтега"' in seller, 'bank review code changed')
need('send_invoice' not in seller, 'seller public bot must not gain a direct invoice path')
need('Starsov' not in support and 'Platega' not in support, 'support relay must remain provider-independent')

print('STAGE_P2_5A_BANK_REVIEW_NATIVE_SUPPORT_OK')
