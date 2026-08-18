# Stage P2.8A — First Seller Launch UX

Status: branch implementation and automated/preview verification complete. Production merge and authenticated live-seller smoke are intentionally held during Platega bank re-review.

Date: 2026-08-18

## Audit

The read-only onboarding audit followed the current seller path:

`@dz_app_bot -> seller registration -> moderation -> seller admin -> first product -> public catalog -> first order -> order management -> support`

Verified current production facts before implementation:

- production/main is `ad5ea9d363f93729a2fd74ea049598b5e3d37e3c`;
- seller registration already validates Telegram identity server-side and collects shop name, description and phone;
- superadmin moderation uses trusted `/seller-action` authority;
- seller product writes use Telegram initData and backend seller ownership resolution;
- seller admin already has strong product editing, draft recovery, inventory, order and profile flows;
- live Supabase has 5 active sellers: 4 have products and 1 active seller has no product;
- the zero-product dashboard could display `Всё под контролем`, which gives a newly approved seller no useful next action;
- new products are treated as published unless explicitly hidden, while the primary submit label still said `Добавить товар`;
- superadmin approval notification currently gives explanatory text and a raw storefront URL but no direct first-product CTA. That handoff is intentionally deferred to P2.8B rather than expanding this frontend-only stage;
- a legacy bot-admin moderation mutation path still exists alongside the canonical trusted API path. Retirement/consolidation is a separate hardening task and is not mixed into onboarding UI work.

## Design decision

P2.8A is deliberately UI-only. It does not change registration, moderation, backend authority, product persistence, payment behavior, tariffs, seller support or Supabase.

For an active seller with zero products:

1. the dashboard `Требует внимания` area becomes a first-launch checklist instead of `Всё под контролем`;
2. the primary action is `Добавить первый товар` and reuses the existing product editor;
3. the checklist also links to the existing shop profile;
4. the empty product list gains a direct `Создать товар` action;
5. the new-product submit label becomes `Опубликовать товар`, matching the actual immediate-publication behavior;
6. after the first product exists, the onboarding override disappears and the existing seller dashboard resumes control.

No trial copy is included here because P2.7 is still isolated and not live.

## Security boundary

- No direct Supabase access is added in the browser.
- No API mutation or new endpoint is introduced.
- No seller/admin authority is accepted or derived by this runtime.
- Existing authenticated `/add-product` remains the only first-product write path.
- Existing seller ownership resolution remains backend-authoritative.
- No payment provider, Platega, Starsov or Telegram Stars logic is added.
- No subscription route or tariff copy is changed.

## Files

- `webapp/js/dz-first-seller-launch.js` — zero-product onboarding presentation and existing-editor CTAs.
- `webapp/css/dz-first-seller-launch.css` — Telegram-native light/dark launch states using shared design tokens.
- `webapp/js/frontend-composition.js` — admin-only asset composition.
- `scripts/stage_p2_8a_first_seller_launch_regression_check.py` — permanent scope/security/UX regression gate.
- `.github/workflows/stage-p2-8a-first-seller-launch.yml` — syntax and regression CI.
- `STAGE_P2_8A_FIRST_SELLER_LAUNCH_REPORT.md` — stage report.

## Branch verification

Initial verified branch commit: `6d29a7e22df962ce541ad8bd4c14c8c373d3de72`.

Automated checks on that implementation passed:

- Stage P2.8A First Seller Launch — SUCCESS, run #4;
- DZ Regression Gate — SUCCESS, run #47, all 50 core regression steps passed;
- Stage 17.7 Supabase Hardening Gate — SUCCESS, run #72;
- Stage P2.5A Bank Review Native Support — SUCCESS, run #31.

Vercel produced a READY preview for the implementation (`dpl_9xg1KgBgm1PqemMqCTYLPUbEFsaN`) with `target=null`; production was not promoted or changed. Preview `admin.html` returned HTTP 200.

The report-status correction itself does not change runtime behavior. The branch is kept as one commit over the same production base after report maintenance, and CI is re-run on the final branch head before considering branch verification complete.

## Production hold

Do not merge this stage into `main` while Platega bank re-review is pending. Preview deployment is allowed; production remains on the bank-reviewed P2.5A build.

Before a future production merge:

1. re-audit current `main` and the current production deployment;
2. verify P2.7/P2.8 branch interaction if P2.7 was merged first;
3. run the complete DZ regression gate plus P2.8A gate;
4. manually test an active zero-product seller in Telegram preview;
5. verify that first product creation removes the launch state and shows the product in the catalog;
6. verify existing sellers with products see no onboarding override.

## Deferred P2.8B

Approval handoff should later be canonicalized so an approved seller receives a Telegram-native direct action into the first-product flow rather than only plain text/raw storefront URL. The legacy direct bot-admin moderation mutation path should be reviewed separately for retirement so moderation authority is not duplicated.
