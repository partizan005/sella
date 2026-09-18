# DZ Active Blockers

This file is the canonical list of unresolved DZ launch obligations.

## Operating rule

- Keep only active blockers here.
- Do not reopen a closed Stage without proven regression.
- A blocker is removed only after VERIFY → REGRESSION CHECK → production verification is complete.
- Historical evidence remains in Git history and Stage reports.
- New ideas must be classified separately as REQUIRED, RECOMMENDED, or IDEA so they do not silently expand the active Stage.

## Current blockers before LAUNCH-4

### 1. DZ Brand / Control Plane Closure

**Status:** BLOCKING

**Problem**

Live `home_banners` currently contains old-brand kicker values:
- `Nevo · Одежда`
- `Nevo · Косметика`
- `Nevo · Парфюм`

Current `webapp/js/control-plane-runtime.js` also contains the fallback:
`banner.kicker || 'NEVO'`

A legacy Telegram link `nevo_app_bot` is also present in current superadmin code, but ownership must be verified before changing it.

**Required closure**

- Update banner content through DZ Control Plane without deploy.
- Replace the fallback `NEVO` with `DZ` through a normal code change.
- Verify the current Telegram bot username before changing any legacy link.
- Run regression checks for LAUNCH-2, LAUNCH-3A2, LAUNCH-3B, and LAUNCH-3C.
- Verify production after any required code deployment.

## Closed stages — reference only

Do not treat these as active work without proven regression:

- LAUNCH-1 — Ozon Fulfillment Bridge / Production Reconciliation
- LAUNCH-2 — Returns & Exchange
- LAUNCH-3A1 — foundation absorbed into LAUNCH-3A2
- LAUNCH-3A2 — Current Taxonomy Authority
- LAUNCH-3B — Category Merchandising
- LAUNCH-3C — DZ Icon Authority
- Launch + Adaptive Topbar — live in current production runtime

## Next Stage Gate

**LAUNCH-4 — Baymard Commerce Hardening must not begin until the current blocker above is closed.**
