# Stage P3.4 — DZ Seller Checkout UX + Runtime Wiring

Status: **CANDIDATE IMPLEMENTATION — PRODUCTION SWITCH HOLD**

Date: 2026-08-25

## Objective

Connect the P3.1–P3.3 payment stack into candidate API and DZ Seller runtimes without changing canonical production entrypoints, live Supabase, Timeweb environment variables, Platega callback configuration, or real-money behavior.

## Verification fix carried into P3.2

During P3.4 verification, the first P3.2 candidate was found to mark an order `failed` after ambiguous provider-create/attach errors. That could permit a second payable transaction after a timeout. The candidate was corrected before launch: after provider creation is attempted, ambiguous failures leave the local order `created`, and the unique open-order guard forces reconciliation instead of blind retry.

## Architecture decision

Platega credentials remain in one trusted service: the canonical DZ API runtime. `@dz_seller_bot` does not receive `PLATEGA_MERCHANT_ID` or `PLATEGA_SECRET`.

DZ Seller → authenticated server-to-server internal API → authoritative checkout service → Platega.

Seller runtime receives only `DZ_PAYMENT_API_BASE_URL` and `DZ_SELLER_PAYMENT_INTERNAL_TOKEN`. API receives the internal token, Platega merchant credentials, and HTTPS return/failed URLs. The internal token must be at least 32 characters and is compared with `hmac.compare_digest`.

## Candidate API wiring

Added `bot/dz_payment_api_routes.py` with `POST /internal/dz-seller/payments/platega/checkout`. Caller provides only Telegram id, `business/pro`, and optional username. Seller id, internal plan, RUB amount, currency and access days remain server-authoritative.

Duplicate click behavior: a valid already-attached pending transaction reuses its HTTPS payment URL. An unresolved `created` order or missing transaction URL returns `CHECKOUT_RECONCILIATION_REQUIRED`; DZ never blindly calls Platega again.

## Candidate DZ Seller runtime

Added `bot/dz_seller_payment_runtime.py`. It imports the proven seller bot and installs an outer callback middleware for `dzs_provider_business/pro`, intercepting the old fail-closed placeholder without deleting the bank-reviewed implementation. Bot calls the internal API once, validates returned HTTPS URL, renders `Перейти к оплате`, and leaves `Моя подписка` as the status surface. No Platega credential exists in this runtime.

## Candidate API entrypoint

Added `bot/dz_payment_api_entrypoint.py`. It imports canonical `api_server`, validates payment config, registers internal checkout API and Platega callback, then runs the existing app/health stack. P3.4 deliberately does not switch `runtime_entrypoint.py` or production targets; that is P3.5.

## Return pages

Added `webapp/payment-success.html` and `webapp/payment-failed.html`. They are presentation only. Success explicitly says redirect is not proof of payment; failure warns against blind duplicate payment after a possible bank debit.

## Regression

Extended the single consolidated P3 workflow and added `scripts/stage_p3_4_checkout_runtime_wiring_regression_check.py`. It protects internal auth, API-only provider credentials, shared authority, duplicate reconciliation, outer-middleware interception, callback wiring, and the fact that canonical production entrypoints remain unchanged.

GitHub Actions quota is still exhausted, so this candidate is not CI-green until a real runner executes the consolidated gate.

## Production state

`main`, live Supabase, Timeweb env, Platega callback configuration, canonical API/seller runtimes, real payments and seller entitlements are unchanged.

## P3.5 release gate

Before the first real payment: run consolidated regression; re-review/apply P3.2/P3.3 SQL; verify constraints/grants/RPCs; install secrets only in backend env; deploy return pages; switch candidate API and seller runtimes; configure Platega callback URL; verify health/readiness; then perform one real payment smoke and verify provider transaction, local ledger, callback idempotency and seller expiry.
