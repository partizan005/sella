# DZ Active Blockers

This file is the canonical list of unresolved DZ launch obligations.

## Operating rule

- Keep only active blockers here.
- Do not reopen a closed Stage without proven regression.
- A blocker is removed only after VERIFY → REGRESSION CHECK → production verification is complete.
- Historical evidence remains in Git history and Stage reports.
- New ideas must be classified separately as REQUIRED, RECOMMENDED, or IDEA so they do not silently expand the active Stage.

## Current blockers before LAUNCH-4

### 1. LAUNCH-1 Production Reconciliation / Closure

**Status:** BLOCKING

**Problem**

LAUNCH-1 Ozon Fulfillment Bridge was implemented on `stage/launch1-ozon-fulfillment-bridge` at `83b073d627b67757d6519865be6774be34c40003`, but the current `main` at `79bfb857cae93dc86debb38f0a4cb9f3303585dd` no longer contains the seller-side Ozon bridge runtime/CSS, LAUNCH-1 migration file, or LAUNCH-1 unit test.

Live Supabase still contains the LAUNCH-1 database authority:
- `public.shipments`
- `public.dz_sync_ozon_outbound_shipment()`
- trigger `dz_orders_sync_ozon_outbound_shipment`
- RLS enabled
- deny-all policy for public roles
- service-role authority

This creates repository/runtime ↔ live database parity debt.

**Required closure**

- Restore the Ozon seller bridge into the current seller architecture rather than copying old runtime blindly.
- Restore the LAUNCH-1 migration and test to repository history/current tree so the repository describes the live schema dependency.
- Do not apply another LAUNCH-1 migration to live Supabase before exact schema comparison.
- Verify compatibility with LAUNCH-2 Returns & Exchange, because LAUNCH-2 also uses `public.shipments`.
- Verify Ozon seller Orders UX in Chromium and iPhone WebKit.
- Verify production after deployment.
- Close only after the current repo, runtime, and live DB agree.

### 2. DZ Brand / Control Plane Closure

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

- LAUNCH-2 — Returns & Exchange
- LAUNCH-3A1 — foundation absorbed into LAUNCH-3A2
- LAUNCH-3A2 — Current Taxonomy Authority
- LAUNCH-3B — Category Merchandising
- LAUNCH-3C — DZ Icon Authority
- Launch + Adaptive Topbar — live in current production runtime

## Next Stage Gate

**LAUNCH-4 — Baymard Commerce Hardening must not begin until both blockers above are closed.**
