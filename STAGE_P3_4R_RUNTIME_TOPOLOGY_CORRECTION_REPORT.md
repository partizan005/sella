# Stage P3.4R — Runtime Topology Correction

Status: **CANDIDATE IMPLEMENTATION — PRODUCTION DEPLOY HOLD**

Date: 2026-08-25

## AUDIT

Production topology was reconstructed from current `main` and the closed
P2.3.1/P2.3.2 history before changing the candidate.

Confirmed authority:

- `Docker DZ` is the canonical API runtime;
- `@dz_seller_bot` is mounted on that same API runtime through
  `dz_seller_webhook.py`;
- P2.3.2 explicitly moved Seller from separate polling to the existing API
  webhook so a third always-on Timeweb app would not be required;
- `DZ MARKETPLACE` remains the isolated Marketplace polling runtime for
  `@dz_app_bot`;
- the first P3.4 candidate's internal Seller→API HTTP hop duplicated the real
  topology and was never deployed.

## DESIGN

Canonical payment topology:

Telegram → `@dz_seller_bot` webhook → Docker DZ API process →
`SubscriptionCheckoutService` → `PlategaClient` → Platega.

Provider callback:

Platega → `/payments/platega/callback` on the same Docker DZ API →
server-to-server transaction verification → backend-only finalization RPC →
provider-neutral subscription apply RPC.

No internal payment API, second seller runtime, payment internal token, or
Seller payment base URL exists in the corrected design.

## IMPLEMENT

### Same-process Seller checkout

Added `bot/dz_seller_payment_checkout.py`.

It installs an outer callback middleware into the already-mounted Seller
dispatcher. The bank-reviewed `callback_provider_pending` placeholder remains in
`dz_seller_bot.py` as fail-closed rollback behavior; when Platega backend config
is valid the middleware intercepts only `dzs_provider_business/pro`.

The checkout uses the Seller runtime's trusted server-side Supabase client and
calls the shared `SubscriptionCheckoutService` and `PlategaClient` directly.
No browser or Marketplace bot receives provider credentials.

### Checkout recovery

`bot/dz_subscription_checkout.py` now centralizes duplicate-click recovery.

- a safely attached local `pending` order with exactly one pending Platega
  transaction and a validated HTTPS payment URL is reused;
- an unresolved `created` order fails with
  `CHECKOUT_RECONCILIATION_REQUIRED`;
- a provider-create timeout/disconnect never unlocks a blind second checkout;
- the database partial unique index remains the concurrency backstop.

### Existing Seller webhook integration

`bot/dz_seller_webhook.py` installs the payment middleware into the existing
webhook dispatcher. Invalid payment configuration fails closed for payments
without disabling the rest of DZ Seller.

### Canonical callback ownership

`bot/api_server.py` now registers `register_platega_webhook(...)` directly on
the canonical API application. No alternate API entrypoint is used.

### Readiness

`bot/readiness.py` exposes `seller_payments`. If either Platega backend
credential is present, payment checkout becomes a required readiness component.
A missing/invalid return URL, failed URL, or payment middleware installation
therefore prevents a falsely green payment launch.

### Retired incorrect P3.4 files

Removed:

- `bot/dz_payment_api_routes.py`
- `bot/dz_payment_api_entrypoint.py`
- `bot/dz_seller_payment_runtime.py`
- `scripts/stage_p3_4_checkout_runtime_wiring_regression_check.py`

The corrected runtime no longer uses:

- `DZ_SELLER_PAYMENT_INTERNAL_TOKEN`
- `DZ_PAYMENT_API_BASE_URL`
- `/internal/dz-seller/payments/platega/checkout`

## VERIFY / REGRESSION

Added `scripts/stage_p3_4r_runtime_topology_correction_regression_check.py` and
updated the single consolidated P3 workflow.

The gate protects:

- exact existing Docker DZ + Seller webhook topology;
- no internal HTTP payment hop;
- no Platega coupling in Marketplace polling runtime;
- direct shared checkout/provider authority;
- duplicate/reconciliation invariants;
- callback registration on canonical API;
- payment-aware readiness;
- bank-reviewed Seller placeholder preservation;
- redirect pages remaining presentation-only;
- no committed live Merchant ID.

GitHub Actions quota remains exhausted, so this candidate cannot be labelled
CI-green until the consolidated workflow receives a real runner.

## PRODUCTION STATE

- `main` remains unchanged by P3.4R;
- P3.2/P3.3 database migrations from P3.5A remain live and verified;
- payment ledger remains untouched by this code correction;
- no Platega callback URL is configured yet;
- no real Platega payment has been created;
- no new Timeweb app/runtime is required.

## RISKS CLOSED

- duplicate internal payment authority;
- unnecessary shared secret between two processes;
- unnecessary network hop and timeout surface;
- accidental Platega coupling to `@dz_app_bot`;
- blind duplicate payment after ambiguous create;
- payment config appearing healthy while checkout middleware is unavailable.

## NEXT

**P3.5B — Production Runtime/Return URL Release Gate**

Before deploy:

1. ensure Docker DZ contains only the required Platega backend credentials;
2. publish stable production success/failed pages;
3. set their HTTPS URLs in Docker DZ;
4. remove the now-unused `DZ_SELLER_PAYMENT_INTERNAL_TOKEN` if it was added;
5. configure Platega callback URL only after the exact production callback
   endpoint is live;
6. deploy the corrected candidate;
7. verify `/health/live` and `/health/ready`;
8. only then perform one real-payment smoke.
