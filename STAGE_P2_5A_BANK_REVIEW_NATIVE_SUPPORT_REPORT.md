# Stage P2.5A — DZ Seller Native Support Compliance

Status: CLOSED. Implementation, CI, production deploy and live user/operator relay verification completed.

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

The backend application hosting the DZ Seller webhook has:

`DZ_SELLER_SUPPORT_CHAT_ID=<private Telegram operator ID>`

The operator account opened `@dz_seller_bot` before live verification.

## Verification completed

- PR #58 was squash-merged to `main`.
- Production merge SHA: `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`.
- Vercel production deployment for the same SHA reached `READY`.
- DZ Regression Gate passed.
- P2.5A native-support gate passed.
- Stage 17.7 Supabase hardening gate remained green.
- Marketplace polling runtime restarted under a fresh lease owner.
- The separate DZ Seller polling lease remained expired, confirming webhook ownership was not regressed.
- Live Telegram route `user -> ticket -> operator` was verified.
- Live Telegram route `operator reply -> original user` was verified.
- Operator received the bot confirmation that the reply was delivered.
- Public tariffs/payment-provider readiness remained unchanged.
- No Supabase schema/data change was required by P2.5A.

## Bank-review state after closure

After live verification, Platega confirmed that the project was being sent for approval again.

While that review is pending, bank-visible bot/site/link identity, support flow, public tariffs and payment flow must remain frozen unless a new bank requirement proves a change is necessary.

## Rollback

If a future regression is proven, revert the native-support implementation through the preceding production commit, or temporarily remove `DZ_SELLER_SUPPORT_CHAT_ID` to fail closed. With the environment variable missing, support ticket delivery is unavailable rather than routed to an untrusted destination.
