# Stage P3.1 — Platega Provider Core

Status: **CANDIDATE IMPLEMENTATION — PRODUCTION HOLD**

Date: 2026-08-25

## Audit baseline

P3 starts from production `main` at:

`c0c669b589cfa303d2d5b47ed8b81d47e8f99572`

The separate P2.17A.1 category candidate remains isolated and is not part of this payment branch.

Read-only audit confirmed:

- Platega approved the DZ Seller merchant and merchant access is active.
- Platega test payments use real funds; no sandbox was provided.
- Live Supabase already contains provider-neutral `seller_subscription_orders` and `seller_payment_transactions` ledgers.
- Both payment tables have RLS enabled and no browser/public policies.
- `provider` already allows `platega` and `telegram_stars`.
- provider-scoped external transaction uniqueness already exists.
- `dz_apply_subscription_order(...)` already requires a matching confirmed payment transaction with the same provider, amount and currency before it applies seller access.
- DZ Seller checkout is intentionally fail-closed in production and currently performs no charge.

No live database rows, environment variables, production deployment, or real payment were changed during this Stage.

## Platega API contract verified

Official Platega documentation currently specifies:

- base URL: `https://app.platega.io/`;
- authentication headers: `X-MerchantId` and `X-Secret`;
- generic payment link creation: `POST /v2/transaction/process`;
- payer chooses the payment method on the hosted payment page;
- payment status lookup: `GET /transaction/{id}`;
- callback body includes transaction id, amount, currency, status and payment method;
- confirmed/canceled/chargeback callbacks use `CONFIRMED`, `CANCELED` and `CHARGEBACKED`;
- callback endpoint must be public HTTPS with a trusted certificate;
- provider retries an unsuccessful callback up to three times after the initial attempt.

Platega also documents `metadata.userId` as required for some merchant categories and warns that omitting required payer metadata can disable anti-fraud protection. DZ therefore sends `metadata.userId` proactively.

## P3.1 implementation

Added `bot/platega_provider.py`.

The module is deliberately provider-only. It does not activate a seller, determine a tariff, trust a price from Telegram/frontend, process callbacks, or write payment rows.

It provides:

- lazy backend-only credential loading from `PLATEGA_MERCHANT_ID` and `PLATEGA_SECRET`;
- secret-safe configuration repr;
- async HTTPS Platega client using the existing `aiohttp` dependency;
- generic `POST /v2/transaction/process` payment-link creation;
- no fixed `paymentMethod`, so the hosted form can expose merchant-available methods;
- mandatory payer `metadata.userId`;
- HTTPS validation for return, failure and provider payment URLs;
- UUID validation for provider transaction identifiers;
- authenticated `GET /transaction/{id}` status reads;
- amount/currency/status parsing;
- transaction-id mismatch protection;
- safe exceptions that do not echo provider response bodies or secrets.

## Critical no-retry rule

Platega's documented create-payment contract does not expose an idempotency key.

Therefore `create_payment(...)` performs exactly one POST attempt. If the connection times out after Platega created the transaction but before DZ received the response, the result is ambiguous.

P3.2 must persist a local payment order before provider creation and must not blindly repeat the POST after such an ambiguous failure. Reconciliation/manual recovery is safer than creating duplicate payable transactions.

## Permanent regression

Added `scripts/stage_p3_1_platega_provider_core_regression_check.py`.

It verifies the documented API endpoint/header contract, backend credential boundary, generic payment-method behavior, `metadata.userId`, HTTPS fail-closed behavior, no-retry contract, transaction-id matching, amount/currency status verification, and absence of the live merchant id in source.

## CI budget policy

The P3.1 workflow is intentionally lightweight and PR/manual only. It does not install the full repository dependency set and does not run on every branch push. This is part of the Actions-minute reduction after the August quota was exhausted.

Current GitHub Actions quota remains exhausted, so P3.1 must not be declared CI-green until a real runner executes the gate after quota reset or billing capacity is restored.

## Not in P3.1

P3.1 does **not**:

- create `seller_subscription_orders`;
- call Platega with a real merchant credential;
- modify `bot/dz_seller_bot.py`;
- expose a payment button;
- install callback routes;
- confirm or apply subscriptions;
- implement refunds/chargebacks;
- implement Telegram Stars;
- modify SQL;
- deploy production.

Those belong to P3.2+.

## Next Stage

**P3.2 — Payment Order Authority**

Design/implementation will:

1. accept only a tariff key (`business` / `pro`) from the Telegram user;
2. resolve seller identity server-side;
3. resolve price, internal plan, currency and access days server-side;
4. create the local subscription order first;
5. create one Platega transaction using that authoritative snapshot;
6. persist the provider transaction id without trusting browser/frontend values;
7. define explicit behavior for ambiguous provider-create timeouts;
8. keep production checkout fail-closed until callback authority is complete.
