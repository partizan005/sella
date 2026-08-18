# Stage P2.10C — Control Plane Security & Audit Cleanup

Status: **VERIFIED ON STACKED ISOLATED BRANCH · PRODUCTION HOLD**

## Objective

Harden the already-embedded DZ Control Plane without creating another admin interface and without changing bank-visible production while Platega re-review is pending.

## Read-only audit basis

The current embedded superadmin flow is already the correct authority path:

- `superadmin.html` sends seller mutations to `POST /seller-action`;
- the backend verifies Telegram `initData`;
- the backend requires the platform superadmin Telegram ID;
- `audit_logs` has RLS enabled and no public policies;
- Control Plane mutations use trusted backend access rather than direct browser Supabase writes.

Three residual issues were proven.

### 1. Duplicate legacy moderation authority

`bot.py` still contains `/approve_<telegram_id>` and `/reject_<telegram_id>` handlers that directly mutate Supabase. The reject path hard-deletes the seller. This duplicates the embedded Control Plane and can bypass its canonical requested/terminal audit lifecycle.

P2.10C keeps the historical handlers in place for compatibility but installs an aiogram **outer middleware before polling**. The middleware consumes those commands before the legacy handlers run and directs the platform owner to the embedded DZ Control Plane. It performs no Supabase mutation itself.

### 2. Requested audit records can be left without a terminal outcome

The canonical `record_audit_event()` flow is append-only and privacy-safe, but individual handlers can return or catch an exception after `outcome=requested` without appending `success` or `failure`.

Live read-only inspection on 2026-08-18 found exactly three unresolved requested records:

- two `product.update` events for product `43`;
- one `order.status_change` event for order `NV-5947F8371A`.

P2.10C installs a request-scoped wrapper around the existing audit function. A successfully written `requested` record is tracked only by sanitized audit routing fields. If the handler exits without a matching terminal outcome, aiohttp middleware appends:

`failure / AUDIT_TERMINAL_OUTCOME_MISSING`

with only HTTP status and exception type when applicable.

The guard does **not** retain request bodies, phone numbers, emails, tokens, raw IPs, or arbitrary mutation metadata.

Existing audit rows are immutable and are not rewritten/backfilled by this Stage.

### 3. Misleading seller-finance placeholder

The marketplace seller section still contains a legacy placeholder:

- `Финансы`
- `Баланс и выплаты`

DZ does not custody buyer payments for seller goods and does not maintain a seller payout balance. The placeholder therefore conflicts with the storefront boundary and duplicates the existing Analytics section.

P2.10C removes that one legacy card from the composed marketplace UI. No replacement finance/payout screen is created. Sales/order analytics remain available.

## Architecture

### Canonical moderation

`embedded superadmin → /seller-action → trusted backend → Supabase`

Legacy bot moderation commands become non-mutating compatibility redirects.

### Audit lifecycle

`requested → explicit success/failure`

If explicit terminal outcome is missing while the audit store is available:

`requested → synthetic failure(AUDIT_TERMINAL_OUTCOME_MISSING)`

The existing `nevo_append_audit_log` RPC remains the persistence authority.

### Storefront boundary

Seller analytics describe order/sales activity. DZ does not present a wallet, seller balance, payout account, escrow balance, or buyer-goods settlement surface.

## Files

P2.10C changes these stacked files relative to P2.10A:

- `bot/audit_integrity.py`
- `bot/dz_control_plane_integrity.py`
- `bot/dz_bot_entrypoint.py`
- `bot/api_server.py`
- `webapp/js/dz-control-plane-integrity.js`
- `webapp/js/frontend-composition.js`
- `scripts/stage_p2_10c_control_plane_audit_integrity_regression_check.py`
- `scripts/stage_p2_10a_seller_order_identity_integrity_regression_check.py`
- `.github/workflows/stage-p2-10c-control-plane-audit-integrity.yml`
- this report

The P2.10A regression script change is CI-only: its strict original scope remains unchanged for normal PRs to `main`; it permits the exact P2.10C stacked file set only when `GITHUB_BASE_REF=stage-p2-10a-seller-order-identity-integrity`.

No SQL/DDL, Platega, Starsov, tariff, subscription, or live seller-data changes are part of this Stage.

## Branch strategy

P2.10C is intentionally stacked on:

`stage-p2-10a-seller-order-identity-integrity`

because both Stages modify API/bootstrap and frontend composition boundaries. This prevents avoidable parallel conflicts while production remains frozen.

Required post-hold release work:

1. re-audit current `main` and live Supabase;
2. recompose P2.10A + P2.10C on current `main`;
3. keep P2.9A checkout-copy fixes but drop its temporary raw seller-ID contact fallback;
4. run the full DZ regression suite;
5. deploy only after explicit production approval;
6. run live Telegram smoke for moderation, contact routing, seller UI, and audit terminal outcomes.

## Production hold

**Do not merge/deploy P2.10C while Platega bank re-review is pending.**

Live Supabase remains unchanged. Existing unresolved audit records remain as historical evidence; this Stage prevents new request-scoped gaps after deployment rather than mutating immutable history.

## Verification

Verified on the stacked branch before final squash:

- Python syntax: PASS;
- JavaScript syntax: PASS;
- P2.10C runtime/static regression: PASS;
- P2.10A identity compatibility regression: PASS;
- P2.10A PR gate with stacked exact-scope allowance: PASS;
- Stage 17.6 composition regression: PASS;
- Stage 17.7 Supabase hardening regression: PASS;
- Stage 17.3 permanent security gate: PASS;
- P2.5A bank-review regression: PASS;
- Vercel Preview for branch head: READY;
- live Supabase after branch work: 5 active sellers, 0 archived sellers, 16 products, 18 orders;
- `audit_logs`: RLS enabled, zero public policies;
- unresolved historical requested audit records remain exactly 3 (2 product updates, 1 order status change);
- production `main` remains `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`.

After squash, the same dedicated and inherited PR gates must pass again on the final single-commit SHA before the Stage is considered ready for later recomposition.
