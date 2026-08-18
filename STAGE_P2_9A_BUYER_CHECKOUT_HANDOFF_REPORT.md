# Stage P2.9A — Buyer Checkout & Order Handoff

Status: implementation and branch verification complete on isolated stage branch. Production merge is intentionally held during Platega bank re-review.

Date: 2026-08-18

## Audit

Read-only audit followed the buyer path:

`home -> category/search -> product -> variant -> cart -> checkout -> order success -> My Orders -> seller contact`

Verified current production facts before implementation:

- production/main is `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`;
- Vercel production is READY on the same SHA;
- live Supabase has 16 products, 5 active sellers and 18 orders;
- all 18 current orders have a checkout_id and there are no expired reservations still left reserved;
- orders/product/favorites/profile/review tables have RLS enabled and anon/authenticated direct SELECT/INSERT grants are disabled;
- `/send-order` derives buyer identity from verified Telegram initData, reloads product price from PostgreSQL, aggregates duplicate cart rows, checks availability and delegates final reservation to `nevo_create_checkout_reservation`;
- stable checkout IDs protect network retries from duplicate orders and duplicate notifications;
- product size/color selection and cart availability are already validated before checkout;
- product return position is already restored when navigating back from a product card.

The audit found three launch-readiness gaps:

1. Buyer order history expects `seller_telegram_id` inside stored order items, but live Supabase has 0/18 orders with that field. Therefore `Написать продавцу` can disappear from My Orders.
2. Buyer checkout exposes `Онлайн` and `При получении` as payment-mode choices even though DZ does not process buyer-to-seller goods payments. Live data already contains one order recorded with `payment_method=online`.
3. Checkout always opens on pickup first. Only 1 of 5 active sellers currently has a pickup address, so most carts can initially land on a disabled pickup state.

A follow-up read-only coverage check showed that every seller represented in current orders has at least one currently published catalog product carrying the existing public `seller_telegram_id` routing field. This permits a frontend compatibility repair without changing the database or API during bank review.

## Design decision

P2.9A is deliberately buyer-frontend only.

- Existing `getOrderSellerTelegramId` remains first priority. If legacy/current order JSON lacks the routing field, the runtime resolves it from the already-loaded trusted public catalog by the order's `seller_id`.
- New checkout UI exposes only `ask_seller` and labels it `Согласовать с продавцом`.
- Copy states explicitly that DZ does not accept payment for the product and that payment is agreed directly with the seller after order confirmation.
- Visible `К оплате` total labels become `Сумма заказа`.
- If any shop in the current cart lacks pickup, the checkout automatically selects Ozon delivery instead of landing on an unavailable pickup action.
- Backend legacy payment-method whitelist remains untouched for stale clients and historical compatibility.

## Security boundary

- No API endpoint is added or changed.
- No Supabase schema, migration, RPC, RLS or policy is changed.
- No direct browser network request is introduced by P2.9A.
- No buyer, seller or admin authority is created in the new runtime.
- `seller_id` is used only to resolve a public routing field already present in the trusted catalog; it is never accepted as mutation authority.
- Server-side Telegram initData validation, authoritative DB price checks, atomic reservation and buyer-owned order history remain unchanged.
- No Platega, Starsov, Telegram Stars, seller tariff or seller-bot code is changed.
- The runtime uses bounded one-shot startup retries only; it adds no MutationObserver or recurring timer.

## Files

- `webapp/js/dz-buyer-checkout-handoff.js` — buyer order-contact fallback, payment-boundary copy and delivery fallback.
- `webapp/css/dz-buyer-checkout-handoff.css` — Telegram-native explanatory checkout note.
- `webapp/js/frontend-composition.js` — marketplace-only composition of the P2.9A assets.
- `scripts/stage_p2_9a_buyer_checkout_handoff_regression_check.py` — permanent security/scope/UX regression gate.
- `.github/workflows/stage-p2-9a-buyer-checkout-handoff.yml` — dedicated syntax and regression CI.
- `STAGE_P2_9A_BUYER_CHECKOUT_HANDOFF_REPORT.md` — this report.

## Verification

Branch verification completed successfully before production hold:

- dedicated `Stage P2.9A Buyer Checkout Handoff` workflow: SUCCESS;
- full `DZ Regression Gate`: SUCCESS;
- `Stage 17.7 Supabase Hardening Gate`: SUCCESS;
- `Stage P2.5A Bank Review Native Support`: SUCCESS;
- Vercel generated a READY preview deployment for the branch;
- preview `frontend-composition.js` serves the marketplace-only P2.9A CSS/runtime loader;
- diff scope contains only the six files listed above;
- production was not deployed or modified;
- live Supabase was not mutated.

## Production hold

Do not merge this stage into `main` while Platega bank re-review is pending. Preview and CI verification are allowed. Production remains on the bank-reviewed P2.5A build.

Before a future production merge:

1. re-audit current main/production and any P2.7/P2.8 merges;
2. run complete DZ, Stage 17.7 and P2.9A regression gates;
3. Telegram-preview test a single-seller order with pickup unavailable and verify delivery is selected automatically;
4. Telegram-preview test a pickup-capable order and verify pickup remains selected;
5. verify checkout shows only seller-coordinated payment copy and `Сумма заказа`;
6. verify My Orders shows `Написать продавцу` for current legacy orders and opens the DZ buyer bot contact flow;
7. verify a repeated checkout retry still returns the same checkout and does not duplicate the order.

## Deferred hardening

After the bank review, buyer-orders can be enriched server-side with a dedicated seller contact routing field so order contact does not depend on the seller retaining a public catalog product. That backend enrichment is intentionally not mixed into this bank-review-safe frontend stage.
