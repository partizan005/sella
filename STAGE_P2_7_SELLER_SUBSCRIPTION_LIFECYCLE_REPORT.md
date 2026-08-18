# Stage P2.7 — Seller Subscription Lifecycle

Status: IMPLEMENT prepared on isolated branch; live Supabase migration and production merge intentionally held while Platega bank re-review is pending.

Date: 2026-08-18

## Audit baseline

P2.7 started from production `main` at `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`.

Read-only audit confirmed:

- DZ already has a permanent Start plan (`free`) with a 5-product limit.
- The existing marketplace bot checks seller subscription expiry hourly and downgrades expired paid plans to Start without disabling the shop.
- Over-limit products are hidden, not deleted.
- Provider-neutral `seller_subscription_orders`, `seller_payment_transactions` and `dz_apply_subscription_order` already exist.
- The old Telegram Stars subscription invoice route remains fail-closed with `SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED`.
- Live Supabase had no durable seller-trial table/RPC before P2.7.
- Existing sellers include legacy/manual future plan expiries, so P2.7 must not auto-backfill current accounts.

## Design

### Standard trial

New sellers receive a one-time Business trial when their first product becomes publicly published.

The duration is server-configured. Initial default: 14 days.

Automatic trial launch defaults to disabled. When a superadmin turns it on, the backend resets `standard_eligible_from` to that moment, so accounts created before launch are not silently backfilled.

### Founding Seller trial

A superadmin may explicitly grant a one-time Founding Seller trial.

Initial default duration: 60 days.

The grant refuses to overwrite a currently active future entitlement or an account with prior paid-access history.

### Permanent post-trial state

P2.7 does not introduce another permanent free plan. Expiry continues through the existing lifecycle worker:

`Business trial -> Start`

The shop stays active. Products beyond the Start limit are hidden but preserved.

## Database boundary

Prepared migration:

`sql/20260818_stage_p2_7_seller_trial_lifecycle.sql`

It adds:

- `seller_trial_settings`
- `seller_trial_grants`
- `dz_activate_seller_trial(...)`
- `dz_activate_standard_trial_on_first_publish()` trigger function
- `dz_products_first_publish_trial` product trigger

Security properties:

- automatic trial is disabled by default;
- trial history is unique by Telegram identity;
- deleting/recreating a seller row does not erase trial history;
- both tables have RLS enabled;
- no anon/authenticated policies are created;
- direct table access and RPC execution are backend-only;
- product publication is never rolled back if optional trial evaluation fails.

## First-publication authority

Trial activation is database-owned rather than frontend-owned.

The product trigger activates only when:

- an inserted product is published; or
- a draft/hidden product transitions to published;
- after the write, this is the seller's first published product.

Ordinary edits to an already-published product do not retrigger trial evaluation.

## Paid conversion compatibility

P2.7 reuses the existing seller entitlement columns:

- `sellers.plan`
- `sellers.plan_expires_at`

A Business payment made during an active Business trial continues to use the existing `dz_apply_subscription_order` same-plan extension behavior, so paid access extends from the current future expiry instead of discarding remaining trial time.

## Control Plane

Prepared trusted backend routes:

- `POST /control/trials/get`
- `POST /control/trials/save`
- `POST /control/trials/sellers`
- `POST /control/trials/grant-founding`

All routes require verified Telegram initData for the configured superadmin and use backend-only Supabase authority.

Settings mutations and manual Founding grants are audit logged.

Prepared Superadmin UI:

- automatic trial on/off;
- standard trial duration;
- Founding trial duration;
- current rollout eligibility boundary;
- seller selector for explicit Founding grants;
- trial summary.

The UI has no direct Supabase mutation and is loaded only on `superadmin.html`.

## Bank-review freeze

P2.7 intentionally does not change:

- `@dz_seller_bot` username/link;
- Business public price: 9 990 RUB / 30 days;
- Pro public price: 19 990 RUB / 30 days;
- bank-visible support flow;
- public payment flow;
- Platega integration;
- Telegram Stars technical verification;
- Starsov evaluation.

No live SQL is applied and no production deployment is performed during the bank re-review.

## Verification gate

Prepared permanent regression:

`scripts/stage_p2_7_seller_subscription_lifecycle_regression_check.py`

It checks:

- one-time Telegram-identity trial history;
- fail-closed default;
- RLS/backend-only access;
- first-publication trigger semantics;
- no overwrite of active/paid entitlements;
- compatibility with paid same-plan extension;
- existing Start downgrade lifecycle;
- superadmin-only Control Plane;
- no direct browser Supabase authority;
- legacy Stars checkout remains fail-closed;
- bank-visible public tariffs remain unchanged;
- no Platega or Starsov provider integration is introduced by P2.7.

Workflow:

`.github/workflows/stage-p2-7-seller-subscription-lifecycle.yml`

## Deployment hold

The next safe sequence after branch CI is green:

1. Keep branch/PR unmerged while Platega review is pending.
2. After bank approval, re-audit current `main` and live Supabase.
3. Apply the exact reviewed migration to live Supabase.
4. Verify schema, RLS, RPC permissions and default `auto_trial_enabled=false`.
5. Merge/deploy code.
6. Verify production API/Control Plane.
7. Enable automatic trials from Control Plane only when ready.
8. Run a real first-publication trial smoke with a fresh seller identity.
9. Verify expiry/downgrade regression.
10. Close P2.7.
