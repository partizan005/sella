# Stage P2.8B — Seller Approval → First Product Handoff

Status: **VERIFIED ON STACKED ISOLATED BRANCH · PRODUCTION HOLD**

Date: 2026-08-18

## Objective

Close the onboarding gap intentionally left by P2.8A: after a zero-product seller is approved through the canonical DZ Control Plane, the seller receives a Telegram-native direct action into the existing authenticated first-product editor.

P2.8B does not add seller authority, moderation authority, payment behavior, schema changes, or direct browser database access.

## Read-only audit basis

Audit started from the verified P2.10D release candidate.

Confirmed before implementation:

- production `main` is recovery commit `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`, byte-equivalent to the bank-reviewed P2.5A tree;
- P2.10D remains Draft PR #65 on `stage-p2-10d-release-composition`;
- verified P2.10D base head is `0b7063cd16a06b655d9d724eb4bffde207d0392c`;
- live Supabase has 5 active sellers, 0 archived sellers, 16 products and 18 orders;
- `seller_trial_settings`, `seller_trial_grants` and `dz_activate_seller_trial(...)` are absent from live Supabase;
- exactly three historical `requested` audit events still have no matching terminal `success`/`failure`;
- P2.8A already owns the zero-product seller checklist and reuses the authenticated `openProductForm()` editor;
- the current approval notification still uses the legacy `/notify-seller` presentation and does not offer a direct first-product action;
- P2.10C already closed the duplicate legacy bot moderation mutation authority, so P2.8B must not repeat moderation consolidation.

## Design

### Canonical moderation remains unchanged

Seller state continues to change only through:

`superadmin → /seller-action → trusted backend → Supabase`

P2.8B does not add or replace this mutation path.

### Approval notification handoff

A request middleware intercepts only:

`POST /notify-seller` with `type=approved`

and handles the new first-product presentation only when all of these conditions hold:

1. Telegram `initData` validates;
2. caller is the configured platform superadmin;
3. target Telegram ID is syntactically valid;
4. target seller exists and is currently active;
5. the seller has zero products.

Existing sellers that already have a product fall through to the established notification handler. This avoids showing a misleading first-product CTA during unblock/maintenance flows.

The zero-product seller receives two Telegram Web App actions:

- `Добавить первый товар`;
- `Открыть магазин`.

No seller ID, admin ID, Telegram ID, token, secret, or privilege is placed in either URL.

### Navigation intent

The first action opens:

`https://sella-chi.vercel.app/admin.html?action=first-product`

`action=first-product` is navigation intent only.

The P2.8A seller-admin runtime waits for the existing authenticated seller state. For an active seller with zero products it opens the Products tab and reuses the existing `openProductForm()` editor. If the link is reused after products already exist, it opens the Products tab without opening a fresh product form.

The action query parameter is removed with `history.replaceState` after consumption.

All product writes remain behind the existing Telegram-authenticated backend seller-ownership boundary.

## Security boundaries

- browser receives no seller/admin authority from the query string;
- no direct Supabase/browser client is added;
- no new mutation endpoint is added;
- `/seller-action` remains the sole moderation mutation authority;
- the notification layer performs only seller/product eligibility reads;
- no service-role or secret credential is embedded in frontend or navigation URLs;
- Telegram IDs are not added to new error/diagnostic log lines;
- no SQL/DDL, RLS, policy, function, trigger, Storage, tariff, Platega, Starsov, or Telegram Stars change is part of P2.8B.

## Files

P2.8B changes exactly seven files relative to P2.10D:

- `.github/workflows/stage-p2-8b-seller-approval-handoff.yml`;
- `STAGE_P2_8B_SELLER_APPROVAL_HANDOFF_REPORT.md`;
- `bot/api_server.py`;
- `bot/seller_approval_handoff.py`;
- `scripts/stage_p2_8b_seller_approval_handoff_regression_check.py`;
- `webapp/js/dz-first-seller-launch.js`;
- `webapp/js/frontend-composition.js`.

No SQL file is changed or added.

## Verification

### Local/static

Passed before branch publication:

- Python syntax for `bot/api_server.py` and `bot/seller_approval_handoff.py`;
- JavaScript syntax for `dz-first-seller-launch.js` and `frontend-composition.js`;
- focused P2.8B static regression.

### GitHub CI

On the P2.8B implementation tree, all dedicated workflow steps passed:

- Python syntax;
- JavaScript syntax;
- P2.8B seller approval handoff regression;
- P2.10D release composition regression;
- Stage 17.6 frontend composition regression;
- P2.5A bank-review regression.

The independent P2.10D Release Composition workflow also completed successfully on the same implementation tree.

### Vercel Preview

Preview deployment `dpl_CdHLi81aCtL2W3mawmczNbWPfz9W` is `READY` for the P2.8B implementation tree and has `target=null`.

The Preview body is protected by Vercel Authentication. An unauthenticated HTTP-body smoke therefore cannot be claimed as runtime proof. Exact source, syntax, CI and deployment metadata are verified; the real Telegram Web App button behavior remains part of the authenticated post-hold smoke test.

### Live Supabase read-only regression check

After implementation/Preview creation, live Supabase still reports:

- active sellers: 5;
- archived sellers: 0;
- products: 16;
- orders: 18;
- `seller_trial_settings`: absent;
- `seller_trial_grants`: absent;
- `dz_activate_seller_trial(...)`: absent;
- unresolved historical requested audit events: 3.

No live database mutation occurred during P2.8B.

### Production regression check

Vercel production remains `READY` on recovery deployment `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6`, commit `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`.

P2.8B Preview is not production and was not promoted.

## Risk closure

Closed by this Stage:

- approved zero-product seller no longer needs to infer the first-product path from plain notification text;
- navigation intent cannot grant seller identity or write permission;
- stale/reused first-product links do not automatically create another product form after a product exists;
- existing moderation authority is not duplicated;
- existing seller notification behavior is preserved for sellers that already have products;
- production/database bank-review hold remains intact.

## Remaining verification after hold

A real authenticated Telegram smoke is intentionally deferred until the release hold is lifted:

1. approve a fresh zero-product seller through the Control Plane;
2. verify the seller receives the Telegram-native `Добавить первый товар` action;
3. open it and confirm the authenticated seller admin opens directly on the new-product form;
4. publish the first product and verify it appears in the seller storefront;
5. reuse the same action and confirm it opens Products without creating another draft;
6. verify a seller with existing products keeps the established notification behavior.

## Production hold

P2.8B is stacked on the P2.10D release candidate, not on production `main`.

**Do not merge P2.8B/P2.10D to `main`, do not promote a Preview, and do not apply live SQL/DDL while the Platega bank re-review hold remains active.**

The future production release must still follow the controlled P2.10D release sequence, with P2.8B included in the recomposed release candidate before production rollout.
