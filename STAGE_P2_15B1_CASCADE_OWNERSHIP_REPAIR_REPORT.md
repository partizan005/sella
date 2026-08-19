# Stage P2.15B.1 — Cascade Ownership Repair

## Status

Candidate-only child Stage of P2.15B. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

## Audit finding

The P2.15B seller-order command surface was implemented in the intended existing owner, `webapp/css/seller-workspace-telegram.css`, but two earlier presentation layers still defined the same seller-order selectors with `!important`:

- `webapp/css/stage16-2g-telegram-ui.css`;
- `webapp/css/seller-workspace-polish.css`.

This created a real CSS cascade regression. In particular, Stage16.2G still contained `display: none !important` for `.sn-status-badge`, while P2.15B intentionally renders the status badge in the order-card header. Several older dimensions and typography rules could also override the P2.15B visual contract.

## Design decision

Use one visual owner for seller order presentation:

- canonical seller-order owner: `webapp/css/seller-workspace-telegram.css`;
- Stage16.2G retains buyer-order, seller editor, analytics and settings responsibilities;
- `seller-workspace-polish.css` retains page hierarchy, product list, analytics, settings and product-editor polish;
- no new CSS override layer is introduced.

## Implementation

### `webapp/css/stage16-2g-telegram-ui.css`

Removed the legacy seller-order block only. Buyer orders, buyer profile, seller editor, seller analytics and seller settings remain intact.

### `webapp/css/seller-workspace-polish.css`

Removed the legacy seller-order polish block only. Product list, analytics, settings and product-editor rules remain intact.

### Regression protection

Added `scripts/stage_p2_15b1_cascade_ownership_repair_regression_check.py` to enforce:

- exact child-Stage scope;
- no SQL/backend/bot/runtime/composition changes;
- no duplicate seller order-card/status/detail selectors in the two retired legacy owners;
- preservation of unrelated Stage16.2G and seller-polish responsibilities;
- preservation of the P2.15B canonical order-card owner, visible status badge, order-card geometry, fulfillment rows and next-step surface.

Added `.github/workflows/stage-p2-15b1-cascade-ownership-repair.yml` with the P2.15B.1 gate plus inherited P2 regression chain.

## Security / production boundary

No changes to:

- Supabase schema, RLS, policies or functions;
- backend API or bot runtime;
- seller authorization or order-status authority;
- payment providers or Platega;
- seller navigation;
- frontend composition authority;
- production Vercel deployment.

## Vercel status at Stage start

Vercel Preview builds were intermittently accepted, but the exact P2.15B HEAD `f1c72999959b23ab250c325d354a92971ad18233` still had GitHub Vercel status `failure` with the `build-rate-limit` upgrade target. P2.15B.1 therefore proceeds with GitHub candidate/CI verification first; exact-head Vercel Preview remains required when the limit resets.

## Verification

Pre-PR read-only compare confirmed that the implementation touched only the two intended legacy CSS owners before the Stage regression/workflow/report files were added.

Final GitHub Actions result and exact-head Vercel Preview status are pending and must be recorded before the Stage is considered fully verified.

## Next

After P2.15B.1 is green in CI and exact-head preview is available, return to P2.16A DZ UI Foundation Consolidation. P2.16B remains the dedicated Catalog / Categories rebuild Stage.
