# Stage P2.10A — Seller & Order Identity Integrity

Status: **IMPLEMENTED + VERIFIED ON ISOLATED BRANCH · PRODUCTION HOLD**

## Objective

Close the launch-readiness identity issues found in P2.10 without changing live Supabase or the bank-visible production deployment:

- stop hard-deleting seller identity/history;
- stop exposing seller Telegram numeric IDs through buyer/public payloads;
- make buyer → seller handoff durable even when an active seller has no public products;
- keep the existing trusted `@dz_app_bot` contact relay as the final messaging boundary.

## Audit basis

P2.10 verified that production `main` still physically deletes seller products and the seller row through `seller-action=delete`, while orders remain historical records. It also verified that `/public-catalog` exposes `seller_telegram_id` and that current order contact depends on product/catalog routing.

Live Supabase showed 5 active sellers, 16 published products and 18 orders with no orphan orders/products. P2.10A therefore preserves existing rows rather than introducing a migration/backfill.

## Design

### Safe seller archive

The trusted API-server identity middleware intercepts the existing superadmin `seller-action=delete` request before legacy destructive logic can run.

It now:

1. verifies Telegram initData and superadmin authority server-side;
2. applies the existing distributed seller-action rate limit;
3. writes mandatory immutable `seller.archive` audit `requested`;
4. changes only `sellers.status -> archived` and `active -> false`;
5. preserves products and all order/history rows;
6. records terminal `success` or `failure` using the same audit request ID.

No SQL/DDL is required because the current `sellers.status` column has no enum/check constraint preventing `archived`.

### Opaque seller contact routing

A shared server-only HMAC token module signs seller database IDs with domain separation. `DZ_CONTACT_ROUTE_SECRET` may be configured explicitly; otherwise the already-server-only marketplace `BOT_TOKEN` is used as the shared secret between API and marketplace bot runtime.

Buyer/public responses are sanitized at the trusted API boundary:

- `/public-catalog` and `/public/home` receive catalog-scoped `seller_contact_token`;
- `/my-orders` and `/send-order` receive order-scoped `seller_contact_token`;
- `seller_telegram_id` is removed;
- legacy `/send-order` seller `telegram_id` is removed when a seller_id is present.

The browser sends only the opaque token plus Telegram initData to `POST /seller-contact/resolve`.

For order-scoped tokens, the resolver additionally proves that the authenticated buyer has an order for the resolved seller. The resolver never returns the seller Telegram ID; it returns a signed `@dz_app_bot` deep link.

Inside the trusted marketplace-bot process, an outer middleware verifies that bot token, resolves the seller row by database ID and only then translates it to the existing internal `contact_<telegram_id>` relay contract. The raw Telegram ID never needs to be serialized to the browser.

### Buyer / superadmin compatibility

`dz-seller-identity-integrity.js` is composed only on marketplace and superadmin pages.

Buyer compatibility patches:

- product contact uses `seller_contact_token`;
- order history uses order-scoped tokens;
- order success adapts the existing contact renderer without changing checkout authority.

Superadmin compatibility patches:

- visible `Удалить` action becomes `Архивировать`;
- confirmation explicitly states that products/orders/history are preserved;
- the existing trusted `/seller-action` endpoint remains the mutation boundary.

## Security invariants

- no `seller_id`, `telegram_id` or authority supplied by frontend is trusted without Telegram/server resolution;
- public/browser payloads no longer require raw seller Telegram numeric IDs;
- signed contact tokens are HMAC-protected and Telegram-deep-link-safe;
- order-scoped resolution proves buyer/order ownership;
- blocked/archived/inactive sellers cannot be newly contacted through the resolver;
- seller archive is audited and has terminal outcomes;
- no hard seller/product delete is performed by the new boundary;
- no secret is added to frontend;
- no SQL migration or live Supabase mutation is part of this Stage.

## Files

- `bot/seller_identity.py`
- `bot/seller_identity_integrity.py`
- `bot/seller_identity_bot_route.py`
- `bot/api_server.py`
- `bot/dz_bot_entrypoint.py`
- `webapp/js/dz-seller-identity-integrity.js`
- `webapp/js/frontend-composition.js`
- `scripts/stage_p2_10a_seller_order_identity_integrity_regression_check.py`
- `.github/workflows/stage-p2-10a-seller-order-identity-integrity.yml`
- this report

## Production hold

**Do not merge while Platega bank re-review is pending.**

No live Supabase migration is needed or allowed for this Stage. Preview/CI are permitted. Production must remain on the bank-reviewed P2.5A main SHA until the external review constraint is cleared.

## Verification

Verified on the isolated branch and repeated after single-commit squash:

- dedicated P2.10A Seller Order Identity Integrity gate — **SUCCESS**;
- permanent DZ Regression Gate — **SUCCESS**;
- Stage 17.7 Supabase Hardening Gate — **SUCCESS**;
- P2.5A Bank Review Native Support regression — **SUCCESS**;
- Vercel Preview — **READY**;
- branch diff — exactly 1 Stage commit and the 10 expected P2.10A files, with no SQL, `bot/api.py`, or `bot/bot.py` changes;
- live Supabase control check remained 5 active sellers, 0 archived sellers, 16 products and 18 orders;
- no live Supabase migration/mutation was performed;
- production `main` and production Vercel remain on P2.5A SHA `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`.

## Deferred / merge-order note

P2.9A currently contains a temporary public-catalog seller-ID fallback. When production hold is lifted, P2.10A should become the contact-routing authority and P2.9A must be rebased/recomposed so its checkout/payment-copy changes remain while its raw-ID contact fallback is dropped.
