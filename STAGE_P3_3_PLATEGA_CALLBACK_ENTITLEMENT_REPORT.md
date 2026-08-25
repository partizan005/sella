# Stage P3.3 — Platega Callback + Entitlement Authority

Status: **CANDIDATE IMPLEMENTATION — CALLBACK NOT WIRED / LIVE SQL HOLD**

Date: 2026-08-25

## Objective

Define a server-only Platega callback boundary that never trusts a browser redirect or callback body alone, independently verifies the provider transaction, atomically finalizes the financial ledger, and prevents a blocked/rejected seller from being reactivated by a late payment callback.

## HTTP runtime audit

DZ already has one canonical aiohttp API runtime in `bot/api_server.py`. It owns the existing application router, request-body bounds, observability, Timeweb health/readiness and server-side Supabase client.

P3.3 therefore does not introduce another HTTP server.

The callback module exposes `register_platega_webhook(...)`, but P3.3 deliberately does not register it in `api_server.py`. Runtime wiring is held for P3.4 so this candidate remains fail-closed until reviewed migrations and backend environment variables are ready.

## Provider verification

Added `bot/platega_webhook.py`.

Callback contract:

1. require `X-MerchantId` and `X-Secret` and compare both in constant time;
2. parse a bounded JSON callback body;
3. validate callback transaction UUID, amount and currency;
4. call authenticated `GET /transaction/{id}` on Platega;
5. compare callback amount/currency to the provider-authoritative response;
6. use current provider status from the server-to-server response, not the browser return URL;
7. require the Platega `payload` to contain the local DZ order UUID created in P3.2;
8. finalize only through backend-only database RPC;
9. return HTTP 200 only after database finalization succeeds.

If Platega still reports `PENDING`, provider verification fails, or the database is temporarily unavailable, the handler returns non-2xx so Platega can perform its documented callback retries.

No merchant id, secret, Telegram id, callback body, or payment URL is written to structured logs.

## Candidate migration — NOT APPLIED LIVE

Prepared `sql/20260825_stage_p3_3_platega_callback_entitlement.sql`.

### Apply-time seller guard

`dz_apply_subscription_order(...)` is replaced with the existing provider-neutral behavior plus one new mandatory guard immediately before entitlement mutation:

- seller row still exists and matches the order Telegram identity;
- `seller.status = 'active'`;
- `seller.active = true`.

If the seller was blocked/rejected/deactivated after checkout creation, the RPC raises `DZ_ERROR:SELLER_NOT_ELIGIBLE` instead of re-enabling the seller.

### Atomic Platega finalization

New backend-only `dz_finalize_platega_transaction(...)`:

- locks provider transaction and local order;
- verifies provider is `platega`;
- verifies provider transaction belongs to the order UUID carried in Platega payload;
- verifies amount and currency against both local ledger rows;
- accepts only `CONFIRMED`, `CANCELED`, `CHARGEBACKED`;
- is idempotent for already-completed same-state callbacks;
- rejects state regression.

`CONFIRMED` records the transaction as `confirmed` and order as `paid` before attempting entitlement application. If seller eligibility changed, the confirmed money remains recorded while entitlement stays unapplied; this can be reconciled manually after the seller state is resolved.

`CANCELED` may only move a pending payment/order to canceled and cannot overwrite confirmed/applied money.

`CHARGEBACKED` records `chargeback` in both financial ledgers. P3.3 deliberately does not automatically mutate the current seller plan because a later paid period may already exist. Automated entitlement reversal belongs to P3.7 after entitlement lineage/reconciliation rules are explicit.

Both RPCs remain `SECURITY INVOKER`; public/anon/authenticated execute is revoked and only `service_role` receives execute.

## Redirect is never payment authority

Success/failed return pages are presentation only. They never activate a tariff. The only activation path is:

Platega callback trigger → authenticated Platega status read → local provider/order/amount/currency checks → backend RPC → hardened `dz_apply_subscription_order`.

## Regression

Added `scripts/stage_p3_3_platega_callback_entitlement_regression_check.py` and extended the single P3 candidate workflow instead of adding a new workflow.

The gate protects callback credential verification, independent provider GET, money checks, local order payload binding, terminal status allowlist, idempotency/state-regression rules, apply-time seller eligibility and backend-only RPC grants.

## Production state

- production unchanged;
- live Supabase unchanged;
- callback route not registered;
- no callback URL configured in Platega;
- no Platega credentials installed into runtime by this Stage;
- no payment created;
- no seller entitlement changed.

## Next Stage

**P3.4 — DZ Seller Checkout UX + Runtime Wiring**

P3.4 will re-audit the candidate stack, apply only the reviewed P3.2/P3.3 migrations at the release gate, wire the callback into the canonical API runtime, make DZ Seller consume the shared server plan catalog, expose the ruble checkout button, and add success/failure/status UX without treating redirects as payment proof.
