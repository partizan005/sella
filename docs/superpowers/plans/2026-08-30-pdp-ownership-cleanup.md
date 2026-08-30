# DZ Buyer Product Ownership Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the DZ buyer product page have one visual owner and one behavior owner, remove Stage/NEVO-era PDP overrides from the live composition, and preserve all product/variant/cart authority.

**Architecture:** `marketplace-app.js` remains the only owner of PDP product data, variants, stock, seller/contact, cart and buy behavior. `webapp/css/dz-buyer-product.css` becomes the only canonical visual owner for `#productPage`; `webapp/js/dz-buyer-product.js` is limited to presentation-only DOM decoration that cannot be expressed in CSS and must not run a perpetual MutationObserver. Size-fit moves to DZ-named files and owns only fit recommendations, never buyer variant button visuals.

**Tech Stack:** Telegram Mini App, HTML/CSS/vanilla JS, Playwright E2E, Vercel frontend deployment.

**Spec:** Approved Telegram-native DZ product-page design from current project conversation and production iPhone smoke on 2026-08-30.

## Global Constraints

- No FastAPI, Supabase schema/RLS, payment, bot or Timeweb changes.
- Docker DZ remains pinned separately; this Stage is frontend-only.
- Do not weaken variant/stock/cart authority in `marketplace-app.js`.
- Remove duplicate PDP ownership instead of adding higher-specificity overrides.
- Keep light/dark theme support and stable DZ Telegram-blue `#2AABEE` for primary commerce CTA.
- No SQL/DDL.

---

### Task 1: Lock ownership regressions with tests

**Files:**
- Modify: `tests/e2e/product-page-telegram-native.spec.js`

**Interfaces:**
- Consumes: existing buyer fixture and real `#productPage` DOM.
- Produces: assertions that legacy size stock superscript is absent, product options appear before description, duplicate shop metadata is hidden/removed, swatches are circular, and canonical owner build marker is present.

- [ ] **Step 1:** Add failing assertions for canonical owner marker, no `.size-stock-sup`, compact size buttons, pure circular swatches, and options-before-description.
- [ ] **Step 2:** Run focused product-page Playwright test and verify RED on current `main`.
- [ ] **Step 3:** Keep the test as the Stage regression contract.

### Task 2: Rename and narrow size-fit ownership

**Files:**
- Create: `webapp/js/dz-buyer-size-fit.js`
- Create: `webapp/css/dz-buyer-size-fit.css`
- Delete after verification: `webapp/js/stage16-5-buyer-size-fit.js`
- Delete after verification: `webapp/css/stage16-5-5-buyer-variant-ux.css`
- Modify: `webapp/js/frontend-composition.js`

**Interfaces:**
- Consumes: existing size-fit recommendation logic.
- Produces: the same fit recommendation behavior under DZ naming, with no `.size-btn`, `#productSizes`, or `#productColors` visual rules.

- [ ] **Step 1:** Copy size-fit runtime to DZ-named file without changing business behavior.
- [ ] **Step 2:** Build DZ size-fit CSS containing only `.dz-size-fit-*` recommendation presentation.
- [ ] **Step 3:** Point composition to DZ-named assets.
- [ ] **Step 4:** Verify size-fit behavior still works and buyer variant buttons are no longer owned by size-fit CSS.
- [ ] **Step 5:** Remove obsolete Stage16 size-fit files only after references are zero.

### Task 3: Make `marketplace-app.js` the source of clean PDP DOM

**Files:**
- Modify: `webapp/js/marketplace-app.js`

**Interfaces:**
- Consumes: current product, variants and seller data.
- Produces: clean size labels, seller row state, and stable PDP block order without a second runtime repairing it.

- [ ] **Step 1:** Remove creation of `.size-stock-sup`; stock remains available through button title/ARIA and the dedicated stock badge.
- [ ] **Step 2:** Ensure legacy `#productShopName` is not rendered as visible hero metadata when seller capsule exists.
- [ ] **Step 3:** Render/position `#productOptions` before `#productDescription` in the canonical PDP flow.
- [ ] **Step 4:** Preserve `data-variant-size`, `data-variant-color`, selection handlers, stock disabling, cart restore and buy validation unchanged.
- [ ] **Step 5:** Run focused variant/cart buyer tests.

### Task 4: Establish one canonical DZ product visual owner

**Files:**
- Create: `webapp/css/dz-buyer-product.css`
- Create: `webapp/js/dz-buyer-product.js`
- Remove after migration: `webapp/css/dz-product-page-telegram.css`
- Remove after migration: `webapp/js/dz-product-page-telegram.js`

**Interfaces:**
- Consumes: canonical DOM from `marketplace-app.js`.
- Produces: Telegram-native photo hero, commercial summary, seller row, size pills, color swatches, information rows and sticky CTA.

- [ ] **Step 1:** Move current approved PDP visual rules into `dz-buyer-product.css` and remove dependency on legacy selectors where possible.
- [ ] **Step 2:** Keep `dz-buyer-product.js` limited to swatch/icon decoration and one-shot page-open decoration; no perpetual `MutationObserver`.
- [ ] **Step 3:** Set canonical page marker `data-dz-product-owner="dz-buyer-product"`.
- [ ] **Step 4:** Verify dark/light styles and 4+ colors.
- [ ] **Step 5:** Remove old PDP.1 files after composition references are zero.

### Task 5: Retire competing PDP overrides

**Files:**
- Modify: `webapp/css/dz-typography-polish.css`
- Modify: canonical reference/theme CSS file containing product-specific overrides (currently `nevo-reference-final.css` or its live equivalent after exact file audit)
- Modify only if safe: `webapp/css/marketplace.css`
- Modify only if required: `webapp/css/nevo-native-catalog-product.css`

**Interfaces:**
- Consumes: canonical `dz-buyer-product.css` ownership.
- Produces: no later/earlier stylesheet with product-specific `!important` competition.

- [ ] **Step 1:** Remove the PRODUCT DETAIL section from typography polish; product typography lives in the canonical product CSS.
- [ ] **Step 2:** Remove product-specific theme/reference `!important` overrides that target seller/options/info surfaces on `#productPage`.
- [ ] **Step 3:** Audit legacy marketplace/native catalog rules; retain only fallback/catalog rules that do not compete with the canonical DZ product owner.
- [ ] **Step 4:** Search repository for `.size-btn`, `#productPage`, `.product-info-tab`, `.product-seller-contact` and classify remaining owners.
- [ ] **Step 5:** Fail the Stage if another live stylesheet still owns the same PDP component through `!important`.

### Task 6: Fix composition and cache authority

**Files:**
- Modify: `webapp/js/frontend-composition.js`
- Modify: `webapp/index.html`

**Interfaces:**
- Produces: one live DZ buyer-product CSS/JS pair and correct cache-busting.

- [ ] **Step 1:** Replace Stage/PDP asset references with `dz-buyer-product` and `dz-buyer-size-fit` assets.
- [ ] **Step 2:** Increment composition build.
- [ ] **Step 3:** Update `index.html` query version for `frontend-composition.js` to the same new build so Telegram WebView cannot reuse `17.6.0`.
- [ ] **Step 4:** Verify there are no references to deleted Stage/PDP asset filenames.

### Task 7: Verify, regress, review, merge

**Files:**
- Test: `tests/e2e/product-page-telegram-native.spec.js`
- Test: existing buyer journey/cart tests.

**Interfaces:**
- Produces: merge-ready frontend-only Stage.

- [ ] **Step 1:** Run syntax checks for changed JS.
- [ ] **Step 2:** Run focused PDP dark/light contract.
- [ ] **Step 3:** Run buyer variant/cart journey regression.
- [ ] **Step 4:** Build Vercel preview and inspect exact deployed SHA/assets.
- [ ] **Step 5:** iPhone Telegram smoke: photo, seller, size, color, info rows, sticky CTA, light/dark.
- [ ] **Step 6:** Inspect exact changed-file set; reject backend/bot/SQL/Timeweb changes.
- [ ] **Step 7:** Merge only after smoke approval and then verify Vercel production; do not touch Docker DZ.
