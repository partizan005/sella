# Stage P2.10B — Subscription Authority Cleanup

Status: **IMPLEMENTED + VERIFIED ON STACKED ISOLATED BRANCH · PRODUCTION HOLD**

## Objective

Close the proven subscription-authority edge case found after P2.7 without repeating already-closed payment work and without modifying any current seller entitlement.

P2.10 initially flagged the legacy Telegram Stars code as a possible launch blocker. A deeper read-only audit corrected that conclusion: Stage 17.1 already installs a bot-level outer middleware before polling that intercepts legacy subscription callbacks, rejects Telegram Stars pre-checkout, and stops `successful_payment` before the old activation handler can run. The permanent Stage 17.1 regression gate explicitly enforces this contract. P2.10B therefore does **not** duplicate or modify the Stars kill switch.

## Live audit basis

Read-only Supabase inspection on 2026-08-18 found 5 active sellers with non-free access:

- one legacy `vip` entitlement with a 2027 expiry;
- two legacy `pro` entitlements with far-future 2126 expiries;
- one legacy `basic` entitlement with `plan_expires_at = NULL`;
- one legacy `pro` entitlement with a 2027 expiry.

Both current payment-history stores are empty:

- `seller_subscription_orders`: 0 rows;
- `subscription_payments`: 0 rows.

Therefore none of the current seller plan assignments is evidenced by the current payment tables. They must remain untouched and be treated as legacy/manual access until individually classified in a later normalization decision.

## Proven P2.7 edge case

The prepared P2.7 `dz_activate_seller_trial(...)` already rejects:

- active non-free entitlements with a future expiry;
- current paid/applied subscription order history;
- legacy applied Stars payment history;
- inactive/blocked sellers;
- sellers that already received a trial.

However, a non-free plan with `plan_expires_at = NULL` did not satisfy the future-expiry branch and could therefore proceed to trial insertion/update. The live `basic` seller with a NULL expiry proves this is not theoretical.

## Design

P2.10B adds a stacked hardening migration after the still-unapplied P2.7 lifecycle migration.

The replacement `dz_activate_seller_trial(...)` now returns:

`EXISTING_ENTITLEMENT_INDEFINITE`

when all of the following are true:

- seller plan is not `free`;
- `plan_expires_at IS NULL`.

This guard executes before:

- `INSERT INTO seller_trial_grants`;
- any `UPDATE sellers` trial mutation.

The existing future-expiry and payment-history guards remain unchanged.

## Legacy normalization policy

P2.10B deliberately performs **no normalization** of current sellers.

It does not:

- convert `vip` to Business/Pro;
- shorten 2126 expiries;
- add an expiry to the indefinite `basic` seller;
- insert payment-history records;
- grant Founding trials to current legacy sellers;
- backfill trial records.

Those are business decisions, not safe technical inference. They require a separate explicit mapping after the external payment review is resolved.

## Security invariants

- trial activation remains `SECURITY INVOKER`;
- `search_path = public, pg_temp` remains fixed;
- execute remains revoked from `public`, `anon`, and `authenticated`;
- only `service_role` receives execute;
- automatic P2.7 trial remains disabled by default;
- current seller rows are not mutated by this Stage;
- existing Stage 17.1 Stars kill switch remains the payment authority boundary;
- no Platega or Starsov provider logic is added or changed.

## Files

This stacked Stage adds only:

- `sql/20260818_stage_p2_10b_trial_entitlement_guard.sql`
- `scripts/stage_p2_10b_subscription_authority_cleanup_regression_check.py`
- `.github/workflows/stage-p2-10b-subscription-authority-cleanup.yml`
- this report

No `bot.py`, `api.py`, frontend, tariff, provider, or live database changes are required.

## Branch / merge strategy

P2.10B is intentionally stacked on top of P2.7 rather than directly on production `main` because it hardens a migration that has not yet been applied.

Required release sequence after the Platega hold is lifted:

1. merge/recompose P2.10B into the P2.7 lifecycle branch;
2. re-audit current `main` and live Supabase;
3. rebase/recompose the consolidated lifecycle Stage on current `main`;
4. review the exact final migration set;
5. apply migrations only after explicit production approval;
6. verify RLS/function grants and entitlement guards;
7. merge/deploy and run live seller trial smoke tests.

## Production hold

**Do not merge to production and do not apply either P2.7 or P2.10B SQL while the Platega bank re-review is pending.**

CI and preview verification are allowed. Current production must remain unchanged.

## Verification

Verified on the stacked branch:

- dedicated P2.10B regression — **SUCCESS**;
- existing P2.7 lifecycle regression — **SUCCESS**;
- existing Stage 17.1 legacy payment kill-switch regression — **SUCCESS**;
- Stage 17.7 Supabase hardening regression — **SUCCESS**;
- canonical Stage 17.3 permanent security gate — **SUCCESS**;
- P2.5A Bank Review Native Support regression — **SUCCESS**;
- Vercel Preview for the latest verified branch SHA — **READY**;
- stacked diff relative to P2.7 — exactly 4 expected new files, with no runtime/frontend/provider changes;
- live Supabase remains unchanged: 5 active sellers, 1 non-free seller with NULL expiry, 0 seller subscription orders, 0 legacy subscription payments;
- P2.7 trial tables and `dz_activate_seller_trial(...)` remain absent from live Supabase, proving no migration was applied.

A diagnostic run of the old standalone `scripts/security_regression_check.py` was intentionally discarded after it requested retired Stage 4/9/12 artifacts. The current canonical `DZ Regression Gate` does not use that obsolete script; its security contract is Stage 17.3. P2.10B therefore verifies the canonical gate rather than reintroducing retired architecture.

The branch is squashed to one commit relative to P2.7 after this report update, followed by one final dedicated verification run on that single-commit SHA.
