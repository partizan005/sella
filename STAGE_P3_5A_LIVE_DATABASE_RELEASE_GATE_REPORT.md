# Stage P3.5A — Live Payment Database Release Gate

Status: **LIVE DATABASE GATE VERIFIED — RUNTIME / REAL PAYMENT STILL OFF**

Date: 2026-08-25

## Scope

P3.5A applies and verifies only the reviewed P3.2/P3.3 payment-database migrations. It does not deploy payment runtime code, install Platega credentials, configure the Platega callback URL, expose a live checkout button, create a payment, or change seller entitlement.

## Baseline before mutation

Read-only preflight confirmed:

- `seller_subscription_orders` rows: 0;
- `seller_payment_transactions` rows: 0;
- both financial FKs were still `ON DELETE CASCADE`;
- `service_role` still held `DELETE` and `TRUNCATE` on both ledgers;
- `dz_apply_subscription_order(...)` existed in its pre-P3.3 form;
- `dz_attach_platega_transaction(...)` and `dz_finalize_platega_transaction(...)` did not exist.

## P3.2 live migration

Applied Supabase migration:

- version: `20260825115055`;
- name: `stage_p3_2_payment_order_authority`.

Post-apply verification confirmed:

- `seller_subscription_orders.seller_id` now uses `ON DELETE RESTRICT`;
- `seller_payment_transactions.order_id` now uses `ON DELETE RESTRICT`;
- `service_role` no longer has `DELETE` or `TRUNCATE` on either financial ledger;
- `seller_subscription_orders_platega_open_uidx` exists as a unique partial index for `provider='platega'` and `status in ('created','pending')`;
- `dz_attach_platega_transaction(uuid,text,numeric,text,jsonb)` exists;
- attach RPC is `SECURITY INVOKER`;
- execute is available to `service_role` and unavailable to `anon` / `authenticated`;
- payment-ledger row counts remained 0 / 0.

## P3.3 live migration

Applied Supabase migration:

- version: `20260825115147`;
- name: `stage_p3_3_platega_callback_entitlement`.

Post-apply verification confirmed:

- hardened `dz_apply_subscription_order(uuid,timestamptz)` contains the apply-time `DZ_ERROR:SELLER_NOT_ELIGIBLE` guard;
- `dz_finalize_platega_transaction(uuid,text,text,numeric,text,timestamptz)` exists;
- finalizer contains `CONFIRMED`, `CANCELED`, and `CHARGEBACKED` terminal-state handling;
- amount and currency mismatch guards are present in the Platega finalizer;
- attach/apply/finalize RPCs are all `SECURITY INVOKER`;
- all three RPCs are executable by `service_role` and not by `anon` / `authenticated`;
- payment-ledger row counts remained 0 / 0.

## Data safety

No test order, payment transaction, seller-plan mutation, entitlement extension, or payment-provider call was performed during P3.5A.

## Remaining release gates

Payment is still not live. Before a real payment:

1. run the consolidated P3 regression when GitHub Actions capacity is available, or perform an equivalent controlled local/static gate;
2. deploy the reviewed P3 candidate code;
3. configure backend-only Platega environment variables;
4. configure the separate internal seller-payment token;
5. deploy the presentation-only success/failure pages;
6. switch the canonical API and DZ Seller runtimes to the payment candidate entrypoints;
7. configure the public HTTPS Platega callback URL;
8. verify API and bot health/readiness;
9. perform exactly one real payment smoke test;
10. verify provider transaction, local ledger, callback idempotency, and seller expiry before declaring P3.5 complete.

## Current production boundary

Live Supabase payment schema is now P3-ready, but runtime checkout remains off. No Platega secret is committed to GitHub and no real payment can be initiated by the current production DZ Seller flow from this Stage alone.
