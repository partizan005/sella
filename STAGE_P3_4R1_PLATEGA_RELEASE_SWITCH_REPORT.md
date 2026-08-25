# Stage P3.4R.1 — Platega Release Switch

Status: candidate-only safety hardening before backend production release.

## Purpose

Add an explicit fail-closed production launch switch for DZ Seller Platega checkout so the payment backend can be deployed and verified before users can create real provider transactions.

## Runtime contract

- `DZ_PLATEGA_PAYMENTS_ENABLED` defaults to disabled when unset.
- While disabled, DZ Seller keeps the existing bank-reviewed fail-closed provider placeholder.
- Platega credentials may already exist in Docker DZ without making API readiness fail or enabling checkout.
- The Platega callback endpoint may be deployed and verified independently of the checkout launch switch.
- Enabling requires an explicit true-like value (`1`, `true`, `yes`, `on`).

## Safety

No secrets, merchant IDs, payment amounts, seller IDs, or provider URLs are committed by this Stage.
No SQL or live Supabase mutation is part of this Stage.
No Marketplace polling runtime changes.

## Release order

1. Merge/deploy backend with switch unset/false.
2. Verify API health/readiness and Seller webhook.
3. Verify callback endpoint is mounted and rejects unauthenticated requests.
4. Confirm Platega Callback URL is saved.
5. Set `DZ_PLATEGA_PAYMENTS_ENABLED=true` only as the final launch action.
6. Perform the first real payment smoke test and verify ledger + entitlement.
