# Stage P2.10D — Release Composition

Status: **RELEASE-CANDIDATE ASSEMBLED · VERIFICATION PENDING · PRODUCTION HOLD**

Date: 2026-08-18

## Objective

Compose the reviewed post-P2.5A work into one release candidate so DZ can use one future merge and one production deployment after the Platega bank re-review, rather than exposing production to several intermediate Stage states.

## Production baseline

Read-only verification before assembly confirmed:

- GitHub `main`: `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`;
- Vercel production: READY on the same SHA;
- live Supabase does not contain `seller_trial_settings`;
- live Supabase does not contain `seller_trial_grants`;
- live Supabase does not contain `dz_activate_seller_trial(bigint,text,timestamptz)`.

No live schema or seller data was changed while assembling this candidate.

## Production recovery incident during assembly

Three intermediate P2.10D file writes were accidentally sent to `main` because the GitHub file-write branch argument was incorrect. The affected commits added only:

- the draft P2.10D report;
- the new P2.9A-composed buyer checkout JavaScript file;
- its CSS file.

They did **not** modify the production `frontend-composition.js`, API, bot runtime, tariffs, payment routes or Supabase, so the newly added JS/CSS assets were not loaded by the bank-reviewed application runtime.

The accidental chain was proven to be exactly:

`ad5ea9d… -> a6eb8068… -> d4351134… -> 81e3b0d3…`

with no unrelated commit in between. Recovery then restored the exact P2.5A tree (`56f4d762a57d3b2e055ed1ae0ee8f34cad25b245`) and produced auditable recovery commit:

`c0c669b589cfa303d2d5b47ed8b81d47e8f99572`

Vercel production deployment `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6` is READY on that recovery commit. Its deployed repository tree is byte-equivalent to P2.5A. The release candidate is re-parented to this recovery baseline before final verification.

## Reviewed source Stages

The candidate composes:

- P2.7 / PR #59 — Seller Subscription Lifecycle, source `91a5c7c74b091f54c1f6dc05a8ebe649216c6661`;
- P2.8A / PR #60 — First Seller Launch UX, source `8906980719d8040c2cbda5690bd37faa7451a42c`;
- P2.9A / PR #61 — Buyer Checkout & Order Handoff, source `e87dfe02e4e52f6122639a678fdaba9b185ebacf`;
- P2.10A / PR #62 — Seller & Order Identity Integrity, source `39cea85109a5d0eef7a192fa648c5df5e77fa35b`;
- P2.10B / PR #63 — Subscription Authority Cleanup, source `ca48566018b8c9f8fd27fb6a687242f767e24599`;
- P2.10C / PR #64 — Control Plane Security & Audit Cleanup, source `e13d85b0876c427f357e155f2aa77e55fdf3f39c`.

## Composition decisions

### P2.7 + P2.10B — one subscription/trial layer

The two pending migrations are intentionally ordered:

1. `sql/20260818_stage_p2_7_seller_trial_lifecycle.sql`;
2. `sql/20260818_stage_p2_10b_trial_entitlement_guard.sql`.

P2.7 automatic trials remain disabled by default. P2.10B immediately hardens the resulting trial RPC against indefinite/manual non-free entitlements with `EXISTING_ENTITLEMENT_INDEFINITE` before any grant insert or seller mutation.

### P2.8A — UI-only seller onboarding

The zero-product onboarding/checklist is carried forward without new data authority, API mutations, payment behavior, or direct browser Supabase access.

### P2.9A — recomposed buyer checkout only

The candidate preserves:

- payment presentation value `ask_seller`;
- `Согласовать с продавцом`;
- `Сумма заказа`;
- explicit copy that DZ does not accept payment for seller goods;
- delivery fallback when pickup is unavailable.

The temporary P2.9A catalog/raw `seller_telegram_id` contact fallback is deliberately excluded. Its original Stage report remains historical evidence, but its contact design is superseded by P2.10A.

### P2.10A — sole seller contact/identity authority

Buyer-facing seller contact uses opaque signed tokens and trusted backend/bot resolution. Buyer/order ownership is proven server-side for order-scoped contact. Seller hard-delete compatibility is converted to archive.

### P2.10C — canonical Control Plane and audit lifecycle

Legacy bot moderation commands are intercepted before old direct-mutation handlers. The embedded Control Plane remains the canonical moderation path. Missing terminal audit outcomes are closed with sanitized `failure / AUDIT_TERMINAL_OUTCOME_MISSING`. The misleading seller `Финансы / Баланс и выплаты` placeholder is removed from the composed marketplace UI.

## Canonical owner files

Collision hotspots were composed explicitly instead of using last-writer-wins:

- `bot/api_server.py`;
- `bot/dz_bot_entrypoint.py`;
- `webapp/js/frontend-composition.js`.

### API bootstrap

The final candidate installs request-scoped audit integrity before trusted route registration, then registers the existing Control Plane, P2.7 trial Control Plane, seller workspace/webhook, P2.10A identity boundary and readiness routes. The legacy subscription checkout route remains fail-closed.

### Bot bootstrap

Before polling, the final candidate installs seller identity routing, P2.10C legacy-moderation interception and the existing Stage 17.1 payment-readiness/Stars kill switch.

### Frontend composition

Stage 17.6 remains the canonical composition owner with `BUILD = 17.6.0`. P2.10D has a separate `P2.10D.0` release-composition marker. Trial, first-launch, buyer-checkout, identity and Control Plane integrity assets are loaded exactly once and remain page-scoped.

## CI strategy

Several original isolated Stage regressions contain strict `diff vs origin/main` scope checks. Those checks are correct for their original PRs but would report false failures on a unified candidate containing multiple legitimate Stages.

P2.10D therefore adds a composition-aware permanent gate that verifies the final cross-Stage invariants directly. Composition-safe functional and permanent gates are also run:

- P2.7 lifecycle;
- P2.10B entitlement guard;
- Stage 17.1 payment kill switch;
- Stage 17.6 frontend composition;
- Stage 17.7 Supabase hardening;
- Stage 17.3 permanent security gate;
- P2.5A bank-review regression.

The release candidate does not depend on sequential production PR merges.

## Required production sequence after Platega approval

1. fresh read-only audit of current `main`, live Supabase and Vercel production;
2. if `main` moved, recompose this candidate instead of blindly merging it;
3. review the exact two pending SQL migrations;
4. apply P2.7 migration with automatic trial still disabled;
5. immediately apply P2.10B entitlement hardening;
6. verify tables, RLS, grants, RPC, trigger and default disabled setting;
7. merge the single P2.10D release-candidate PR and deploy code once;
8. verify `/health/live`, `/health/ready`, Telegram session/auth boundaries and Control Plane;
9. enable automatic trial only through the trusted Control Plane when explicitly ready;
10. execute Telegram smoke for fresh seller first-product/trial, buyer checkout/contact, seller moderation/archive and audit terminal outcomes;
11. run final regression and close the release Stage.

## Production hold

**Do not merge to `main`, do not promote the Vercel preview, and do not apply live SQL/DDL while Platega bank re-review is pending.**

GitHub CI and Vercel Preview are allowed. Production content must remain byte-equivalent to the bank-reviewed P2.5A baseline until the hold is lifted.

## Verification

Pending on the final candidate branch:

- P2.10D release-composition gate;
- P2.7/P2.10B lifecycle guards;
- Stage 17.1 / 17.6 / 17.7 / 17.3 permanent regressions;
- P2.5A bank-review regression;
- Vercel Preview READY;
- final changed-file and SQL-set inspection;
- confirmation that live Supabase is unchanged;
- confirmation that current `main` and Vercel production are on the P2.5A-equivalent recovery baseline `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`;
- squash to one release-candidate commit over that recovery baseline, followed by one final CI run.
