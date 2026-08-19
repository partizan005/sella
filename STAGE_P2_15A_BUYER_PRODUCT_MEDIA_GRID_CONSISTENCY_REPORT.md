# Stage P2.15A — Buyer Product Media & Grid Consistency

**Date:** 2026-08-19  
**Branch:** `stage-p2-15a-buyer-product-media-grid-consistency`  
**Parent stage:** `stage-p2-14-post-order-confidence-communication` @ `168c318c32d1ba5bc52a385fa731f99169d0bdcc`  
**Scope:** candidate-only buyer presentation. No production promotion, SQL, Supabase schema/RLS, backend/bot, payment or Platega changes.

## Audit

The buyer media surfaces did not have one explicit presentation contract:

- category/favorites cards already used a `3 / 4` media frame, but the grid/card alignment allowed uneven card bottoms;
- product detail already preferred `contain`, while older presentation layers could still compete for image fit/position;
- P2.12A/P2.12C merchandising cards already used controlled `cover`, but the first P2.15A draft incorrectly overrode them to `contain`;
- native Home and compact search previews used different padding/fit rules, so the same product could look materially different between discovery surfaces;
- card copy did not have one terminal owner reserving title/price rhythm across the affected grids.

## Design contract

P2.15A separates **preview media** from **decision/detail media**:

1. **Catalog, Home, merchandising collections and search previews**
   - fixed viewport owned by the existing surface;
   - `object-fit: cover`;
   - `object-position: center`;
   - no image padding added by P2.15A.

2. **Product detail / swipe gallery**
   - stable `4 / 5` frame;
   - `object-fit: contain`;
   - `object-position: center`;
   - the complete source remains visible and is not cropped.

3. **Grid rhythm**
   - category cards stretch within the row;
   - two title lines are reserved;
   - rating/price footprints remain stable;
   - price rows are pushed to the bottom of their card copy where applicable.

## Implementation

- `webapp/css/dz-product-media-grid-consistency.css`
  - is the terminal presentation owner for buyer product media;
  - restores controlled `cover` on preview surfaces;
  - preserves `contain` only for product detail;
  - aligns category and merchandising card heights/copy rhythm;
  - normalizes native Home and search thumbnails.

- `webapp/js/frontend-composition.js`
  - already loads the P2.15A stylesheet once and after Stage16.5 compatibility styles;
  - no additional runtime or authority layer was introduced.

- `scripts/stage_p2_15a_buyer_product_media_grid_consistency_regression_check.py`
  - enforces the preview-vs-detail media contract;
  - enforces the exact P2.15A candidate scope;
  - rejects SQL/backend expansion and duplicate/authority-bearing composition changes.

- `.github/workflows/stage-p2-15a-buyer-product-media-grid-consistency.yml`
  - runs syntax checks, the P2.15A regression gate and the inherited P2 regression chain.

## Security and regression boundaries

P2.15A is presentation-only. It does not change:

- authentication or authorization;
- seller/admin identity authority;
- Supabase schema, RLS, storage policy or functions;
- order/payment/subscription mutations;
- bot runtime;
- Platega integration;
- production deployment configuration.

The stylesheet remains loaded after the older compatibility layers, preventing legacy media rules from silently overriding the final contract.

## Verification gates

The stage is considered complete only when:

- the P2.15A regression script prints `STAGE_P2_15A_BUYER_PRODUCT_MEDIA_GRID_CONSISTENCY_OK`;
- the P2.15A GitHub Actions workflow is green;
- inherited P2 regression checks remain green;
- candidate visual QA confirms:
  - category cards have aligned bottoms;
  - preview images use a consistent crop;
  - detail images show the complete product;
  - Home/collections/search no longer change media treatment unexpectedly.

## Remaining / next gate

No production deployment is part of P2.15A. After automated checks, perform candidate visual acceptance. Only a concrete residual regression should open a follow-up P2.15B; otherwise the next agreed P2 stage can start from this candidate chain.
