# DZ Project State Registry

_Last updated: 2026-09-15_

This file is the canonical handoff for DZ Telegram Marketplace project state.
It does not replace live verification. For any new Stage, re-check GitHub `main`, live Supabase, and production before changing code.

## Source-of-truth order

1. GitHub `main` and exact production candidate/commit.
2. Live Supabase schema, migrations, RLS, policies, functions, storage and data contracts.
3. Production Timeweb/Vercel deployment state and logs.
4. Production error telemetry when available.
5. Historical branches, PRs, local reports and chat notes.

**Rule:** an open PR or an old Stage branch is not a TODO item. Historical work is reference material until current `main` proves that the capability is still missing.

## Production baseline

- Repository: `partizan005/sella`
- Production branch: `main`
- Production SHA at this reconciliation point: `6c02c57be57d15106677ea5218d2cd888348647c`
- Commit: `fix(launch2): guard removed source SKU restock`
- Timeweb backend: `Docker DZ`, source `main`, auto-builds latest commit.
- Production API: `https://nevo-api.twc1.net`
- FastAPI canonical/native route target verified during LAUNCH-2 rollout: `51/51`.
- Vercel status for the production SHA: successful.
- GitHub Actions: currently unavailable/exhausted and **must not be used as a release gate**. A workflow with no executed steps is infrastructure evidence, not test evidence.
- DZ Preview / preview branches are not production authority.

## Live Supabase baseline

Project ref: `afuqlhopqxuxiyrmckwo`.

Relevant migration head at this reconciliation point:

- `20260915154648 launch2_source_variant_readiness`
- `20260915150230 launch2_return_lifecycle_notifications`
- `20260915080000 launch2_returns_exchange`
- `20260910092843 ui18c_store_merchandising`
- `20260902082946 stage_product_color_media`

Never replay an old migration only because a historical branch contains it. Audit live objects and migration ledger first.

## Stage status

### CLOSED — LAUNCH-1 Ozon Fulfillment Bridge

Production/live authority exists for shipments and Ozon outbound synchronization. Historical LAUNCH-1 migration state has known ledger history, so old SQL must never be replayed blindly.

### CLOSED / GREEN — LAUNCH-2 Returns & Exchange

Production UAT completed for both paths:

- Return: create → approve → handover → seller received → refund marked → buyer confirmed → `completed`.
- Exchange: create → reserve target SKU → approve → handover → seller received → exchange preparing → exchange handed over → buyer confirmed → `completed`.

Verified production behavior includes:

- server-side buyer/seller authority;
- quantity/idempotency protection;
- exchange target reservation and fulfillment without double decrement;
- explicit restock/non-sellable disposition;
- rich Telegram notifications carrying committed request data;
- buyer/seller lifecycle notifications;
- duplicate-return UX guard plus backend authority;
- removed source-SKU readiness guard;
- seller Returns tab single-owner rendering and iPhone polish.

Do not reopen LAUNCH-2 unless a reproducible regression is found.

### CURRENT — Project Reconciliation Audit

Goal: stop treating historical branches/PRs as implicit roadmap and establish a stable handoff before LAUNCH-3.

### NEXT — LAUNCH-3 Control Plane Authority

Goal: content/presentation operations that should not require deploy must be owned by trusted server-side Control Plane authority, with audit/version/rollback semantics.

Planned capability families:

- categories and category routing;
- merchandising / curated collections / promo where still required;
- banners and media authority consolidation;
- feature flags / presentation settings where appropriate;
- DZ Icon Registry;
- bot as an alternate Control Plane interface, never a second business-logic owner.

Then:

- LAUNCH-4 Baymard Commerce Hardening
- LAUNCH-5 Release Gate

## Current Control Plane authority

Already implemented in current production code/live DB:

- `home_banners` — live, 3 rows at reconciliation time;
- `store_merchandising` — live table and server authority, 0 rows at reconciliation time;
- `control_media_assets` — live table, 0 rows at reconciliation time;
- FastAPI trusted mutations for Home banners, store merchandising and Control Plane media upload;
- superadmin Telegram initData authorization, rate limiting, server-side Supabase client and audit integration;
- buyer Home has fail-open static fallback if live 3-slot configuration is incomplete.

Not present in live Supabase at reconciliation time:

- `marketplace_categories`;
- `merchandising_collections`;
- `feature_flags`;
- `ui_icon_registry` / `icon_registry`.

Therefore LAUNCH-3 extends the existing Control Plane. It must not create a second admin architecture.

## Icon authority

Current `main` still contains a local code-owned icon file: `webapp/js/nevo-icons.js` (`NEVO Local Icons v1.0`). Treat it as the existing local icon source/reference, not as final no-deploy authority.

LAUNCH-3 target for icons:

- stable semantic keys, e.g. `nav.home`, `orders.return`, `trust.delivery`;
- approved icon source/preset and optional managed media where safe;
- light/dark and active/inactive variants only where needed;
- reset to DZ default;
- version history and rollback;
- audit log for changes;
- preview in light/dark/Telegram iPhone contexts;
- semantic safety families so success/warning/danger cannot be remapped misleadingly;
- Control Plane and bot both call the same trusted backend authority.

## Historical branch / PR classification

### CLOSED / ancestor

- `prod/ui18c-backend-integration @ 983d616...` — old production ancestor; already incorporated into the current production line.
- LAUNCH-2 reconciliation/polish branches — historical evidence only; final state is in `main`.
- LAUNCH-1 branch — historical implementation reference; Stage is closed.

### REFERENCE — do not merge wholesale

- `ui/ui16b-profile-seller-hub @ a11a526...`
- `ui/ui16c-plp-filter-architecture-v2 @ f9e6d8e...`
- `ui/ui17-home-v2`
- `ui/ui18e-storefront-v2 @ 9ed5e62...`
- `ui/ui18e-launch-adaptive-topbar @ e62e034...`
- `tooling/launch-motion-runtime`
- old P2 UI / merchandising / launch-readiness PR families.

These branches are divergent from current production. They may contain approved design or useful tests, but are not safe integration bases.

### REFERENCE / capability candidate

- `stage-p2-17a-control-plane-categories @ 79d692...`
- `stage-p2-17a1-generic-category-routing @ 407f767...`
- historical merchandising collections work.

Their old schema/code is not live authority. LAUNCH-3 may reuse ideas only after re-auditing against current `main` and live Supabase.

### SUPERSEDED as release authority

- Preview-only branches and historical release-composition branches.
- Any open PR whose base predates current production and whose capability is already present or materially changed in `main`.

**Never:** merge/rebase/cherry-pick an entire divergent historical UI/Launch branch into current production. Port only the smallest proven capability from a fresh branch based on current `main`.

## Known operational / product debt

These are not reasons to reopen closed Stages, but must be addressed before public release where applicable:

- Seller return logistics readiness: structured return destination data is incomplete for active sellers; require readiness rather than hiding the gap in frontend.
- Public order display currently exposes legacy `NV-...` identifiers. Do not rename canonical IDs blindly; first separate display ID from internal authority if needed.
- Legacy internal `NEVO/nevo_*` names remain in code/DB. They are technical namespace debt, not a branding regression by themselves. Handle only in a dedicated low-risk cleanup.
- Many historical branches and open PRs remain. Cleanup is administrative debt; open state is not roadmap priority.
- Current Control Plane runtime still contains hardcoded category allowlists and legacy Stage 16.1 naming. LAUNCH-3 should remove deploy-bound presentation authority deliberately.

## Architecture invariants

- Sensitive authorization and validation are server-side.
- Never trust seller/admin/buyer authority from frontend payloads.
- Never expose service-role or secret credentials in frontend.
- RLS is defense-in-depth, not the only authorization layer.
- Admin mutations go through trusted backend/API.
- Avoid duplicate business logic across webapp, bot and API.
- Content/presentation settings that can safely be operational should be no-deploy Control Plane data.
- Do not use frontend workarounds to hide backend/database architecture defects.
- Keep canonical Telegram-native DZ visual direction unless an explicit redesign Stage says otherwise.

## Stage workflow

For every Stage:

`AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT`

Before mutation:

1. Re-read this registry.
2. Read current GitHub `main` and exact SHA.
3. Audit live Supabase for affected schema/data/security.
4. Identify duplicate owners and affected components.
5. Define rollback/fail-open behavior and verification matrix.
6. For SQL/DDL, show the exact plan before applying it.

After completion update this file with:

- new production SHA;
- new Supabase migration head if applicable;
- Stage status;
- risks closed / remaining;
- next approved Stage.

## Immediate next work

LAUNCH-3 starts with a read-only ownership inventory from current `main` and live Supabase. First design target is to define one shared Control Plane data model and API boundary for categories, merchandising/promo, feature flags/presentation settings and the DZ Icon Registry, while preserving the existing Home/store authority instead of duplicating it.
