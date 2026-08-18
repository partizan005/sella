# Stage P2.5A — DZ Seller Native Support Compliance

Status: implementation complete on stage branch; CI, production deploy and live user/operator relay verification pending.

Date: 2026-08-18

## Bank requirement

Platega reported a new bank-review requirement: `@dz_seller_bot` must provide its own support channel for this project.

Before this stage, DZ Seller already exposed a Support button and published support page, but the bot did not provide a native user-to-operator conversation. The bank-visible gap was therefore real and source-backed.

## Design

The support flow is intentionally independent from payment and subscription authority:

1. User opens `Поддержка` in `@dz_seller_bot`.
2. `Написать в поддержку` starts a Telegram `ForceReply` prompt.
3. The user's text is relayed to one server-configured private support operator.
4. The operator replies directly to the bot-created ticket message.
5. The bot parses the ticket marker and sends the operator's escaped text back to the user.

No support database table is introduced. The Telegram ticket message itself contains the routing marker, so operator replies continue to work across application restarts without in-memory ticket state.

## Security boundary

- Support operator authority comes only from `DZ_SELLER_SUPPORT_CHAT_ID` on the server.
- The configured operator must be a positive numeric Telegram ID and the operator reply must originate from that same private chat/account.
- No `admin_id`, `seller_id`, support destination or other authority is accepted from frontend/user payloads.
- User and operator text is limited to 2000 characters and HTML-escaped before relay.
- User ticket creation is rate-limited to 3 requests per 10 minutes with a bounded 5000-entry in-memory LRU.
- User support input is accepted only as a reply to the bot's dedicated support prompt.
- Operator output is accepted only as a reply to a bot-created message containing a valid `DZSUPPORT` ticket marker.
- Support telemetry records only event/state/error type; Telegram IDs and message bodies are not added to structured logs or Sentry tags.
- The support module performs no Supabase table mutation or RPC.

## Payment boundary

This stage does not change:

- Business price: 9 990 RUB / 30 days;
- Pro price: 19 990 RUB / 30 days;
- Platega project link or bank-review project identity;
- provider-ready fail-closed checkout text and behavior;
- Telegram Stars technical-verification flow;
- subscription activation authority;
- Starsov evaluation.

Public subscription checkout remains fail-closed until the approved payment-provider stage.

## Files

- `bot/dz_seller_support.py` — native support relay and authority/rate/length guards.
- `bot/dz_seller_bot.py` — native support button, explanatory copy, installer and `/support` command-menu entry.
- `scripts/stage_p2_5a_bank_review_native_support_regression_check.py` — permanent static compliance/security boundary.
- `.github/workflows/stage-p2-5a-bank-review-native-support.yml` — compile and regression CI.

## Required production configuration

Set only on the backend application that hosts the DZ Seller webhook:

`DZ_SELLER_SUPPORT_CHAT_ID=<private Telegram operator ID>`

The operator account must open `@dz_seller_bot` and send `/start` once before the bot can deliver support tickets to that account.

## Live verification plan

After merge/deploy:

1. Open `@dz_seller_bot` as a normal user.
2. Open Support -> Write to support.
3. Send one text question through the ForceReply prompt.
4. Confirm the operator account receives the ticket.
5. Reply to that exact ticket message from the configured operator account.
6. Confirm the original user receives `Ответ поддержки DZ Seller`.
7. Confirm public tariffs and provider-ready no-charge behavior are unchanged.
8. Confirm marketplace polling runtime remains healthy and DZ Seller remains webhook-owned.

## Rollback

Remove/disable the native-support code through the preceding production commit, or temporarily remove `DZ_SELLER_SUPPORT_CHAT_ID` to fail closed. With the environment variable missing, support ticket delivery is unavailable rather than routed to an untrusted destination.
