# Stage P2.4 — Telegram Stars Technical Verification

Status: implementation and live database hardening complete; production
one-Star smoke pending owner action.

Date: 2026-08-18

## Decision

The DZ Seller subscription path uses only the official Telegram Stars payment
protocol (`currency=XTR`). Starsov is not connected to checkout, does not receive
DZ credentials and is not allowed to activate Business or Pro.

Starsov may be evaluated later as a separate Stars top-up/reseller feature. That
future integration must have its own provider adapter, balance limits, idempotent
orders, reconciliation and a kill switch. It is not part of this stage.

## Production-safety boundary

- Public Business and Pro prices, text and buttons are unchanged.
- The Platega bank-review flow remains fail-closed and performs no charge.
- `/stars_test` is hidden and absent from the Telegram command menu.
- The technical flow is disabled unless both variables are valid:
  - `DZ_SELLER_STARS_SMOKE_ENABLED=true`
  - `DZ_SELLER_STARS_SMOKE_OWNER_ID=<numeric Telegram owner ID>`
- Only the configured owner may create, pre-check or complete the invoice.
- Invoice creation is restricted to the owner's private chat; its destination is
  the server-configured owner ID, never an incoming group/chat destination.
- The Telegram invoice message has content protection enabled to reduce
  accidental forwarding during the temporary smoke window.
- The invoice is exactly 1 Telegram Star (`1 XTR`).
- Telegram payload, owner, currency and amount are revalidated at pre-checkout
  and again after successful payment.
- Legacy duplicate seller rows are resolved with the same deterministic
  canonical ranking as the Marketplace bot before an invoice or RPC is used.
- The pre-checkout seller lookup has a four-second deadline, below Telegram's
  ten-second response boundary.
- A real successful payment is persisted through
  `nevo_apply_subscription_payment` with `p_is_test=true`.
- Test mode records the payment atomically but does not alter the seller's plan
  or `plan_expires_at`.
- Raw Telegram payment charge IDs and owner IDs are not written to application
  logs or Sentry tags.
- The legacy Marketplace payment kill switch was also stripped of raw Telegram
  IDs in its blocked-payment stdout diagnostics.
- The kill switch now installs inside Marketplace `main()` as well as its normal
  entrypoint, and the Procfile uses the unified runtime entrypoint. A legacy
  direct `python bot.py` process can no longer resurrect old public Stars
  checkout or activate Business/Pro during the bank review.
- There is no Starsov HTTP call or token in the production adapter.

The live Supabase contract was inspected before implementation:

- `nevo_apply_subscription_payment` is `SECURITY DEFINER` with fixed
  `search_path=public, pg_temp`;
- `anon` and `authenticated` cannot execute it; `service_role` can;
- `sellers` and `subscription_payments` both have RLS enabled;
- its test branch accepts only `basic/monthly`, exactly one `XTR`, locks the
  seller and payment rows, and skips the seller plan update.

Supabase advisors were also re-run on 2026-08-18. They returned only `INFO`
items. Security items are RLS-enabled tables with no client policy, which is the
intentional deny-by-default posture for service-role-only backend tables such as
`subscription_payments`. Performance items are unused indexes on new or
low-traffic tables; they are retained until production query telemetry is
representative.

## Defense-in-depth completed during P2.4

The security review also closed adjacent, source-backed API weaknesses without
changing Platega-facing prices, links or payment behavior:

- Non-media request bodies are capped at 256 KiB before handlers call
  `request.json()`. Chunked non-media bodies fail closed, while the two
  authenticated streaming media routes retain their explicit per-file bounds.
- The emergency in-process rate limiter is a 10,000-entry LRU rather than an
  unbounded dictionary. Product-event IDs are normalized and sit behind a
  stable per-user ceiling.
- `/public-catalog` and Telegram `shop_`/`product_` deep links expose only
  explicitly available sellers and non-hidden products.
- Buyer-to-seller relay targets must resolve to an active canonical seller at
  deep-link, callback and delivery time; each buyer is limited to five relayed
  messages per five minutes.
- Seller Workspace compatibility registration is idempotent, preventing an
  aiohttp duplicate-route startup failure.
- Product creation and draft publication limits are now authoritative in
  PostgreSQL. The live `nevo_enforce_product_plan_quota` trigger uses a
  transaction-scoped per-seller advisory lock, so concurrent requests cannot
  race past a tariff limit.
- Media quota registration now uses the live service-role-only
  `nevo_register_media_asset` RPC with the same per-seller serialization. If a
  concurrent upload loses the quota race, its object is removed from Storage.
- Unpaid inventory reservations are now serialized per Telegram buyer in
  PostgreSQL. A buyer may hold no more than three active checkout IDs and fifty
  total units at once; fresh UUIDs cannot bypass these database-authoritative
  limits, and a rejected transaction rolls its stock changes back.

All P2.4 migrations were applied to production and verified as
`SECURITY DEFINER` with fixed `search_path=public, pg_temp`; `anon` and
`authenticated` have no execute privilege. Security and performance advisors
were re-run after the final migration and still report only the intentional
deny-by-default RLS and low-traffic unused-index `INFO` notices.

## Files

- `bot/dz_stars_technical_verification.py` — isolated, disabled-by-default
  official Telegram Stars adapter.
- `bot/dz_seller_bot.py` — installs the adapter; public checkout remains intact.
- `bot/bot.py`, `bot/dz_payment_readiness.py`, `Procfile` — close the alternate
  legacy-runtime payment bypass and remove raw Telegram IDs from kill-switch
  diagnostics; also harden Telegram catalog deep links and contact relay.
- `bot/api.py`, `bot/seller_workspace.py` — bound request bodies and fallback
  rate state, enforce catalog visibility, use atomic quota registration and
  keep route registration idempotent.
- `sql/20260818_stage_p2_4_atomic_product_quota.sql` — live atomic product and
  publish-limit trigger.
- `sql/20260818_stage_p2_4_atomic_media_quota.sql` — live atomic media
  registration RPC.
- `sql/20260818_stage_p2_4_buyer_reservation_quota.sql` — live per-buyer active
  checkout and reserved-unit limits.
- `scripts/stage_p2_4_stars_technical_verification_regression_check.py` — static
  security and bank-review invariants.
- `scripts/stage_p2_4_stars_technical_verification_runtime_check.py` — executable
  owner, invoice, pre-checkout, RPC and duplicate-delivery contract test.
- `scripts/stage_p2_4_api_surface_hardening_regression_check.py` — static API,
  catalog, relay and database-atomicity invariants.
- `.github/workflows/nevo-regression.yml` — compiles and runs all P2.4 gates.

## One-Star production procedure

1. Deploy the reviewed P2.4 commit with both variables absent or with
   `DZ_SELLER_STARS_SMOKE_ENABLED=false`.
2. Confirm normal health/readiness and that public tariff buttons still state
   that no charge is performed.
3. Add the numeric owner ID, set the smoke flag to `true`, and redeploy the App
   that hosts the DZ Seller webhook (currently the API App). A polling rollback
   would instead require these variables on that isolated Seller runtime.
4. From that exact Telegram account, open `@dz_seller_bot` and send
   `/stars_test`.
5. Verify the Telegram invoice shows exactly `1 ⭐`, then pay it. This is a real
   one-Star charge; the stage does not automatically refund it.
6. Expect the confirmation that the payment was stored and the tariff/expiry
   were not changed.
7. Set `DZ_SELLER_STARS_SMOKE_ENABLED=false` immediately and redeploy.
8. Verify in Supabase that one test payment exists, is tied to the owner seller,
   and the previous `plan` and `plan_expires_at` values are unchanged.
9. Verify Sentry has no new unresolved error for the test interval.

## Rollback

The immediate kill switch is
`DZ_SELLER_STARS_SMOKE_ENABLED=false` (or removal of either P2.4 variable),
followed by a DZ Seller redeploy. With the gate disabled, no P2.4 Telegram
payment handlers are registered.

## Secret handling

Never paste a Starsov API token, Telegram bot token, Supabase service key or
payment charge ID into chat, screenshots, commits, logs or Sentry. The Starsov
account URL shown during onboarding is not needed by Stage P2.4 and must not be
stored in source code.

## Automated verification

The following checks must stay green before production activation:

```text
STAGE_P2_4_STARS_TECHNICAL_VERIFICATION_OK
STAGE_P2_4_STARS_RUNTIME_OK
STAGE_P2_4_API_SURFACE_HARDENING_OK
STAGE_P2_3_BOT_RUNTIME_RESILIENCE_OK
STAGE_P2_3_1_RUNTIME_ISOLATION_OK
STAGE_P2_3_2_SELLER_WEBHOOK_OK
STAGE17_8_OBSERVABILITY_OK
```
