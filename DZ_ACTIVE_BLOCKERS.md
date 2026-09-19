# DZ Active Blockers

This file is the canonical list of unresolved DZ launch obligations.

## Operating rule

- Keep only active blockers here.
- Do not reopen a closed Stage without proven regression.
- A blocker is removed only after VERIFY → REGRESSION CHECK → production verification is complete.
- Historical evidence remains in Git history and Stage reports.
- New ideas must be classified separately as REQUIRED, RECOMMENDED, or IDEA so they do not silently expand the active Stage.

## Current blockers before LAUNCH-4

### 1. DZ Visual Brand Asset Regression

**Status:** BLOCKING

**Problem**

Real Telegram iPhone UAT after Brand / Control Plane Closure proved that the cosmetics Home hero image still contains visible `NEVO` lettering inside the image asset itself. Text/runtime branding is already DZ; this is a media-content regression.

**Required closure**

- Replace the affected cosmetics hero image through DZ Control Plane, without deploy.
- Do not mask or crop the old lettering with frontend CSS.
- Verify the replacement in buyer Home and Superadmin Home Control on Telegram iPhone.
- Confirm the banner metadata/content remains otherwise unchanged.

LAUNCH-1 Production Reconciliation and the code/content portion of DZ Brand / Control Plane Closure remain closed. This blocker is limited to the visual media asset.

### 2. SUPERADMIN-2C Home Promo Control

**Status:** BLOCKING

**Problem**

The buyer Home discount block currently derives the real maximum discount from product prices, but its visibility, copy and merchandising thresholds are still frontend-owned. Marketing control therefore still requires code changes instead of the DZ Control Plane.

**Required closure**

- Add server-only `home_promo_settings` authority with RLS/grants that deny browser roles.
- Keep the advertised maximum discount derived from real current product prices; do not allow a manual percentage claim.
- Add Superadmin Home controls for visibility, copy, minimum discount, minimum product count, product limit and optional campaign window.
- Preserve fail-open buyer behavior when promo configuration is temporarily unavailable.
- Verify FastAPI/legacy adapter parity, required audit logging, optimistic version conflicts and Telegram iPhone UAT.
- Remove this blocker only after migration, production runtime verification and regression checks are GREEN.

## Closed stages — reference only

Do not treat these as active work without proven regression:

- LAUNCH-1 — Ozon Fulfillment Bridge / Production Reconciliation
- DZ Brand / Control Plane Closure
- LAUNCH-2 — Returns & Exchange
- LAUNCH-3A1 — foundation absorbed into LAUNCH-3A2
- LAUNCH-3A2 — Current Taxonomy Authority
- LAUNCH-3B — Category Merchandising
- LAUNCH-3C — DZ Icon Authority
- Launch + Adaptive Topbar — live in current production runtime
- SUPERADMIN-2B — Taxonomy Management V2 / Production Runtime Closure

## Next Stage Gate

**LAUNCH-4 — Baymard Commerce Hardening must wait until all blockers above are verified closed.**
