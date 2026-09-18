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

### 2. SUPERADMIN-2B Production Runtime Closure

**Status:** BLOCKING

**Problem**

SUPERADMIN-2B Taxonomy Management V2 code is merged to `main` at `9e80538b02b7e324b8ae22e0c2be675d4975157a` and the Supabase migration is live, but production runtime closure is not yet complete:

- Vercel created a READY production deployment for the exact main SHA, but the canonical alias `sella-chi.vercel.app` is still pinned to the previous deployment `3ae06cf3d6f14353e51f82dcc8161a1e1ab79ec0`.
- Timeweb/FastAPI production deployment for the new taxonomy routes has not yet been independently verified.
- Telegram iPhone buyer/seller/superadmin UAT has not yet been run against the final production runtime.

**Required closure**

- Move/verify the canonical Vercel alias on the READY deployment for `9e80538b...`.
- Verify Timeweb backend runs the same main code and that `/public/categories`, `/seller/taxonomy`, category/subcategory control routes and product taxonomy validation are live.
- Verify buyer-visible taxonomy matches inventory authority: clothes/shoes/perfume visible; zero-stock beauty/accessories hidden in the current data state.
- Run Telegram iPhone UAT for Superadmin category/subcategory management, Seller product taxonomy selection and buyer dynamic category navigation.
- Remove this blocker only after production verification and regression checks are GREEN.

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

## Next Stage Gate

**LAUNCH-4 — Baymard Commerce Hardening must wait until all blockers above are verified closed.**
