# Stage P2.13 — DZ Launch Readiness & Conversion

## Status
IMPLEMENTED ON ISOLATED CANDIDATE / VERIFICATION PENDING / PRODUCTION HOLD

## Parent
- Parent Stage: P2.12E — Seller Trust Profile Completeness
- Parent SHA: `3eb720b48a82cc2d33650f83513d53f7bda2222a`
- Branch: `stage-p2-13-launch-readiness-conversion`

## Goal
Audit the real buyer/seller conversion path immediately before launch and remove proven launch blockers without reopening already-closed product work.

## Read-only audit
P2.13 began with GitHub, live Supabase and production Vercel read-only checks. No live data, schema, backend deployment or production frontend was changed during the audit.

### Already implemented — not duplicated
- Buyer checkout already states that DZ does not accept payment for goods and that payment/delivery details are agreed with the seller.
- Order creation already protects against a false buyer-side failure after the server has successfully created an order.
- Public reviews already expose only visible verified-purchase reviews.
- Seller product editing already exists inside the canonical Seller Workspace.
- Seller order status mutation already goes through the trusted `/update-order-status` backend endpoint and the inventory-aware database transition RPC.

## Launch blockers found

### 1. Live public Home still contains the old brand
Live `home_banners` contains three active hero slots whose kickers are:
- `Nevo · Одежда`
- `Nevo · Косметика`
- `Nevo · Парфюм`

Production `control-plane-runtime.js` hydrates these strings into the Home hero after `/public/home` returns. The production DZ compatibility runtime could translate NEVO text, but its known dynamic UI surface did not include the hero content. Therefore this was a real public-brand leak, not just an internal legacy identifier.

### 2. One active hero points to an empty category
Current live catalog counts:
- clothes: 9
- shoes: 5
- perfume: 1
- accessories: 1
- beauty: 0

The active cosmetics hero targets `beauty`, so a buyer can be sent into a zero-product category.

Only three banner media assets currently exist in Storage: clothes, beauty and perfume. There is no approved shoes hero asset, so P2.13 deliberately does not fake a replacement by relabelling an unrelated image.

### 3. Seller could not cancel from the canonical order UI
The trusted backend and live database already support seller cancellation safely, but the Telegram-native Seller Workspace status sheet did not expose it.

The same status sheet also showed every non-terminal forward status regardless of the database transition graph, allowing the seller to choose transitions that the backend would correctly reject.

## Backend cancellation safety proof
Live database functions were inspected read-only.

`nevo_enforce_order_status_transition` permits:
- pending -> assembly | cancelled
- assembly -> ready | shipped | cancelled
- ready -> done | cancelled
- shipped -> done | cancelled
- done/cancelled are terminal

`nevo_transition_order_status` is inventory-aware. On cancellation it:
- locks the order and exact SKU/stock source;
- returns reserved/confirmed quantity to inventory;
- refreshes product inventory;
- records an `inventory_movements` release with reason `seller_cancelled`;
- changes order inventory state to `released` and records release metadata.

P2.13 therefore reuses this existing authority and does not create another cancellation mutation path.

## Implementation

### Public brand boundary
`bot/control_plane.py`:
- Control Plane version -> `16.1.1`;
- rejects legacy NEVO/NEVŌ public brand text in banner kicker/title/subtitle/CTA on save;
- `/public/home` fails closed to the static fallback if currently active banner content still contains a legacy public brand;
- preserves verified-superadmin authorization, optimistic versioning and required audit events.

`webapp/js/dz-brand-runtime.js`:
- build -> `16.DZ.1`;
- dynamic `.hero-slide-content` and Control Plane banner copy are now known DZ branding surfaces;
- keeps internal `NEVO_*` contracts untouched;
- no new MutationObserver or polling.

`webapp/js/control-plane-runtime.js`:
- build -> `16.1.1`;
- explicitly calls the existing `DZ_BRAND.refresh()` after buyer hero hydration and superadmin banner rendering;
- superadmin empty-kicker fallback is now `DZ`, not `NEVO`;
- keeps the static three-slot Home as availability fallback.

### Empty-category authoring guard
The trusted Control Plane backend now rejects a category target if the current products table has no row for that category.

This is deliberately a narrow authoring guard. The trusted `/public-catalog` remains the buyer-side authority for active/public product state; P2.13 does not duplicate the whole catalog eligibility model into Control Plane.

### Seller cancellation and legal status choices
`webapp/js/seller-workspace-telegram.js` build -> `16.2F.1`:
- the status sheet now shows only forward transitions allowed by the live database graph;
- adds a separate danger action `Отменить заказ`;
- cancellation requires a second confirmation step;
- all status changes use one shared helper and the existing `/update-order-status` endpoint;
- no direct Supabase/RPC/browser authority was added.

### Frontend composition
Cache-busted reviewed assets:
- DZ brand runtime `16.DZ.1`;
- Control Plane runtime `16.1.1`;
- Seller Telegram runtime `16.2F.1`.

## Safety invariants
P2.13 does **not**:
- add or apply SQL;
- mutate live `home_banners` directly;
- deploy backend or frontend production;
- merge any stacked PR;
- create another order-status endpoint;
- let the browser call Supabase/RPC for cancellation;
- weaken server ownership checks, RLS, audit integrity or optimistic locking;
- invent a shoes hero asset or relabel the cosmetics image;
- replace internal NEVO compatibility identifiers that are not public branding.

## Files
1. `.github/workflows/stage-p2-12e-seller-trust-profile-completeness.yml`
2. `.github/workflows/stage-p2-13-launch-readiness-conversion.yml`
3. `STAGE_P2_13_LAUNCH_READINESS_CONVERSION_REPORT.md`
4. `scripts/stage_p2_13_launch_readiness_conversion_regression_check.py`
5. `bot/control_plane.py`
6. `webapp/js/control-plane-runtime.js`
7. `webapp/js/dz-brand-runtime.js`
8. `webapp/js/seller-workspace-telegram.js`
9. `webapp/js/frontend-composition.js`

## Verification plan
- Python syntax for Control Plane and regression script.
- JavaScript syntax for all modified runtimes/composition.
- exact nine-file P2.13 scope and zero SQL.
- public-brand and empty-category Control Plane invariants.
- seller cancellation uses one existing mutation path and only legal forward transitions.
- full inherited regression chain through P2.5A.
- Vercel Preview only if Git integration creates one; never force production deployment during the hold.
- read-only live Supabase post-check.
- production deployment SHA/state re-check.

## Mandatory launch actions remaining
These are deliberately **not** bypassed with SQL:

1. Through an authenticated DZ Control Plane session, replace all live `Nevo · ...` kickers with DZ copy.
2. Replace the live `beauty` hero with a non-empty destination and a matching approved image/copy. The current best-stocked alternative is `shoes`, but a shoes banner asset must be created/approved first; the beauty image must not simply be renamed.
3. Verify the corrected Home inside the Telegram Mini App before advertising.

The static built-in fallback still contains a cosmetics hero because no approved replacement media exists. This is a residual launch-readiness item: before final public launch it must either receive a matching non-empty fallback asset/copy or be otherwise redesigned deliberately. It is not silently papered over in P2.13.

## Production hold
Keep this candidate draft/unmerged while Platega bank review is active. Production remains the restored P2.5A release until an explicit controlled release Stage.

## Next
After P2.13 verification, the next action is determined by whichever happens first:
- Platega approval -> controlled payment/release sequence takes priority;
- otherwise -> finish the remaining Home content/media launch blocker through DZ Control Plane and an approved fallback asset, then perform final Telegram-native launch smoke.
