# Stage P2.13A — Home Launch Content Finalization

## Status
CLOSED / VERIFIED CANDIDATE / PRODUCTION FROZEN UNTIL PLATEGA RESPONSE

## Parent
- Parent Stage: P2.13 — DZ Launch Readiness & Conversion
- Parent SHA: `780fdd3cb7ada94aef2df4b3c3403aa1d90b1a37`
- Branch: `stage-p2-13a-home-launch-content-finalization`
- Draft PR: #75

## Goal
Remove the last proven Home launch-content trap from the candidate without mutating production while Platega bank review is pending.

## Read-only audit
The Stage started with GitHub, live Supabase and production Vercel read-only checks.

Confirmed:
- production is still the restored P2.5A deployment;
- live Home has three active Control Plane slots;
- their current kickers still contain the legacy `Nevo · ...` copy;
- the second slot targets `beauty`, which currently has zero catalog products;
- current static markup in `index.html` also contains a cosmetics/beauty second hero;
- production Control Plane already supports authenticated JPEG/PNG upload and audited optimistic banner save without deploy;
- live content is intentionally not edited during the Platega freeze.

## Design decision
P2.13A does not create another Home system and does not rewrite the large static `index.html` surface.

The existing `control-plane-runtime.js` is already the owner of dynamic Home hydration and availability fallback behavior. P2.13A therefore installs a launch-safe second-slot fallback inside that owner before `/public/home` is requested.

If trusted dynamic Home is valid, it still overrides all three slides exactly as before. If `/public/home` fails, is incomplete, or fails closed because live content still contains legacy branding, the candidate fallback is already safe and points to `shoes` instead of empty `beauty`.

## Candidate fallback
Second hero fallback:
- kicker: `DZ · Обувь`
- title: `Пара, которая собирает образ`
- subtitle: `Кроссовки, туфли и пары на каждый день`
- CTA: `Смотреть`
- target: `category / shoes`
- image: existing trusted Supabase shoes category asset.

A higher-quality dedicated 1600×720 shoes hero was generated separately for the later authenticated Control Plane content update. It is deliberately not written to live Storage and not required for the candidate fallback while production is frozen.

## Implementation
`webapp/js/control-plane-runtime.js`:
- adds a launch-safe shoes fallback for slot 2;
- applies it before `/public/home`;
- preserves the trusted dynamic override path;
- preserves Control Plane superadmin upload/save behavior;
- adds no new API, persistence, observer or recurring polling.

`.github/workflows/stage-p2-13-launch-readiness-conversion.yml`:
- keeps P2.13 exact-scope behavior on its native P2.12E base;
- runs P2.13 invariant mode for descendants such as P2.13A.

P2.13A adds its own permanent regression gate and full inherited regression workflow.

## Safety invariants
P2.13A does **not**:
- deploy frontend or backend production;
- mutate live Supabase rows or Storage;
- add/apply SQL;
- change Telegram bot links or Platega-facing production behavior;
- create browser Supabase authority;
- add service-role credentials;
- add a second Home content database or mutation path;
- use MutationObserver or recurring polling.

## Files
1. `webapp/js/control-plane-runtime.js`
2. `.github/workflows/stage-p2-13-launch-readiness-conversion.yml`
3. `.github/workflows/stage-p2-13a-home-launch-content-finalization.yml`
4. `scripts/stage_p2_13a_home_launch_content_finalization_regression_check.py`
5. `STAGE_P2_13A_HOME_LAUNCH_CONTENT_FINALIZATION_REPORT.md`

## Verification results
Verified on the complete candidate tree before final history squash:

- scope: 5 files / 0 SQL / 0 backend;
- JavaScript syntax: passed for `control-plane-runtime.js`;
- Python syntax: passed for the P2.13A regression script;
- P2.13A Home launch-content regression: passed;
- P2.13 launch-readiness regression: passed;
- P2.12E, P2.12D, P2.12C, P2.12B, P2.12A: passed;
- P2.11 and P2.8B: passed;
- P2.10D, P2.10B and P2.7: passed;
- Stage17.6 frontend composition: passed;
- Stage17.7 Supabase hardening: passed;
- P2.5A bank-review regression: passed;
- parallel P2.13 and P2.10D top-level workflows: passed.

### Exact Preview proof
Vercel Git integration produced an exact candidate Preview for commit `f26ae0d99145ffb1023071212409f3d0202acf9e`:
- deployment `dpl_4x1tWkpLGpcBbiriYaj1j9Q88pff`;
- state `READY`;
- `target=null`;
- protected Preview asset `/js/control-plane-runtime.js?v=16.1.1` returned HTTP 200 and contained the P2.13A shoes fallback before `/public/home`.

### Live Supabase post-check
Read-only post-check remained:
- 5 sellers / 5 active;
- 16 products;
- 18 orders;
- 8 reviews / 4 verified-visible;
- 393 product events;
- 0 subscription orders;
- 0 subscription payments;
- `merchandising_collections` absent live;
- trial settings/grants tables absent live;
- live Home kickers still `Nevo · Одежда`, `Nevo · Косметика`, `Nevo · Парфюм`;
- live Home targets still `clothes`, `beauty`, `perfume`;
- current catalog categories are clothes 9, shoes 5, accessories 1, perfume 1; beauty has zero products.

This proves P2.13A did not mutate live content or schema.

## Live content after Platega response
The later authenticated DZ Control Plane update should set:
1. `DZ · Одежда` — existing clothes content/target;
2. `DZ · Обувь` — dedicated shoes hero, `category / shoes`;
3. `DZ · Парфюм` — existing perfume content/target.

This must be done through the authenticated Control Plane, not direct SQL.

## Risks closed
- candidate Home no longer exposes an empty beauty hero when trusted dynamic Home falls back;
- P2.13 remains strict on its native PR while descendants can reuse its invariant checks;
- no new content authority or live mutation path was introduced.

## Remaining
- live Home content remains intentionally unchanged until Platega replies;
- dedicated shoes hero must later be uploaded through DZ Control Plane;
- full stacked production release still requires a separate release audit and controlled promotion.

## Next
Continue candidate-only product improvement while production remains frozen until Platega replies.
