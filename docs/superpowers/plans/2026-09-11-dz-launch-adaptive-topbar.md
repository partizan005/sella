# DZ Launch + Adaptive Topbar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a dependency-free premium DZ session launch and a stable adaptive Home topbar without changing the rest of Home.

**Architecture:** Arm launch timing, replay policy, and absolute fail-open from the critical head fallback so completion does not depend on Telegram, session, catalog, or bottom-of-page scripts. Share that head start/state with the already loaded runtime-stability layer, keep the small topbar controller there, keep critical first-paint styling in `index.html`, canonical styling in existing CSS owners, and use the marketplace page owner only to synchronize initial theme and Home visibility.

**Tech Stack:** HTML, CSS, vanilla JavaScript, Node test runner, Playwright 1.62.1.

**Spec:** `docs/superpowers/specs/2026-09-11-dz-launch-adaptive-topbar-design.md`

## Global Constraints

- Start from `tooling/launch-motion-runtime` at `7ef7e0c1127e4dbd22c47b1c8be8740cdf40f44d`; never start from `main`.
- Do not load Anime.js, dotLottie, WASM, a CDN, an image, or a font for launch.
- Do not alter hero, audience switcher, trust strip, products, promo, stores, bottom navigation, filters, backend, Supabase, payments, or Control Plane.
- Motion uses only opacity and transform and respects `prefers-reduced-motion`.
- Normal launch totals approximately 960 ms (`660 ms` hold plus `300 ms` fade), repeat/reduced launch totals at most 180 ms, and hard fail-open is absolute at 1600 ms.
- Topbar enters compact state at 28 px and leaves it at 8 px, stays visible, uses no blur, and retains 52 px geometry.
- Run local verification before any remote commit or ref update.

---

### Task 1: Launch policy and fail-open runtime

**Files:**
- Modify: `webapp/index.html`
- Modify: `webapp/js/runtime-stability.js`
- Modify: `webapp/js/dz-brand-runtime.js`
- Test: `tests/unit/dz-launch-topbar-runtime.test.js`

**Interfaces:**
- Consumes: existing `window.NEVO_RUNTIME`, `#nevoBootSplash`, and `sessionStorage`.
- Produces: `NEVO_RUNTIME.launchPolicy()`, idempotent `closeSplash()`, and the `dz-launch-seen-v1` session contract.

- [ ] **Step 1: Write failing launch-policy tests**

Create Node tests that evaluate the real runtime with a minimal DOM fixture and assert literal policies: first session `{ minVisibleMs: 660, exitMs: 300 }`, repeat/reduced `{ minVisibleMs: 0, exitMs: 160 }`, storage exceptions do not throw, close is idempotent, and the critical head fallback schedules those paths immediately without waiting for bottom scripts.

- [ ] **Step 2: Run the unit test and verify RED**

Run: `node --test tests/unit/dz-launch-topbar-runtime.test.js`

Expected: FAIL because the current runtime has no launch policy API/session behavior.

- [ ] **Step 3: Implement the minimal launch lifecycle**

Replace the generated SVG/status/loader path with one already-authored DZ mark, derive policy from reduced motion and the versioned session key, arm it immediately in the critical head fallback, share its start/state with the external runtime, reveal the application before the overlay exit, mark the session only when close begins, and cap every path at 1600 ms. Keep public legacy methods needed by callers, but make visible status updates a no-op when the visual status node is absent.

- [ ] **Step 4: Run the unit test and verify GREEN**

Run: `node --test tests/unit/dz-launch-topbar-runtime.test.js`

Expected: PASS with zero failures.

### Task 2: Splash visual continuity

**Files:**
- Modify: `webapp/index.html`
- Modify: `webapp/css/runtime-stability.css`
- Test: `tests/e2e/launch-adaptive-topbar.spec.js`

**Interfaces:**
- Consumes: launch classes and CSS custom properties set by Task 1.
- Produces: immediate solid-blue first paint, white DZ mark, opacity/scale choreography, reduced-motion override, and a fade over visible Home.

- [ ] **Step 1: Write failing browser assertions**

Test computed background and exclusions, mark color/surface/shadow exclusions, absence of visible subtitle/progress, in-page lifecycle timestamps for a roughly 960 ms first-session total and at-most-180 ms repeat/reduced totals, internal-navigation replay policy, reduced-motion transform, and fail-open timestamp after blocking `runtime-stability.js`.

- [ ] **Step 2: Run available browser tests and record RED or environment blocker**

Run: `npx playwright test tests/e2e/launch-adaptive-topbar.spec.js --project=chromium-mobile --project=webkit-iphone`

Expected on a provisioned machine: FAIL against the old gradient/tile/loader splash. If browser binaries cannot be installed, preserve this as an explicit unverified gate and do not claim browser completion.

- [ ] **Step 3: Implement the approved visual**

Use critical inline CSS plus the canonical runtime stylesheet for a fixed `inset: 0` `#2AABEE` surface and centered white text wordmark. Remove the old SVG tile, visible name duplication, subtitle, progress DOM, gradient, glow, and infinite keyframes. Do not hide application layout with `visibility`; let Home initialize under the overlay.

- [ ] **Step 4: Run unit/static gates**

Run the Node unit test, syntax checks, and asset/import checks. Expected: PASS and no Anime/dotLottie reference from startup HTML/JS/CSS.

### Task 3: Adaptive topbar and initial theme synchronization

**Files:**
- Modify: `webapp/css/nevo-native-home-search.css`
- Modify: `webapp/js/runtime-stability.js`
- Modify: `webapp/js/marketplace-app.js`
- Test: `tests/unit/dz-launch-topbar-runtime.test.js`
- Test: `tests/e2e/launch-adaptive-topbar.spec.js`

**Interfaces:**
- Consumes: `.buyer-topbar`, `#homePage[aria-hidden]`, `updatePage(pageId)`, and existing `applyTheme()`.
- Produces: `NEVO_RUNTIME.syncAdaptiveTopbar()`, `is-compact` state, 8/28 px hysteresis, and an initial resolved theme before Home reveal.

- [ ] **Step 1: Write failing topbar unit tests**

Assert that 28 px enters compact, 9 px preserves the previous compact state, 8 px exits compact, hidden Home clears compact state, and burst scroll notifications schedule only one rAF.

- [ ] **Step 2: Run the unit test and verify RED**

Run: `node --test tests/unit/dz-launch-topbar-runtime.test.js`

Expected: FAIL because adaptive topbar runtime does not exist.

- [ ] **Step 3: Implement minimal controller and CSS states**

Cache Home/topbar nodes after DOM readiness, attach one passive scroll listener, toggle only `is-compact`, expose a sync method for `updatePage`, remove the old search hide/show listener, and call `applyTheme()` before initial `updatePage('homePage')`. Add stable sticky geometry, semantic surfaces, caption opacity/transform, 44 px action target, reduced-motion override, and no backdrop filter.

- [ ] **Step 4: Run the unit test and verify GREEN**

Run: `node --test tests/unit/dz-launch-topbar-runtime.test.js`

Expected: PASS with zero failures.

### Task 4: Verification, regression, and delivery

**Files:**
- Verify all modified files.

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: verification evidence, remote commit parented to the approved SHA, and Stage Report.

- [ ] **Step 1: Run static and Node verification**

Run JS syntax checks, `node --test tests/unit/*.test.js`, grep/import checks, raw/gzip delta calculation, and `git diff --check`.

- [ ] **Step 2: Run targeted browser verification when binaries are available**

Run the new spec and existing `telegram-shell`, `buyer-journey`, `interaction-dimming-integrity`, and `buyer-trust-conversion` specs on Chromium Mobile and iPhone WebKit.

- [ ] **Step 3: Run final local regression when binaries are available**

Run: `npm run e2e:chromium` and `npm run e2e:webkit`.

- [ ] **Step 4: Review the complete diff**

Confirm every changed file belongs to this stage, requirements are covered, no vendor or manifest file changed, and no Critical/Important review finding remains.

- [ ] **Step 5: Commit and push only after required evidence is green**

Create one remote commit with parent `7ef7e0c1127e4dbd22c47b1c8be8740cdf40f44d` and fast-forward only `tooling/launch-motion-runtime`. Do not merge or deploy.
