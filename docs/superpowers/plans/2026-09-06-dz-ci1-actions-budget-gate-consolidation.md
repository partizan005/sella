# DZ CI-1 Actions Budget & Gate Consolidation Implementation Plan

> **Execution requirement:** implement task-by-task with the DZ Stage workflow and TDD where applicable. Do not start GitHub-hosted runners while the included Actions allowance is exhausted.

**Goal:** replace the current automatic GitHub Actions fan-out with one stable required CI job that preserves current production/security/backend/frontend coverage while materially reducing billed Actions minutes.

**Architecture:** reuse `.github/workflows/dz-regression.yml` as the single automatic PR workflow and expose one stable workflow/job check named `DZ CI Required`. The one Linux job runs Core checks always, classifies changed files, then conditionally runs Backend/Security and/or Frontend Cross-Browser phases. Closed Stage workflows stay in the repository, keep their original job bodies, and become `workflow_dispatch`-only historical gates. Superseded historical checks are not promoted back into the permanent gate merely because they once ran automatically.

**Tech stack:** GitHub Actions YAML, Python 3.11 stdlib, Node.js 24, Playwright 1.62.1, pytest/Schemathesis via `requirements-contract.txt`, existing DZ regression scripts and E2E specs.

**Approved design:** `docs/superpowers/specs/2026-09-06-dz-ci1-actions-budget-gate-consolidation-design.md`

## Global constraints

- No application runtime changes.
- No `webapp/**`, `bot/**`, `sql/**`, RLS/policy, payment business-logic, package-version, Playwright-config, or production dependency-manifest changes.
- UI-12 remains separate and unmerged during CI-1.
- CI-1 must not require paid Actions usage.
- Do not delete historical workflows or tests.
- Preserve current permanent server-auth, seller/admin authority, payment, API, dependency-lock, Supabase-hardening and privacy checks.
- The canonical workflow has no workflow-level `paths` filter, so its required check always exists on PRs to `main`.
- The canonical workflow has no automatic `push` trigger.
- The canonical run has one Linux job named `DZ CI Required`.
- Frontend dependencies are installed once per canonical run and Chromium + WebKit are installed together exactly once.
- Browser suites execute sequentially inside the same job to avoid per-job billing rounding.
- Closed Stage workflows may be invoked manually only when historical proof or a demonstrated regression requires them.
- Do not create the CI-1 PR while GitHub-hosted runner execution remains blocked by quota.

## Files

### Create
- `scripts/ci1_scope.py`
- `tests/unit/test_ci1_scope.py`
- `tooling/ci1-coverage-ownership.json`
- `scripts/ci1_workflow_contract.py`
- `tests/unit/test_ci1_workflow_contract.py`
- `STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md` only after real-run verification

### Modify
- `.github/workflows/dz-regression.yml`
- the 23 historical workflows listed in Task 4, trigger block only

### Do not touch
- `webapp/**`
- `bot/**`
- `sql/**`
- `requirements*.txt`
- `package*.json`
- `playwright.config.js`
- existing production test bodies
- UI-12 runtime branch files

---

## Task 1 — Deterministic changed-path classification

**Create:** `tests/unit/test_ci1_scope.py`, `scripts/ci1_scope.py`

The classifier is dependency-free and returns exactly two booleans: `backend` and `frontend`. Workflow-file changes intentionally select both phases so CI topology changes self-test the whole canonical job.

- [ ] Write `tests/unit/test_ci1_scope.py` first with these cases:
  - docs-only => backend false, frontend false;
  - `webapp/js/marketplace-app.js` => frontend true only;
  - `package-lock.json` => frontend true only;
  - `bot/fastapi_server.py` => backend true only;
  - `tests/backend/test_fastapi_foundation.py` => backend true only;
  - `sql/*.sql` => backend true only;
  - `requirements-dev.txt` and `requirements-contract.txt` => backend true only;
  - `scripts/ui7_tap_feedback_integrity_contract.js` => frontend true only;
  - `scripts/stage_ui8_buyer_notification_preference_regression_check.py` => frontend true only;
  - permanent security/payment/API scripts => backend true only;
  - `.github/workflows/dz-regression.yml` => both true;
  - mixed `webapp/**` + `bot/**` => both true.

- [ ] Run `python tests/unit/test_ci1_scope.py` and confirm RED because the implementation does not exist.

- [ ] Implement `scripts/ci1_scope.py` using only `collections.abc`, `pathlib`, and `sys`.

Required ownership rules:

```python
BACKEND_PREFIXES = (
    "bot/",
    "tests/backend/",
    "openapi/",
    "sql/",
)

FRONTEND_PREFIXES = (
    "webapp/",
    "tests/e2e/",
    "tests/unit/",
)

BACKEND_SCRIPT_MARKERS = (
    "payment",
    "platega",
    "stage17_1",
    "stage17_2",
    "stage17_3",
    "stage17_7",
    "stage17_8",
    "stage_p2_4",
    "stage_p2_5a",
    "stage_p3_6",
    "tooling_openapi",
    "dependency_lock",
    "fastapi",
)

FRONTEND_SCRIPT_MARKERS = (
    "ui6_",
    "ui7_",
    "stage_ui8_",
    "ui9_",
)
```

Additional rules:
- `.github/workflows/**` => backend + frontend;
- `tooling/ci1-coverage-ownership.json` => backend + frontend because it changes CI authority ownership;
- other `tooling/**` => backend fail-closed because current tooling inventories are API/security oriented;
- `requirements*` => backend;
- `package.json`, `package-lock.json`, `playwright.config.js` => frontend.

Required public function:

```python
def classify_paths(paths: Iterable[str]) -> dict[str, bool]:
    ...
```

CLI:

```text
python scripts/ci1_scope.py <changed-files.txt>
```

Output exactly:

```text
backend=true|false
frontend=true|false
```

- [ ] Run unit tests GREEN and verify a workflow-file input prints both `true`.
- [ ] Commit: `test: add CI-1 scope classifier`.

---

## Task 2 — Machine-verifiable workflow ownership and topology contract

**Create:** `tooling/ci1-coverage-ownership.json`, `tests/unit/test_ci1_workflow_contract.py`, `scripts/ci1_workflow_contract.py`

The ownership file must account for every `.github/workflows/*.yml` file currently in `main`. Coverage-owner values describe where durable protection lives after CI-1; `manual-historical` explicitly means the old workflow is preserved for evidence but its assumptions are not promoted into permanent CI.

- [ ] Create this exact ownership inventory:

```json
{
  "canonical_workflow": ".github/workflows/dz-regression.yml",
  "historical_workflows": {
    ".github/workflows/fastapi-production-cutover-verification.yml": "backend",
    ".github/workflows/stage-buyer-trust-conversion.yml": "frontend",
    ".github/workflows/stage-catalog-card-geometry.yml": "frontend",
    ".github/workflows/stage-dz-brand-cutover-fastapi-runtime.yml": "backend",
    ".github/workflows/stage-orders-recovery.yml": "frontend",
    ".github/workflows/stage-p2-5a-bank-review-native-support.yml": "core",
    ".github/workflows/stage-p3-1-platega-provider-core.yml": "manual-historical",
    ".github/workflows/stage-pdp-post-merge-polish.yml": "frontend",
    ".github/workflows/stage-product-color-media.yml": "backend+frontend",
    ".github/workflows/stage-product-image-pipeline.yml": "frontend",
    ".github/workflows/stage-typography-hierarchy.yml": "frontend",
    ".github/workflows/stage-ui1-interaction-dimming.yml": "frontend",
    ".github/workflows/stage-ui10-buyer-modal-lifecycle.yml": "frontend",
    ".github/workflows/stage-ui11-seller-identity-fallback.yml": "frontend",
    ".github/workflows/stage-ui2-order-presentation.yml": "frontend",
    ".github/workflows/stage-ui3-pdp-trust-data.yml": "frontend",
    ".github/workflows/stage-ui4-selected-color-ring.yml": "frontend",
    ".github/workflows/stage-ui5-checkout-payment-clarity.yml": "frontend",
    ".github/workflows/stage-ui6-seller-keyboard-safety.yml": "frontend",
    ".github/workflows/stage-ui7-tap-feedback-integrity.yml": "frontend",
    ".github/workflows/stage-ui8-buyer-notification-preference.yml": "frontend",
    ".github/workflows/stage-ui9-share-sheet-lifecycle.yml": "frontend",
    ".github/workflows/stage17-7-supabase-hardening.yml": "core"
  }
}
```

Reason for `stage-p3-1-platega-provider-core.yml = manual-historical`: that workflow still invokes P3.2-era assertions around `dz_subscription_checkout.py`, while the current P3.6 topology explicitly requires that legacy checkout file to remain retired. Current permanent payment authority stays with the already-green modern P3.6/17.x checks in `dz-regression.yml`.

- [ ] Write `tests/unit/test_ci1_workflow_contract.py` first. Use `unittest` + `tempfile` only. Test:
  - manual `workflow_dispatch` recognition;
  - top-level `pull_request` recognition;
  - top-level `push` recognition;
  - canonical validation rejects missing dispatch;
  - canonical validation rejects automatic push;
  - canonical validation rejects more than one combined browser-install command;
  - canonical validation requires one `required` job named `DZ CI Required`;
  - historical validation rejects automatic push/PR;
  - inventory validation rejects an unowned workflow.

- [ ] Run the unit file and confirm RED before creating the implementation script.

- [ ] Implement `scripts/ci1_workflow_contract.py` with only `argparse`, `json`, `pathlib`, `re`, and `sys`. Parse the top-level `on:` block by indentation/text rather than relying on a YAML package.

Required functions:

```python
def automatic_triggers(text: str) -> set[str]: ...
def validate_canonical(text: str) -> list[str]: ...
def validate_historical(text: str) -> list[str]: ...
def validate_inventory(root: pathlib.Path, ownership: dict) -> list[str]: ...
```

Canonical assertions:
- workflow name `DZ CI Required`;
- `pull_request` to `main`;
- `workflow_dispatch` present;
- no automatic `push`;
- exactly one job key `required`;
- job visible name `DZ CI Required`;
- `concurrency` and `cancel-in-progress: true`;
- `id: scope`;
- references both `steps.scope.outputs.backend` and `.frontend`;
- contains both `--project=chromium-mobile` and `--project=webkit-iphone`;
- contains exactly one `npx playwright install --with-deps chromium webkit`;
- invokes `python scripts/ci1_workflow_contract.py` inside Core.

Historical assertions:
- `workflow_dispatch` present;
- no top-level `pull_request`;
- no top-level `push`.

Inventory assertion:
- actual `.github/workflows/*.yml` set equals canonical + all ownership keys exactly.

CLI modes:

```text
python scripts/ci1_workflow_contract.py
python scripts/ci1_workflow_contract.py --canonical-only
python scripts/ci1_workflow_contract.py --historical-only
```

Success output: `CI1_WORKFLOW_CONTRACT_OK`; failures are all printed and return exit 1.

- [ ] Run unit tests GREEN.
- [ ] Run the full repository contract and confirm RED before migration, because the current workflows still have automatic fan-out.
- [ ] Commit: `test: define CI-1 workflow ownership contract`.

---

## Task 3 — Convert `dz-regression.yml` to the single canonical required job

**Modify:** `.github/workflows/dz-regression.yml`

Do not rewrite the existing permanent Core regression logic. Preserve its current 43 regression/security/syntax checks unless a line becomes an exact duplicate of a newly absorbed durable check.

- [ ] Replace the workflow shell with:

```yaml
name: DZ CI Required

on:
  pull_request:
    branches:
      - main
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: dz-ci-required-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  required:
    name: DZ CI Required
    runs-on: ubuntu-latest
    timeout-minutes: 25
```

- [ ] Make checkout full-history and exact-head:

```yaml
      - name: Checkout
        uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha || github.sha }}
          fetch-depth: 0
```

Full history is mandatory because the Stage 17.7 hardening guard discovers its permanent SQL boundary from git history.

- [ ] Add scope classification immediately after Python setup and before heavy dependencies:

```yaml
      - name: Classify CI scope
        id: scope
        shell: bash
        run: |
          if [ "${{ github.event_name }}" = "pull_request" ]; then
            BASE_SHA="${{ github.event.pull_request.base.sha }}"
          else
            BASE_SHA="$(git rev-parse HEAD^)"
          fi
          git diff --name-only "$BASE_SHA" HEAD > /tmp/ci1-changed-files.txt
          cat /tmp/ci1-changed-files.txt
          python scripts/ci1_scope.py /tmp/ci1-changed-files.txt >> "$GITHUB_OUTPUT"
          git diff --check "$BASE_SHA" HEAD
```

- [ ] Keep Python 3.11 and Node 24 setup in the same job.

- [ ] Add CI self-protection to Core:

```yaml
      - name: CI-1 topology contracts
        run: |
          python tests/unit/test_ci1_scope.py
          python tests/unit/test_ci1_workflow_contract.py
          python scripts/ci1_workflow_contract.py
```

- [ ] Absorb the two durable, lightweight currently separate checks into Core:

```yaml
      - name: Bank review native support authority
        run: python scripts/stage_p2_5a_bank_review_native_support_regression_check.py

      - name: Stage 17.7 Supabase hardening authority
        run: python scripts/stage17_7_supabase_hardening_regression_check.py
```

Do not add legacy P3.1/P3.2/P3.3 workflow scripts to Core. The existing modern permanent `stage_p3_6_telegram_stars_regression_check.py`, Stage 17 payment/security checks, payment readiness and API hardening already present in `dz-regression.yml` remain the current payment authority.

### Backend / Security phase

Every step below has:

```yaml
if: steps.scope.outputs.backend == 'true'
```

- [ ] Install backend contract dependencies once:

```yaml
      - name: Install backend contract dependencies
        if: steps.scope.outputs.backend == 'true'
        run: python -m pip install -r requirements-contract.txt
```

`requirements-contract.txt` is required because it inherits `requirements-dev.txt` and adds Schemathesis used by the OpenAPI contract suite.

- [ ] Run this exact dependency-heavy pytest union, derived from the currently automatic FastAPI, brand and Product Color Media gates:

```yaml
      - name: Backend focused pytest regression
        if: steps.scope.outputs.backend == 'true'
        run: >-
          python -m pytest -q
          tests/backend/test_fastapi_final_cutover_authority.py
          tests/backend/test_fastapi_foundation.py
          tests/backend/test_fastapi_f62d.py
          tests/backend/test_fastapi_cutover_runtime.py
          tests/backend/test_fastapi_production_cutover_preflight.py
          tests/backend/test_fastapi_production_cutover_cli.py
          tests/backend/test_fastapi_cutover_readiness.py
          tests/backend/test_platega_reconciliation_health.py
          tests/backend/test_fastapi_http_policy_brand.py
          tests/backend/test_fastapi_observability.py
          tests/backend/test_product_media_policy.py
          tests/backend/test_product_media_final_polish.py
          tests/backend/test_product_color_media.py
          tests/backend/test_product_color_media_delete_safety.py
          tests/backend/test_fastapi_product_mutation_service.py
          tests/backend/test_fastapi_media_service.py
          tests/backend/test_fastapi_media_mutations.py
          tests/backend/test_fastapi_media_inspection.py
          tests/backend/test_fastapi_safe_reads.py
          tests/backend/test_fastapi_order_mutation_service.py
          tests/backend/test_openapi_contract.py
          tests/backend/test_schemathesis_contract.py
```

Do not broaden to all of `tests/backend`; CI-1 preserves the known automatic suite and avoids silently adding environment-dependent tests.

### Frontend Cross-Browser phase

Every step below has:

```yaml
if: steps.scope.outputs.frontend == 'true'
```

- [ ] Run source/unit contracts before browser installation:

```yaml
      - name: Frontend source and unit contracts
        if: steps.scope.outputs.frontend == 'true'
        run: |
          node --test tests/unit/dz-typography-polish.test.js tests/unit/seller-image-pipeline.test.js
          node scripts/ui6_seller_keyboard_safety_contract.js
          node scripts/ui7_tap_feedback_integrity_contract.js
          node tests/ui9-share-sheet-lifecycle.contract.cjs
          python scripts/stage_ui8_buyer_notification_preference_regression_check.py
```

- [ ] Install frontend tooling once:

```yaml
      - name: Install frontend tooling
        if: steps.scope.outputs.frontend == 'true'
        run: npm ci
```

- [ ] Install both canonical browsers exactly once:

```yaml
      - name: Install canonical mobile browsers
        if: steps.scope.outputs.frontend == 'true'
        run: npx playwright install --with-deps chromium webkit
```

- [ ] Run the canonical Chromium suite in one command:

```yaml
      - name: Canonical Chromium regression
        if: steps.scope.outputs.frontend == 'true'
        run: >-
          npx playwright test
          tests/e2e/buyer-journey.spec.js
          tests/e2e/seller-journey.spec.js
          tests/e2e/buyer-trust-conversion.spec.js
          tests/e2e/pdp-trust-panel-integrity.spec.js
          tests/e2e/product-page-post-merge-polish.spec.js
          tests/e2e/product-page-telegram-native.spec.js
          tests/e2e/product-color-media.spec.js
          tests/e2e/product-media-final-polish.spec.js
          tests/e2e/seller-image-pipeline.spec.js
          tests/e2e/catalog-card-geometry.spec.js
          tests/e2e/interaction-dimming-integrity.spec.js
          tests/e2e/order-presentation-integrity.spec.js
          tests/e2e/orders-recovery.spec.js
          tests/e2e/seller-keyboard-safety.spec.js
          tests/e2e/tap-feedback-integrity.spec.js
          tests/e2e/buyer-notification-preference.spec.js
          tests/e2e/ui9-share-sheet-lifecycle.spec.js
          tests/e2e/ui10-buyer-modal-lifecycle.spec.js
          tests/e2e/ui11-seller-identity-fallback.spec.js
          --project=chromium-mobile
```

- [ ] Run the canonical WebKit suite sequentially in the same job:

```yaml
      - name: Canonical iPhone WebKit regression
        if: steps.scope.outputs.frontend == 'true'
        run: >-
          npx playwright test
          tests/e2e/buyer-trust-conversion.spec.js
          tests/e2e/pdp-trust-panel-integrity.spec.js
          tests/e2e/product-page-post-merge-polish.spec.js
          tests/e2e/product-page-telegram-native.spec.js
          tests/e2e/catalog-card-geometry.spec.js
          tests/e2e/interaction-dimming-integrity.spec.js
          tests/e2e/order-presentation-integrity.spec.js
          tests/e2e/orders-recovery.spec.js
          tests/e2e/seller-keyboard-safety.spec.js
          tests/e2e/tap-feedback-integrity.spec.js
          tests/e2e/buyer-notification-preference.spec.js
          tests/e2e/ui9-share-sheet-lifecycle.spec.js
          tests/e2e/ui10-buyer-modal-lifecycle.spec.js
          tests/e2e/ui11-seller-identity-fallback.spec.js
          --project=webkit-iphone
```

- [ ] Add failure-only diagnostics:

```yaml
      - name: Upload frontend diagnostics
        if: failure() && steps.scope.outputs.frontend == 'true'
        uses: actions/upload-artifact@v4
        with:
          name: ci1-frontend-diagnostics-${{ github.run_attempt }}
          path: |
            test-results/
            playwright-report/
          if-no-files-found: warn
          retention-days: 7
```

- [ ] Run `python scripts/ci1_workflow_contract.py --canonical-only` locally and require GREEN.
- [ ] Do not run GitHub Actions.
- [ ] Commit: `ci: consolidate canonical DZ required gate`.

---

## Task 4 — Demote the 23 closed workflows to manual historical gates

**Modify trigger block only** in:

1. `.github/workflows/fastapi-production-cutover-verification.yml`
2. `.github/workflows/stage-buyer-trust-conversion.yml`
3. `.github/workflows/stage-catalog-card-geometry.yml`
4. `.github/workflows/stage-dz-brand-cutover-fastapi-runtime.yml`
5. `.github/workflows/stage-orders-recovery.yml`
6. `.github/workflows/stage-p2-5a-bank-review-native-support.yml`
7. `.github/workflows/stage-p3-1-platega-provider-core.yml`
8. `.github/workflows/stage-pdp-post-merge-polish.yml`
9. `.github/workflows/stage-product-color-media.yml`
10. `.github/workflows/stage-product-image-pipeline.yml`
11. `.github/workflows/stage-typography-hierarchy.yml`
12. `.github/workflows/stage-ui1-interaction-dimming.yml`
13. `.github/workflows/stage-ui10-buyer-modal-lifecycle.yml`
14. `.github/workflows/stage-ui11-seller-identity-fallback.yml`
15. `.github/workflows/stage-ui2-order-presentation.yml`
16. `.github/workflows/stage-ui3-pdp-trust-data.yml`
17. `.github/workflows/stage-ui4-selected-color-ring.yml`
18. `.github/workflows/stage-ui5-checkout-payment-clarity.yml`
19. `.github/workflows/stage-ui6-seller-keyboard-safety.yml`
20. `.github/workflows/stage-ui7-tap-feedback-integrity.yml`
21. `.github/workflows/stage-ui8-buyer-notification-preference.yml`
22. `.github/workflows/stage-ui9-share-sheet-lifecycle.yml`
23. `.github/workflows/stage17-7-supabase-hardening.yml`

- [ ] For each file replace the complete automatic trigger block with exactly:

```yaml
on:
  workflow_dispatch:
```

- [ ] Do not rename workflow names, jobs, test commands, timeouts or diagnostics.
- [ ] Run `python scripts/ci1_workflow_contract.py` and require `CI1_WORKFLOW_CONTRACT_OK`.
- [ ] Run `git diff --check`.
- [ ] Review every one of the 23 file diffs; each must change only the `on:` block. Any job-body diff is a stop condition.
- [ ] Commit: `ci: demote closed Stage workflows to manual gates`.

---

## Task 5 — Zero-Actions verification and implementation freeze

Use an implementation branch outside `stage/**`, specifically `ci/ci1-actions-budget-gate-consolidation`, based on the approved design head/main as resolved at execution time. Do not open a PR yet.

- [ ] Run all CI-1 dependency-free tests locally:

```bash
python tests/unit/test_ci1_scope.py
python tests/unit/test_ci1_workflow_contract.py
python scripts/ci1_workflow_contract.py
python -m json.tool tooling/ci1-coverage-ownership.json > /dev/null
python -m py_compile scripts/ci1_scope.py scripts/ci1_workflow_contract.py
node --check scripts/ui6_seller_keyboard_safety_contract.js
node --check scripts/ui7_tap_feedback_integrity_contract.js
node --check tests/ui9-share-sheet-lifecycle.contract.cjs
git diff --check main...HEAD
```

- [ ] Run the lightweight permanent authority checks already expected in Core, including:

```bash
python scripts/dependency_lock_check.py
node scripts/release_security_gate_frontend_check.js
python scripts/stage17_3_permanent_security_gate_regression_check.py
python scripts/stage17_2_seller_admin_authority_regression_check.py
python scripts/payment_readiness_regression_check.py
python scripts/stage_p2_4_api_surface_hardening_regression_check.py
python scripts/stage_p2_5a_bank_review_native_support_regression_check.py
python scripts/stage17_7_supabase_hardening_regression_check.py
python scripts/stage_p3_6_telegram_stars_regression_check.py
```

Do not run the superseded historical P3.2 checkout contract as a permanent check.

- [ ] If local Python dependencies are already available, run the exact Backend pytest union from Task 3. If they are not installed, do not modify production manifests and do not claim backend runtime verification; record that this dependency-heavy phase awaits the first real canonical runner.

- [ ] If local Playwright browsers are already installed, run the canonical Chromium/WebKit commands from Task 3. If they are not available, do not download large browser packages merely to simulate Actions while preserving local resource limits unless explicitly agreed; static/source verification remains the pre-quota gate.

- [ ] Verify classifier routing explicitly:

```bash
printf 'docs/readme.md\n' > /tmp/ci1-docs.txt
python scripts/ci1_scope.py /tmp/ci1-docs.txt
printf 'webapp/js/marketplace-app.js\n' > /tmp/ci1-frontend.txt
python scripts/ci1_scope.py /tmp/ci1-frontend.txt
printf 'bot/fastapi_server.py\n' > /tmp/ci1-backend.txt
python scripts/ci1_scope.py /tmp/ci1-backend.txt
printf '.github/workflows/dz-regression.yml\n' > /tmp/ci1-self.txt
python scripts/ci1_scope.py /tmp/ci1-self.txt
```

Expected routing:
- docs: both false;
- frontend file: frontend true only;
- backend file: backend true only;
- workflow file: both true.

- [ ] Confirm via GitHub read-only Actions API that `ci/ci1-actions-budget-gate-consolidation` has zero automatically started workflow runs before PR creation.

- [ ] Final diff allowlist before PR:
  - `.github/workflows/**`;
  - `scripts/ci1_scope.py`;
  - `scripts/ci1_workflow_contract.py`;
  - `tests/unit/test_ci1_scope.py`;
  - `tests/unit/test_ci1_workflow_contract.py`;
  - `tooling/ci1-coverage-ownership.json`;
  - CI-1 design/plan docs.

Any `webapp/**`, `bot/**`, `sql/**`, dependency manifest, Playwright config or UI-12 runtime diff is a stop condition.

---

## Task 6 — First real runner verification, integration, report

Start only when GitHub-hosted runner execution is available again. Before creating a PR, read Actions usage/billing. If jobs still fail before `Set up job`, classify it as account/runner execution state and stop; do not alter product or CI logic to mask billing state.

- [ ] Create one CI-1 PR to `main` from `ci/ci1-actions-budget-gate-consolidation`.

Because the PR changes `.github/workflows/**`, scope classification must return backend=true and frontend=true, deliberately exercising all logical phases.

Expected automatic GitHub topology:
- one workflow: `DZ CI Required`;
- one GitHub-hosted job: `DZ CI Required`;
- zero automatic runs from the 23 historical workflows;
- Vercel remains independent and is not counted as a GitHub-hosted Actions job.

- [ ] Verify the exact final-head run:
  - Core GREEN;
  - Backend/Security GREEN;
  - exactly one combined browser-install step;
  - Chromium GREEN;
  - iPhone WebKit GREEN;
  - historical workflow fan-out absent.

A real test failure is debugged at its owning contract; do not restore the old matrix as a workaround.

- [ ] Measure CI cost from the real single job:
  - record `started_at` and `completed_at`;
  - calculate raw seconds;
  - calculate approximate billed minutes as `ceil(raw_seconds / 60)` for the one Linux job;
  - compare to the observed UI-11 baseline of approximately 43 billed minutes;
  - calculate percentage reduction as `(43 - new_minutes) / 43 * 100`.

The design target for a typical frontend-only run is about 5–10 billed minutes. The CI-1 self-test PR intentionally runs both Backend and Frontend because it changes workflow files, so its measured all-scope result may be higher. Success requires a material reduction from 43; optimization beyond that must be based on measured step timings, not guesses.

- [ ] Before merge, review every changed file, run/confirm `git diff --check main...HEAD`, and confirm CI-only scope.
- [ ] Merge only after the exact final head is GREEN.

- [ ] Create `STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md` after the real run. It must state concrete observed values, not template placeholders, and contain:
  - **Changed:** canonical single-job gate, conditional phases, 23 manual historical workflows, new classifier/topology contracts;
  - **Verified:** static contract results, Core result, Backend result, Chromium result, WebKit result, absence of historical fan-out, Vercel behavior;
  - **CI usage:** old ~43-minute baseline, exact new raw runtime, exact approximate billed minutes, calculated reduction percentage;
  - **Risks closed:** fan-out, repeated browser installs, per-job rounding amplification, unstable required-check identity, hidden workflow ownership drift;
  - **Remaining:** branch-protection state and UI-12 status;
  - **Next Stage:** resume UI-12 integration using the bounded gate model.

- [ ] Branch protection is a post-proof follow-up only. If repository permissions allow it after the check name is proven stable, require only `DZ CI Required` on `main`. If permissions do not allow that write, record the exact manual follow-up in the Stage report and do not claim it is configured.

- [ ] Resume UI-12 separately after CI-1 is merged. Update/rebase the UI-12 branch onto new `main`, add the UI-12 haptic E2E contract to canonical frontend coverage as part of UI-12 integration, and verify UI-12 without reactivating historical fan-out.

---

## Plan self-review result

This plan is ready for implementation only if all statements below remain true at execution start:

1. `main` still contains the same 24 workflow files; if not, re-run read-only inventory and update ownership before editing triggers.
2. UI-12 remains open/unmerged and is not mixed into CI-1.
3. `dz-regression.yml` remains the current permanent security/regression authority and its existing modern P3.6/Stage 17 checks are preserved.
4. The historical P3.1 workflow remains manual-only; its superseded P3.2 checkout assertions are not promoted into permanent CI.
5. `requirements-contract.txt` remains the dependency source for the union containing Schemathesis tests.
6. Canonical checkout remains `fetch-depth: 0` for Stage 17.7 git-history checks.
7. One workflow/job name remains exactly `DZ CI Required`, with no workflow-level `paths` and no automatic push trigger.
8. Browser install count remains exactly one combined Chromium+WebKit command per canonical run.
9. No product/runtime/schema files are included in the CI-1 diff.
10. No GitHub-hosted runner is intentionally started before Actions allowance is available.
