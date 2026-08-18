# Stage P2.10D — Release Composition

Status: **RELEASE CANDIDATE VERIFIED · PRODUCTION HOLD**

Date: 2026-08-18

## Objective

Compose the reviewed post-P2.5A work into one release candidate so DZ can use one future merge and one production deployment after the Platega bank re-review, rather than exposing production to several intermediate Stage states.

## Production baseline and recovery

The original bank-reviewed baseline was `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c` with tree `56f4d762a57d3b2e055ed1ae0ee8f34cad25b245`.

During P2.10D assembly, three intermediate file writes accidentally reached `main` because the GitHub file-write branch argument was incorrect. The affected commits added only:

- the draft P2.10D report;
- the new buyer-checkout JavaScript asset;
- its CSS asset.

They did not modify production `frontend-composition.js`, API, bot runtime, tariffs, payment routes or Supabase, so the new JS/CSS assets were not loaded by the bank-reviewed application runtime.

The accidental chain was proven to be exactly:

`ad5ea9d… -> a6eb8068… -> d4351134… -> 81e3b0d3…`

with no unrelated commit in between. Recovery commit:

`c0c669b589cfa303d2d5b47ed8b81d47e8f99572`

restored the exact original P2.5A tree. Vercel production deployment `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6` is READY on that recovery commit. Production content is therefore byte-equivalent to the bank-reviewed P2.5A baseline.

No live Supabase mutation occurred during P2.10D.

## Reviewed source Stages

The release candidate composes:

- P2.7 / PR #59 — Seller Subscription Lifecycle, source `91a5c7c74b091f54c1f6dc05a8ebe649216c6661`;
- P2.8A / PR #60 — First Seller Launch UX, source `8906980719d8040c2cbda5690bd37faa7451a42c`;
- P2.9A / PR #61 — Buyer Checkout & Order Handoff, source `e87dfe02e4e52f6122639a678fdaba9b185ebacf`;
- P2.10A / PR #62 — Seller & Order Identity Integrity, source `39cea85109a5d0eef7a192fa648c5df5e77fa35b`;
- P2.10B / PR #63 — Subscription Authority Cleanup, source `ca48566018b8c9f8fd27fb6a687242f767e24599`;
- P2.10C / PR #64 — Control Plane Security & Audit Cleanup, source `e13d85b0876c427f357e155f2aa77e55fdf3f39c`.

## Composition decisions

### Subscription lifecycle

P2.7 and P2.10B form one ordered database layer. The required future live migration order is:

1. `sql/20260818_stage_p2_7_seller_trial_lifecycle.sql`;
2. `sql/20260818_stage_p2_10b_trial_entitlement_guard.sql`.

Automatic trial remains disabled by default. P2.10B protects indefinite/manual non-free entitlements with `EXISTING_ENTITLEMENT_INDEFINITE` before grant insert or seller mutation.

### First seller launch

P2.8A remains a UI-only onboarding layer. It introduces no direct network/database authority.

### Buyer checkout

P2.9A is intentionally recomposed. The candidate keeps:

- `ask_seller` payment presentation;
- `Согласовать с продавцом`;
- `Сумма заказа`;
- explicit copy that DZ does not accept payment for seller goods;
- delivery fallback when pickup is unavailable.

The temporary raw `seller_telegram_id`/catalog contact fallback is excluded. P2.10A is the sole buyer-to-seller contact authority.

### Seller identity/contact

P2.10A uses opaque signed seller contact tokens and trusted backend/bot resolution. Order-scoped contact proves buyer/order ownership server-side. Legacy seller hard-delete becomes archive.

### Control Plane and audit

P2.10C intercepts legacy moderation commands before old direct-mutation handlers, preserves the embedded Control Plane as canonical authority, closes missing request terminal outcomes with sanitized `failure / AUDIT_TERMINAL_OUTCOME_MISSING`, and removes the misleading `Финансы / Баланс и выплаты` seller placeholder.

## Canonical owner files

Collision hotspots were explicitly composed instead of last-writer-wins:

- `bot/api_server.py`;
- `bot/dz_bot_entrypoint.py`;
- `webapp/js/frontend-composition.js`.

The API installs audit integrity before trusted routes receive audit authority, then composes Control Plane, trial lifecycle, seller workspace/webhook, seller identity and readiness routes. Legacy subscription checkout remains fail-closed.

The bot installs seller identity routing, legacy-moderation interception and payment readiness before polling.

Stage 17.6 remains the frontend composition owner with `BUILD = 17.6.0`; P2.10D uses a separate `P2.10D.0` marker. New feature loaders are page-scoped and composed once.

## Verification

The release-candidate code tree was verified on single-commit head `db83d804aeafd28fd61dc35733e40489bd2b321d` over recovery `main`.

All checks passed:

- Python syntax;
- JavaScript syntax;
- P2.10D release composition;
- P2.7 lifecycle contract;
- P2.10B entitlement contract;
- Stage 17.1 payment kill switch;
- Stage 17.6 frontend composition;
- Stage 17.7 Supabase hardening;
- Stage 17.3 permanent security gate;
- P2.5A bank-review regression;
- full DZ Regression Gate.

Vercel Preview `dpl_ANz8jVXgBuxGYu88EQgLvWY4XTZZ` is READY for `db83d804...` and has `target=null`; it is not production.

Final diff inspection found exactly two new SQL files, the P2.7 lifecycle migration and the P2.10B entitlement hardening migration. No provider-launch or unrelated SQL is included.

Final live Supabase read-only verification before report finalization:

- `seller_trial_settings`: absent;
- `seller_trial_grants`: absent;
- `dz_activate_seller_trial(...)`: absent;
- active sellers: 5;
- archived sellers: 0;
- products: 16;
- orders: 18;
- unresolved historical `requested` audit records: 3.

Therefore the release-candidate verification did not mutate live schema or seller/order data.

This report-only finalization is followed by one final squash onto recovery `main` and a repeated CI/Preview verification. Handoff is valid only if that final single-commit head remains fully green.

## Required production sequence after Platega approval

1. fresh read-only audit of current `main`, live Supabase and Vercel production;
2. if `main` moved or production content changed, recompose rather than blindly merge;
3. review the exact two pending migrations;
4. apply P2.7 migration with automatic trial still disabled;
5. immediately apply P2.10B entitlement hardening;
6. verify tables, RLS, grants, RPC, trigger and disabled default;
7. merge the single P2.10D release-candidate PR and deploy code once;
8. verify `/health/live`, `/health/ready`, Telegram auth boundaries and Control Plane;
9. enable automatic trial only through trusted Control Plane when explicitly ready;
10. execute Telegram smoke for first product/trial, buyer checkout/contact, seller moderation/archive and audit terminal outcomes;
11. run final regression and close the staged release.

## Production hold

**Do not merge to `main`, do not promote the Preview, and do not apply live SQL/DDL while Platega bank re-review is pending.**

Production content must remain byte-equivalent to the bank-reviewed P2.5A baseline until the hold is lifted.
