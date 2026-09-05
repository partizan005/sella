# DZ CI-1 Actions Budget & Gate Consolidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current automatic GitHub Actions fan-out with one stable required CI job that preserves security/backend/frontend coverage while reducing billed Actions minutes and keeping closed Stage workflows available manually.

**Architecture:** Reuse `.github/workflows/dz-regression.yml` as the single automatic PR workflow and rename its visible check to `DZ CI Required`. The job always runs the existing lightweight Core gate, classifies changed files with a dependency-free Python helper, then conditionally runs a consolidated Backend/Security phase and/or one sequential Chromium+WebKit Frontend phase. All other closed Stage workflows remain in the repository but become `workflow_dispatch`-only historical regression gates.

**Tech Stack:** GitHub Actions YAML, Python 3.11 stdlib, Node.js 22, Playwright 1.62.1, pytest via `requirements-dev.txt`, existing DZ regression scripts/tests.

**Spec:** `docs/superpowers/specs/2026-09-06-dz-ci1-actions-budget-gate-consolidation-design.md`

## Global Constraints

- Do not change application runtime behavior, database schema, SQL, Supabase policies, Vercel runtime code, or payment logic in CI-1.
- Do not merge UI-12 as part of CI-1.
- Do not require paid GitHub Actions usage.
- Do not delete closed Stage tests or historical workflows.
- Keep server authorization, seller/admin authority, payment authority, Supabase hardening, dependency integrity, buyer/seller journeys, and WebKit-sensitive interaction behavior covered.
- Intermediate development commits must not automatically trigger the old Stage matrix.
- The canonical PR check must have one stable required job name: `DZ CI Required`.
- The canonical workflow must have no `paths` filter at workflow level, so the required check always exists for a PR to `main`.
- Browser installation must occur at most once per canonical CI run: `npx playwright install --with-deps chromium webkit`.
- Do not create the CI-1 PR while GitHub-hosted Actions allowance remains exhausted; finish static/local verification first.

---

## File Structure

### Create
- `scripts/ci1_scope.py` — pure-stdlib path classifier returning `backend=true|false` and `frontend=true|false`.
- `tests/unit/test_ci1_scope.py` — deterministic classifier tests; no pytest dependency.
- `tooling/ci1-coverage-ownership.json` — machine-readable ownership map for every workflow currently in `main`.
- `scripts/ci1_workflow_contract.py` — static CI architecture contract; verifies canonical trigger/job shape, manual-only historical workflows, coverage inventory, concurrency, and single browser-install ownership.
- `tests/unit/test_ci1_workflow_contract.py` — unit tests for the static contract helpers using temporary fixture text.
- `STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md` — created only after the first real runner verification is complete.

### Modify
- `.github/workflows/dz-regression.yml` — becomes the single automatic `DZ CI Required` PR workflow with Core + conditional Backend/Security + conditional Frontend Cross-Browser phases in one job.
- The 23 closed historical workflows listed in Task 4 — trigger-only change to `workflow_dispatch`; their jobs/test bodies stay intact.

### Explicitly not touched
- `webapp/**`
- `bot/**`
- `sql/**`
- `requirements*.txt`
- `package*.json`
- `playwright.config.js`
- existing test/spec bodies
- UI-12 branch files

---

### Task 1: Add deterministic CI scope classification

**Files:**
- Create: `tests/unit/test_ci1_scope.py`
- Create: `scripts/ci1_scope.py`

**Interfaces:**
- Consumes: newline-delimited repository-relative changed paths.
- Produces: `classify_paths(paths: Iterable[str]) -> dict[str, bool]` with keys `backend`, `frontend`; CLI prints `backend=true|false` and `frontend=true|false`, one per line, suitable for `$GITHUB_OUTPUT`.

- [ ] **Step 1: Write the failing classifier tests**

Create `tests/unit/test_ci1_scope.py` with these cases:

```python
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ci1_scope.py"


class CI1ScopeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ci1_scope", MODULE_PATH)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def assert_scope(self, paths, *, backend, frontend):
        self.assertEqual(
            self.module.classify_paths(paths),
            {"backend": backend, "frontend": frontend},
        )

    def test_docs_only_is_core_only(self):
        self.assert_scope(["README.md", "docs/notes.md"], backend=False, frontend=False)

    def test_frontend_scope(self):
        self.assert_scope(
            ["webapp/js/marketplace-app.js", "package-lock.json"],
            backend=False,
            frontend=True,
        )

    def test_backend_scope(self):
        self.assert_scope(
            ["bot/fastapi_server.py", "tests/backend/test_fastapi_foundation.py"],
            backend=True,
            frontend=False,
        )

    def test_sql_and_requirements_are_backend(self):
        self.assert_scope(
            ["sql/20260902_stage_product_color_media.sql", "requirements-dev.txt"],
            backend=True,
            frontend=False,
        )

    def test_ui_contract_scripts_are_frontend(self):
        self.assert_scope(
            ["scripts/ui7_tap_feedback_integrity_contract.js", "scripts/stage_ui8_buyer_notification_preference_regression_check.py"],
            backend=False,
            frontend=True,
        )

    def test_security_and_payment_scripts_are_backend(self):
        self.assert_scope(
            ["scripts/stage17_3_permanent_security_gate_regression_check.py", "scripts/stage_p3_3_platega_callback_entitlement_regression_check.py"],
            backend=True,
            frontend=False,
        )

    def test_workflow_change_self_tests_both_heavy_phases(self):
        self.assert_scope(
            [".github/workflows/dz-regression.yml"],
            backend=True,
            frontend=True,
        )

    def test_mixed_scope(self):
        self.assert_scope(
            ["webapp/index.html", "bot/api_server.py"],
            backend=True,
            frontend=True,
        )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test and verify RED**

Run:

```bash
python tests/unit/test_ci1_scope.py
```

Expected: FAIL because `scripts/ci1_scope.py` does not exist.

- [ ] **Step 3: Implement the minimal dependency-free classifier**

Create `scripts/ci1_scope.py` with these exact ownership rules:

```python
from __future__ import annotations

from collections.abc import Iterable
import pathlib
import sys


BACKEND_PREFIXES = (
    "bot/",
    "tests/backend/",
    "openapi/",
    "tooling/",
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
    "stage17_2",
    "stage17_3",
    "stage17_7",
    "stage17_8",
    "stage_p2_4",
    "stage_p2_5a",
    "stage_p3_",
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


def classify_paths(paths: Iterable[str]) -> dict[str, bool]:
    backend = False
    frontend = False
    for raw in paths:
        path = str(raw).strip().replace("\\", "/")
        if not path:
            continue
        if path.startswith(".github/workflows/"):
            backend = True
            frontend = True
        if path.startswith(BACKEND_PREFIXES) or path.startswith("requirements"):
            backend = True
        if path.startswith(FRONTEND_PREFIXES) or path in {
            "package.json",
            "package-lock.json",
            "playwright.config.js",
        }:
            frontend = True
        if path.startswith("scripts/"):
            name = pathlib.PurePosixPath(path).name.lower()
            if any(marker in name for marker in BACKEND_SCRIPT_MARKERS):
                backend = True
            if any(marker in name for marker in FRONTEND_SCRIPT_MARKERS):
                frontend = True
    return {"backend": backend, "frontend": frontend}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: ci1_scope.py <changed-files.txt>", file=sys.stderr)
        return 2
    paths = pathlib.Path(argv[1]).read_text(encoding="utf-8").splitlines()
    scope = classify_paths(paths)
    print(f"backend={'true' if scope['backend'] else 'false'}")
    print(f"frontend={'true' if scope['frontend'] else 'false'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
```

- [ ] **Step 4: Verify GREEN and CLI output**

Run:

```bash
python tests/unit/test_ci1_scope.py
printf '.github/workflows/dz-regression.yml\n' > /tmp/ci1-changed.txt
python scripts/ci1_scope.py /tmp/ci1-changed.txt
```

Expected:

```text
........
OK
backend=true
frontend=true
```

- [ ] **Step 5: Commit**

```bash
git add scripts/ci1_scope.py tests/unit/test_ci1_scope.py
git commit -m "test: add CI-1 scope classifier"
```

---

### Task 2: Make workflow ownership machine-verifiable

**Files:**
- Create: `tooling/ci1-coverage-ownership.json`
- Create: `tests/unit/test_ci1_workflow_contract.py`
- Create: `scripts/ci1_workflow_contract.py`

**Interfaces:**
- Consumes: repository root and `tooling/ci1-coverage-ownership.json`.
- Produces: exit 0 only when the canonical workflow shape and the historical-workflow trigger policy match the approved CI-1 design.
- CLI modes: default full check, `--canonical-only`, `--historical-only`.

- [ ] **Step 1: Create the exact workflow ownership inventory**

Create `tooling/ci1-coverage-ownership.json` with `canonical_workflow` set to `.github/workflows/dz-regression.yml` and these 23 historical entries:

```json
{
  "canonical_workflow": ".github/workflows/dz-regression.yml",
  "historical_workflows": {
    ".github/workflows/fastapi-production-cutover-verification.yml": "backend",
    ".github/workflows/stage-buyer-trust-conversion.yml": "frontend",
    ".github/workflows/stage-catalog-card-geometry.yml": "frontend",
    ".github/workflows/stage-dz-brand-cutover-fastapi-runtime.yml": "backend",
    ".github/workflows/stage-orders-recovery.yml": "frontend",
    ".github/workflows/stage-p2-5a-bank-review-native-support.yml": "backend",
    ".github/workflows/stage-p3-1-platega-provider-core.yml": "backend",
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
    ".github/workflows/stage17-7-supabase-hardening.yml": "backend"
  }
}
```

The workflow set must equal the 24 workflow files currently present in `main`; CI-1 may not silently omit an existing workflow from ownership.

- [ ] **Step 2: Write unit tests for trigger parsing and architecture checks**

Create `tests/unit/test_ci1_workflow_contract.py` using `tempfile.TemporaryDirectory()` to verify:
- `workflow_dispatch:` is recognized as manual capability;
- `pull_request:` and `push:` are recognized as automatic triggers;
- canonical validation rejects a missing `workflow_dispatch`;
- canonical validation rejects a `push:` trigger;
- canonical validation rejects more than one `playwright install --with-deps chromium webkit` occurrence;
- historical validation rejects `pull_request:` or `push:`.

Run:

```bash
python tests/unit/test_ci1_workflow_contract.py
```

Expected: RED because `scripts/ci1_workflow_contract.py` does not exist.

- [ ] **Step 3: Implement the static contract script**

`ci1_workflow_contract.py` must use only `json`, `pathlib`, `argparse`, and `sys`. It must expose:

```python
def automatic_triggers(text: str) -> set[str]: ...
def validate_canonical(text: str) -> list[str]: ...
def validate_historical(text: str) -> list[str]: ...
def validate_inventory(root: pathlib.Path, ownership: dict) -> list[str]: ...
```

Canonical assertions:
- contains `name: DZ CI Required`;
- contains `pull_request:` with `main`;
- contains `workflow_dispatch:`;
- does not contain a top-level `push:` trigger;
- contains `jobs:` and one canonical job key `required:`;
- contains `name: DZ CI Required` under that job;
- contains `concurrency:` and `cancel-in-progress: true`;
- contains `id: scope`;
- contains conditional references to `steps.scope.outputs.backend` and `steps.scope.outputs.frontend`;
- contains Chromium and WebKit project names;
- contains exactly one `npx playwright install --with-deps chromium webkit`;
- contains `python scripts/ci1_workflow_contract.py` so CI protects its own topology.

Historical assertions:
- contains `workflow_dispatch:`;
- does not contain top-level `pull_request:`;
- does not contain top-level `push:`.

Inventory assertion:
- glob `.github/workflows/*.yml` and require exact equality with `{canonical_workflow} ∪ historical_workflows.keys()`.

CLI behavior:

```text
python scripts/ci1_workflow_contract.py --canonical-only
python scripts/ci1_workflow_contract.py --historical-only
python scripts/ci1_workflow_contract.py
```

On failure print every violation and exit 1; on success print `CI1_WORKFLOW_CONTRACT_OK`.

- [ ] **Step 4: Verify unit GREEN but repository contract RED before migration**

Run:

```bash
python tests/unit/test_ci1_workflow_contract.py
python scripts/ci1_workflow_contract.py
```

Expected:
- unit tests: PASS;
- repository contract: FAIL because the canonical workflow is not yet converted and historical workflows still have automatic triggers.

- [ ] **Step 5: Commit**

```bash
git add tooling/ci1-coverage-ownership.json scripts/ci1_workflow_contract.py tests/unit/test_ci1_workflow_contract.py
git commit -m "test: define CI-1 workflow ownership contract"
```

---

### Task 3: Convert `dz-regression.yml` into the single canonical required job

**Files:**
- Modify: `.github/workflows/dz-regression.yml`

**Interfaces:**
- Consumes: `scripts/ci1_scope.py`, current Core regression commands already present in `dz-regression.yml`, `requirements-dev.txt`, existing backend tests, existing Playwright specs.
- Produces: one PR workflow named `DZ CI Required` with one job also named `DZ CI Required`.

- [ ] **Step 1: Change only the workflow shell first**

Replace the current broad `push`/`pull_request` header with:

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
    timeout-minutes: 20
```

Keep the existing Core regression steps from the current `dz-regression.yml` in this same job. Do not split Core into multiple jobs.

- [ ] **Step 2: Add stable checkout and changed-file classification before Core**

Checkout must use the PR head and full history so Stage 17.7 and diff-based checks retain their git history boundary:

```yaml
      - name: Checkout
        uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha || github.sha }}
          fetch-depth: 0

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

Keep Python 3.11 and Node 24 setup already used by the Core gate. Do not introduce a second setup job.

- [ ] **Step 3: Add CI-1 self-contracts to Core**

Before heavy dependency installation, add:

```yaml
      - name: CI-1 topology contracts
        run: |
          python tests/unit/test_ci1_scope.py
          python tests/unit/test_ci1_workflow_contract.py
          python scripts/ci1_workflow_contract.py
```

Also absorb these lightweight permanent checks so their old workflows can become manual without losing automatic authority coverage:

```yaml
      - name: Bank review native support authority
        run: python scripts/stage_p2_5a_bank_review_native_support_regression_check.py

      - name: Stage 17.7 Supabase hardening authority
        run: python scripts/stage17_7_supabase_hardening_regression_check.py
```

The existing `DZ Regression Gate` 43 script/syntax checks stay in Core unchanged unless a command is an exact duplicate of one of these newly added lines.

- [ ] **Step 4: Append one conditional Backend / Security phase**

All backend steps use:

```yaml
        if: steps.scope.outputs.backend == 'true'
```

Install dependencies exactly once:

```yaml
      - name: Install backend test dependencies
        if: steps.scope.outputs.backend == 'true'
        run: python -m pip install -r requirements-dev.txt
```

Run the payment/static authority bundle:

```yaml
      - name: Backend payment and API authority contracts
        if: steps.scope.outputs.backend == 'true'
        run: |
          python scripts/stage_p3_1_platega_provider_core_regression_check.py
          python scripts/stage_p3_2_payment_order_authority_regression_check.py
          python scripts/stage_p3_3_platega_callback_entitlement_regression_check.py
          python scripts/stage_p3_4r_runtime_topology_correction_regression_check.py
```

Run the exact union of dependency-heavy tests currently owned by automatic FastAPI/Brand/Product Media workflows:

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

Do not broaden this to `pytest tests/backend` in CI-1; the exact union avoids accidentally pulling live/environment-dependent tests that were not part of the current automatic gates.

- [ ] **Step 5: Append one conditional Frontend Cross-Browser phase**

Every frontend step uses:

```yaml
        if: steps.scope.outputs.frontend == 'true'
```

Run source/unit contracts before browser installation:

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

Install frontend dependencies and both browsers exactly once:

```yaml
      - name: Install frontend tooling
        if: steps.scope.outputs.frontend == 'true'
        run: npm ci

      - name: Install canonical mobile browsers
        if: steps.scope.outputs.frontend == 'true'
        run: npx playwright install --with-deps chromium webkit
```

Run the canonical Chromium suite:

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

Run the WebKit subset that protects known iPhone/WebKit-sensitive lifecycle, geometry, checkout, tap, notification, keyboard and identity behavior:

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

Upload diagnostics only on frontend failure:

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

- [ ] **Step 6: Verify canonical-only static contract GREEN**

Run:

```bash
python scripts/ci1_workflow_contract.py --canonical-only
```

Expected: `CI1_WORKFLOW_CONTRACT_OK`.

Do not run GitHub Actions.

- [ ] **Step 7: Commit**

```bash
git add .github/workflows/dz-regression.yml
git commit -m "ci: consolidate canonical DZ required gate"
```

---

### Task 4: Demote all 23 closed Stage workflows to manual historical gates

**Files:**
- Modify trigger block only in:
  - `.github/workflows/fastapi-production-cutover-verification.yml`
  - `.github/workflows/stage-buyer-trust-conversion.yml`
  - `.github/workflows/stage-catalog-card-geometry.yml`
  - `.github/workflows/stage-dz-brand-cutover-fastapi-runtime.yml`
  - `.github/workflows/stage-orders-recovery.yml`
  - `.github/workflows/stage-p2-5a-bank-review-native-support.yml`
  - `.github/workflows/stage-p3-1-platega-provider-core.yml`
  - `.github/workflows/stage-pdp-post-merge-polish.yml`
  - `.github/workflows/stage-product-color-media.yml`
  - `.github/workflows/stage-product-image-pipeline.yml`
  - `.github/workflows/stage-typography-hierarchy.yml`
  - `.github/workflows/stage-ui1-interaction-dimming.yml`
  - `.github/workflows/stage-ui10-buyer-modal-lifecycle.yml`
  - `.github/workflows/stage-ui11-seller-identity-fallback.yml`
  - `.github/workflows/stage-ui2-order-presentation.yml`
  - `.github/workflows/stage-ui3-pdp-trust-data.yml`
  - `.github/workflows/stage-ui4-selected-color-ring.yml`
  - `.github/workflows/stage-ui5-checkout-payment-clarity.yml`
  - `.github/workflows/stage-ui6-seller-keyboard-safety.yml`
  - `.github/workflows/stage-ui7-tap-feedback-integrity.yml`
  - `.github/workflows/stage-ui8-buyer-notification-preference.yml`
  - `.github/workflows/stage-ui9-share-sheet-lifecycle.yml`
  - `.github/workflows/stage17-7-supabase-hardening.yml`

**Interfaces:**
- Preserves every workflow name, job body, timeout, test command and diagnostic behavior.
- Replaces only automatic trigger ownership.

- [ ] **Step 1: Replace each trigger block with manual-only dispatch**

For every file above, the complete `on:` section becomes:

```yaml
on:
  workflow_dispatch:
```

Do not rename the historical workflows and do not edit their job bodies.

- [ ] **Step 2: Run the full architecture contract**

Run:

```bash
python scripts/ci1_workflow_contract.py
```

Expected: `CI1_WORKFLOW_CONTRACT_OK`.

- [ ] **Step 3: Prove the migration is trigger-only for historical files**

Run:

```bash
git diff --check
git diff -- .github/workflows/fastapi-production-cutover-verification.yml \
  .github/workflows/stage-buyer-trust-conversion.yml \
  .github/workflows/stage-catalog-card-geometry.yml \
  .github/workflows/stage-dz-brand-cutover-fastapi-runtime.yml \
  .github/workflows/stage-orders-recovery.yml \
  .github/workflows/stage-p2-5a-bank-review-native-support.yml \
  .github/workflows/stage-p3-1-platega-provider-core.yml \
  .github/workflows/stage-pdp-post-merge-polish.yml \
  .github/workflows/stage-product-color-media.yml \
  .github/workflows/stage-product-image-pipeline.yml \
  .github/workflows/stage-typography-hierarchy.yml \
  .github/workflows/stage-ui1-interaction-dimming.yml \
  .github/workflows/stage-ui10-buyer-modal-lifecycle.yml \
  .github/workflows/stage-ui11-seller-identity-fallback.yml \
  .github/workflows/stage-ui2-order-presentation.yml \
  .github/workflows/stage-ui3-pdp-trust-data.yml \
  .github/workflows/stage-ui4-selected-color-ring.yml \
  .github/workflows/stage-ui5-checkout-payment-clarity.yml \
  .github/workflows/stage-ui6-seller-keyboard-safety.yml \
  .github/workflows/stage-ui7-tap-feedback-integrity.yml \
  .github/workflows/stage-ui8-buyer-notification-preference.yml \
  .github/workflows/stage-ui9-share-sheet-lifecycle.yml \
  .github/workflows/stage17-7-supabase-hardening.yml
```

Review requirement: every historical diff must be limited to the `on:` block.

- [ ] **Step 4: Commit**

```bash
git add .github/workflows
git commit -m "ci: demote closed Stage workflows to manual gates"
```

---

### Task 5: Perform zero-Actions verification and freeze the implementation branch

**Files:**
- No new product files.
- May update only the CI-1 plan/spec wording if verification reveals a contradiction.

**Interfaces:**
- Produces a branch that is statically verified without consuming GitHub-hosted Actions allowance.

- [ ] **Step 1: Run all dependency-free CI-1 contracts locally**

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

Expected: all PASS / exit 0.

- [ ] **Step 2: Run the lightweight permanent contracts locally**

Run the current Core regression commands from `dz-regression.yml`, including at minimum:

```bash
python scripts/dependency_lock_check.py
node scripts/release_security_gate_frontend_check.js
python scripts/stage17_3_permanent_security_gate_regression_check.py
python scripts/stage17_2_seller_admin_authority_regression_check.py
python scripts/payment_readiness_regression_check.py
python scripts/stage_p2_4_api_surface_hardening_regression_check.py
python scripts/stage_p2_5a_bank_review_native_support_regression_check.py
python scripts/stage17_7_supabase_hardening_regression_check.py
python scripts/stage_p3_1_platega_provider_core_regression_check.py
python scripts/stage_p3_2_payment_order_authority_regression_check.py
python scripts/stage_p3_3_platega_callback_entitlement_regression_check.py
python scripts/stage_p3_4r_runtime_topology_correction_regression_check.py
```

Expected: all PASS. These commands do not call GitHub Actions.

- [ ] **Step 3: Test scope routing with representative diffs**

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

Expected respectively:

```text
backend=false frontend=false
backend=false frontend=true
backend=true frontend=false
backend=true frontend=true
```

(order is two output lines per invocation).

- [ ] **Step 4: Confirm no GitHub Actions run exists for the implementation branch**

Use a branch name outside `stage/**`, e.g. `ci/ci1-actions-budget-gate-consolidation`. Confirm via GitHub read-only Actions API that the branch has zero automatically started runs before a PR is intentionally created.

- [ ] **Step 5: Final diff scope check**

The final implementation diff before PR may contain only:
- `.github/workflows/**`
- `scripts/ci1_scope.py`
- `scripts/ci1_workflow_contract.py`
- `tests/unit/test_ci1_scope.py`
- `tests/unit/test_ci1_workflow_contract.py`
- `tooling/ci1-coverage-ownership.json`
- CI-1 design/plan docs

It must contain no `webapp/**`, `bot/**`, `sql/**`, production dependency manifest, or UI-12 runtime change.

- [ ] **Step 6: Commit any verification-only documentation correction, if one was actually required**

If no correction was required, do not create an empty commit.

---

### Task 6: First real runner verification, merge, and Stage report

**Files:**
- Create after successful real verification: `STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md`

**Interfaces:**
- Consumes: restored GitHub Actions allowance or explicitly enabled paid usage; CI-1 implementation branch.
- Produces: one real `DZ CI Required` PR job, measured cost, merged CI-1, and a restart point for UI-12.

- [ ] **Step 1: Do not start this task until GitHub-hosted runner execution is available**

Read Billing/Actions usage first. If jobs still fail before `Set up job`, stop; do not change CI code to work around billing/execution state.

- [ ] **Step 2: Create the CI-1 PR only once runner execution is available**

PR base: `main`.

Because CI-1 changes `.github/workflows/**`, `ci1_scope.py` must classify the PR as both backend and frontend, intentionally exercising all three logical phases in the single job.

Expected automatic GitHub Actions topology:
- exactly one workflow: `DZ CI Required`;
- exactly one job: `DZ CI Required`;
- zero automatic runs from the 23 historical Stage workflows.

Vercel may report independently; it is not counted as a GitHub-hosted Actions job.

- [ ] **Step 3: Verify the first canonical run GREEN**

Required evidence:
- Core phase GREEN;
- Backend/Security phase GREEN;
- one browser installation step only;
- Chromium phase GREEN;
- iPhone WebKit phase GREEN;
- historical workflows absent from automatic PR runs.

If a test fails, debug that specific contract. Do not re-enable old workflow fan-out as a workaround.

- [ ] **Step 4: Measure the new cost**

Record:
- job `started_at` and `completed_at`;
- raw duration;
- approximate billed minutes = `ceil(raw_job_seconds / 60)` for the single Linux job;
- job count = 1;
- compare against UI-11 baseline ≈43 billed minutes.

Success criterion: materially below the UI-11 baseline. Design target is approximately 5–10 billed minutes; if the first all-scope self-test exceeds 10 but remains materially below 43, record the measured value honestly and optimize only with evidence from step timing.

- [ ] **Step 5: Merge only after final-head GREEN**

Before merge verify:

```bash
git diff --check main...HEAD
```

Review all changed files and confirm CI-only scope. Then merge the complete agreed CI-1 set.

- [ ] **Step 6: Write the Stage report**

Create `STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md` with these sections and concrete values from the real run:

```markdown
# DZ CI-1 — Actions Budget & Gate Consolidation

## Changed
- canonical `DZ CI Required` single-job PR gate
- Core + conditional Backend/Security + conditional Frontend Cross-Browser phases
- 23 closed Stage workflows demoted to manual dispatch
- CI scope and topology contracts added

## Verified
- static CI contracts: GREEN
- Core: GREEN
- Backend/Security: GREEN
- Chromium: GREEN
- iPhone WebKit: GREEN
- old automatic fan-out: absent
- Vercel behavior: unchanged

## CI usage
- old UI-11 baseline: ~43 billed minutes
- CI-1 measured raw runtime: <actual>
- CI-1 approximate billed minutes: <actual>
- reduction: <calculated percentage>

## Risks closed
- Actions fan-out
- repeated browser installs
- per-job rounding amplification
- missing stable required-check identity
- hidden workflow ownership drift

## Remaining
- branch protection remains unchanged until the new check name is proven stable
- UI-12 remains open and unmerged

## Next Stage
- resume UI-12 integration on top of the CI-1 gate model
```

Replace every `<actual>` / `<calculated percentage>` before committing; the final report must contain no placeholders.

- [ ] **Step 7: Branch protection follow-up only after stable check identity is proven**

If GitHub permissions allow it, configure only `DZ CI Required` as the required GitHub Actions check for `main`. If connector permissions do not allow branch-protection writes, record the exact manual follow-up in the Stage report; do not weaken the gate or fabricate completion.

- [ ] **Step 8: Commit/push the report and resume UI-12 separately**

```bash
git add STAGE_CI1_ACTIONS_BUDGET_GATE_CONSOLIDATION_REPORT.md
git commit -m "docs: close DZ CI-1"
git push
```

UI-12 remains a separate Stage. After CI-1 is merged, rebase/update the UI-12 branch against the new `main`; add the haptic E2E contract to the canonical frontend suite as part of UI-12 integration, then verify UI-12 under the bounded gate model.

---

## Plan Self-Review Checklist

Before implementation starts, verify:

1. **Spec coverage:** every design requirement maps to a task: stable required check (Task 3), backend/frontend scope routing (Tasks 1/3), coverage ownership (Task 2), historical demotion (Task 4), zero-Actions static verification (Task 5), measured real verification and Stage report (Task 6).
2. **No product scope drift:** no task edits runtime, SQL, RLS, payment business logic, package versions, or UI-12 product code.
3. **No placeholder implementation:** Task 1 classifier rules, Task 2 inventory, Task 3 test lists, Task 4 workflow list, and Task 6 exit evidence are explicit.
4. **Stable required-check semantics:** one workflow and one job are both named `DZ CI Required`; no workflow-level `paths` filter.
5. **Cost control:** one Linux job, one frontend dependency install, one combined Chromium+WebKit install, sequential browser test steps, failure-only artifacts.
6. **Security preservation:** permanent lightweight security checks remain Core; dependency-heavy backend/payment/API tests run whenever backend/security/schema/workflow scope is classified.
7. **Git history dependency:** canonical checkout uses `fetch-depth: 0` so Stage 17.7 historical SQL boundary checks still work.
8. **UI-12 separation:** CI-1 does not merge or alter UI-12 runtime code; haptic absorption into the canonical suite happens when UI-12 resumes.
