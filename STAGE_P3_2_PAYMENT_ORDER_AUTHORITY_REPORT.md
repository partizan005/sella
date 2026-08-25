# Stage P3.2 — Payment Order Authority

Status: **CANDIDATE IMPLEMENTATION — LIVE SQL / PRODUCTION HOLD**

Date: 2026-08-25

## Objective

Bind Platega payment creation to a server-authoritative DZ Seller subscription order without trusting seller id, amount, currency, internal plan, or access duration from Telegram/frontend inputs.

## Live read-only audit

Before implementation, live Supabase showed:

- 5 seller rows;
- 5 distinct Telegram identities;
- all 5 sellers are `status='active'` and `active=true`;
- both new payment-ledger tables remain empty;
- both payment tables have RLS enabled;
- provider-scoped external transaction uniqueness already exists.

No live rows were modified.

## Authority contract

The public checkout service input is intentionally limited to:

- verified Telegram identity;
- public plan key (`business` or `pro`);
- optional Telegram username for provider metadata.

The caller cannot provide:

- `seller_id`;
- internal plan;
- payment amount;
- currency;
- access days.

Those values come from the trusted server-owned plan catalog.

## Server-owned plan catalog

Added `bot/dz_seller_plans.py`:

- Business → internal `basic` → 9 990 RUB → 30 days;
- Pro → internal `pro` → 19 990 RUB → 30 days;
- billing period is monthly;
- terms snapshot version is `2026-08-13-v1`.

The existing DZ Seller UI still carries its frozen display constants until P3.4. P3.4 must switch the bot UI to this shared catalog before launch so price/business logic cannot drift.

## Checkout service

Added `bot/dz_subscription_checkout.py`.

Flow:

1. normalize Telegram id;
2. resolve exactly one active seller server-side by Telegram id;
3. reject missing/inactive/ambiguous seller identity;
4. resolve plan/price/currency/duration from server catalog;
5. reject an already-open Platega checkout for the same seller/plan;
6. insert local `seller_subscription_orders` row with status `created`;
7. call P3.1 `PlategaClient.create_payment(...)` exactly once;
8. bind provider `payload` to the local order UUID and `metadata.userId` to the Telegram identity;
9. atomically attach the provider transaction through `dz_attach_platega_transaction(...)`;
10. return the payment URL only after database attachment succeeds.

If provider creation fails before a usable link is returned, the still-`created` local order is marked `failed` best-effort so the user can retry. The provider client itself never retries POST automatically.

If the provider succeeded but the atomic attach result becomes ambiguous, no payment URL is returned. This is intentionally fail-closed; P3.3 reconciliation can recover the state rather than exposing an untracked payable URL.

## Candidate migration — NOT APPLIED LIVE

Prepared `sql/20260825_stage_p3_2_payment_order_authority.sql`.

Exact changes:

1. `seller_subscription_orders.seller_id` changes from `ON DELETE CASCADE` to `ON DELETE RESTRICT`.
2. `seller_payment_transactions.order_id` changes from `ON DELETE CASCADE` to `ON DELETE RESTRICT`.
3. `service_role` loses `DELETE` and `TRUNCATE` on both financial ledgers while retaining read/insert/update authority.
4. a partial unique index permits only one Platega `created/pending` order per seller + plan at a time;
5. `dz_attach_platega_transaction(...)` atomically verifies provider, order state, amount and currency, inserts the pending provider transaction, and moves the local order to `pending`;
6. RPC execute is revoked from public/anon/authenticated and granted only to `service_role`.

The migration file is committed for review only. Live Supabase is unchanged.

## Regression

Added `scripts/stage_p3_2_payment_order_authority_regression_check.py`.

It protects:

- exact Business/Pro server pricing;
- no caller-controlled seller id/amount/currency/duration;
- server-side seller resolution;
- active-seller requirement;
- local-order-first flow;
- local-order UUID in Platega payload;
- Telegram identity in provider antifraud metadata;
- atomic attach RPC;
- financial FK RESTRICT semantics;
- destructive privilege revocation;
- open-checkout uniqueness;
- provider/amount/currency verification;
- backend-only RPC execution;
- no live merchant id in source.

The existing P3 workflow was expanded rather than adding another Actions workflow, reducing duplicate CI usage.

## Remaining launch blocker discovered

The existing `dz_apply_subscription_order(...)` can set `sellers.active=true` when applying a paid order and does not currently re-check that the seller was not blocked/rejected after payment creation.

P3.3 must close that proven time-of-check/time-of-use gap before any callback can activate access.

## Production state

- production code unchanged;
- live Supabase unchanged;
- no Platega environment variables installed;
- no callback URL configured;
- no real payment created;
- DZ Seller remains fail-closed.

## Next Stage

**P3.3 — Platega Callback + Entitlement Authority**

It will verify callback credentials, independently re-read transaction state from Platega, atomically confirm the ledger, harden seller eligibility at apply time, make duplicate callbacks idempotent, and handle canceled/chargeback terminal states without trusting the redirect URL.
