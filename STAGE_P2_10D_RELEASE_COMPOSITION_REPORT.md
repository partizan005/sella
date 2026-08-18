# Stage P2.10D — Release Composition

Status: **RELEASE-CANDIDATE ASSEMBLY · PRODUCTION HOLD**

Date: 2026-08-18

## Objective

Compose the already-audited post-P2.5A work into one production candidate without sequential production merges and without changing live Supabase while the Platega bank re-review is pending.

Production baseline at audit start:

- `main`: `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`;
- Vercel production: READY on the same SHA;
- P2.7 trial tables and `dz_activate_seller_trial(...)` are absent from live Supabase.

## Source stages

The candidate composes these reviewed branches/PRs:

- P2.7 / PR #59 — Seller Subscription Lifecycle, source `91a5c7c74b091f54c1f6dc05a8ebe649216c6661`;
- P2.8A / PR #60 — First Seller Launch UX, source `8906980719d8040c2cbda5690bd37faa7451a42c`;
- P2.9A / PR #61 — Buyer Checkout & Order Handoff, source `e87dfe02e4e52f6122639a678fdaba9b185ebacf`;
- P2.10A / PR #62 — Seller & Order Identity Integrity, source `39cea85109a5d0eef7a192fa648c5df5e77fa35b`;
- P2.10B / PR #63 — Subscription Authority Cleanup, source `ca48566018b8c9f8fd27fb6a687242f767e24599`;
- P2.10C / PR #64 — Control Plane Security & Audit Cleanup, source `e13d85b0876c427f357e155f2aa77e55fdf3f39c`.

## Composition decisions

### Subscription lifecycle

P2.7 and P2.10B are one ordered database layer. The production migration order after approval is mandatory:

1. `20260818_stage_p2_7_seller_trial_lifecycle.sql`;
2. `20260818_stage_p2_10b_trial_entitlement_guard.sql`.

Automatic trial remains disabled by default. P2.10B preserves indefinite/manual non-free entitlements with `EXISTING_ENTITLEMENT_INDEFINITE`.

### First seller launch

P2.8A is carried as UI-only onboarding. It does not gain data authority, new endpoints, or direct Supabase access.

### Buyer checkout

P2.9A is intentionally recomposed rather than copied verbatim. The candidate keeps:

- `ask_seller` payment presentation;
- `Согласовать с продавцом`;
- `Сумма заказа`;
- explicit copy that DZ does not accept payment for seller goods;
- automatic delivery fallback when pickup is unavailable.

The temporary P2.9A catalog/raw `seller_telegram_id` contact fallback is **not** carried forward. Its source report is retained as historical Stage evidence, but P2.10A supersedes that contact design.

### Seller identity/contact

P2.10A is the sole buyer-to-seller contact authority: buyer-facing payloads use opaque signed contact tokens and trusted server/bot resolution. Legacy destructive seller delete becomes archive.

### Control Plane / audit

P2.10C retires legacy bot moderation as a mutation path, preserves the embedded Control Plane as canonical authority, closes missing terminal audit outcomes, and removes the misleading seller `Финансы / Баланс и выплаты` placeholder.

## Canonical owner files

Three collision hotspots are manually composed instead of using last-writer-wins:

- `bot/api_server.py`;
- `bot/dz_bot_entrypoint.py`;
- `webapp/js/frontend-composition.js`.

The API bootstrap installs audit integrity before trusted route modules receive the audit function and registers P2.7 trial routes plus P2.10A identity routes.

The bot bootstrap installs seller identity routing, Control Plane legacy-moderation guard, and payment readiness before polling.

Frontend composition owns all feature loaders exactly once with page-specific scope.

## CI strategy

Stage-specific PR workflows are not chained into production. Several old Stage gates include strict `diff vs origin/main` scope assertions that are correct for their original isolated PRs but would produce false failures on a unified candidate.

P2.10D therefore adds one composition-aware gate that verifies the final invariants directly. Functional P2.7/P2.10B and permanent security gates are also run where they are composition-safe.

## Production release order after Platega approval

1. fresh read-only audit of `main`, live Supabase and production deployment;
2. confirm this candidate is still based on the correct production lineage or recompose if `main` moved;
3. review the exact two pending migrations;
4. apply P2.7 migration with auto-trial disabled;
5. apply P2.10B entitlement hardening immediately after it;
6. verify tables, RLS, grants, RPC and trigger;
7. merge the single release-candidate PR and deploy code once;
8. verify `/health/live`, `/health/ready`, Control Plane and Telegram sessions;
9. enable trial only through trusted Control Plane when explicitly ready;
10. execute Telegram smoke for fresh seller first product/trial, buyer checkout/contact, seller archive/moderation and audit terminal outcomes;
11. run regression check and close the staged release.

## Production hold

**No merge to `main`, no production deployment, and no live SQL/DDL while Platega bank re-review remains pending.**

This candidate is allowed to use GitHub CI and Vercel Preview only.
