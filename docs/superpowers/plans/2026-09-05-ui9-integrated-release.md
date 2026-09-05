# DZ UI-9 Integrated Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce one verified UI-9 cumulative release candidate with only the proven missing baseline CI repairs, without merging overlapping PRs independently.

**Architecture:** Keep `stage/ui9-share-sheet-lifecycle` as the cumulative runtime/UI authority. Import only missing test/CI guard repairs from the baseline investigation; do not replace evolved UI-9 runtime or descendant regression owners. Verification is performed on a new PR-to-`main` integration ref so main-only workflows execute against the combined state.

**Tech Stack:** GitHub Actions, Python 3.11, pytest, Node/Playwright, DZ FastAPI, Telegram Mini App frontend.

**Spec:** `docs/superpowers/specs/2026-09-05-ui9-integrated-release-design.md`

## Global Constraints

- No SQL/DDL or live Supabase mutation.
- No production dependency changes; keep `requirements.txt` untouched.
- No payment, seller/admin authority, inventory, order-state, route behavior, RLS, storage, or production deployment changes.
- Preserve cumulative UI-1 through UI-9 runtime ownership.
- Do not merge/close #108/#109/#110 until the integrated candidate is fresh-GREEN and diff-reviewed.
- Verify exact candidate HEAD; no success claim from an older SHA.

---

### Task 1: Repair the P2.5A regression owner

**Files:**
- Modify: `scripts/stage_p2_5a_bank_review_native_support_regression_check.py`

**Interfaces:**
- Consumes: current `bot/dz_seller_bot.py` central plan imports and existing native-support security contract.
- Produces: a P2.5A guard that protects support boundaries without duplicating later P3 pricing/payment-rail authority.

- [ ] **Step 1: Use the existing RED as proof**

The old guard currently requires `Business · 9 990 ₽ · 30 дней`, while the approved current central plan authority is Business 9 900 ₽ and Pro 19 990 ₽. PR #110 already reproduced this stale-guard failure and its revised P2.5A workflow is GREEN.

- [ ] **Step 2: Apply the minimal guard change**

Replace only the obsolete exact price/payment-copy assertions with checks for:

```python
'from dz_seller_plans import PLAN_BUSINESS, PLAN_PRO, get_seller_plan_offer'
'_BUSINESS_OFFER = get_seller_plan_offer(PLAN_BUSINESS)'
'_PRO_OFFER = get_seller_plan_offer(PLAN_PRO)'
```

Keep `BANK_REVIEW_CODE`, server-only support authority, no-Supabase-mutation checks, no direct `send_invoice`, and provider-independent support checks.

- [ ] **Step 3: Verify on PR CI**

Expected: `Stage P2.5A Bank Review Native Support` succeeds on the integrated PR merge ref.

### Task 2: Retire obsolete pay_sync health tests

**Files:**
- Modify: `tests/backend/test_platega_reconciliation_health.py`

**Interfaces:**
- Consumes: live `platega_reconciliation` readiness API.
- Produces: five readiness tests only; no dependency on removed temporary cutover diagnostics.

- [ ] **Step 1: Preserve the existing RED evidence**

FastAPI Final Cutover previously reached the real backend test suite and failed because `pay_sync` no longer exists, while the same final-cutover policy requires temporary diagnostic files to be absent.

- [ ] **Step 2: Remove only retired diagnostic coverage**

Remove:

```python
from types import SimpleNamespace
pay_sync = importlib.import_module("pay_sync")
test_pay_sync_exit_code_is_fail_closed(...)
```

Keep all five `platega_reconciliation_readiness` tests unchanged in meaning.

- [ ] **Step 3: Verify backend tests**

Expected on CI: the focused FastAPI suite passes; the prior repaired branch demonstrated 44 passing backend tests after this removal.

### Task 3: Repair FastAPI Final Cutover CI

**Files:**
- Modify: `.github/workflows/fastapi-production-cutover-verification.yml`

**Interfaces:**
- Consumes: pinned `requirements-dev.txt`, canonical `bot/fastapi_server.py`, existing backend test suite.
- Produces: executable Final Cutover verification for the current 46-operation FastAPI contract.

- [ ] **Step 1: Keep current RED evidence**

The current workflow has two proven defects: it historically called pytest without installing dev dependencies, and its static invariant still expects `NATIVE_ROUTE_COUNT = 45` while current runtime/OpenAPI authority is 46.

- [ ] **Step 2: Install the existing test manifest**

Configure `actions/setup-python@v5` with pip cache keyed by `requirements-dev.txt`, then add:

```yaml
- name: Install test dependencies
  run: python -m pip install -r requirements-dev.txt
```

Do not modify production requirements.

- [ ] **Step 3: Use module-invoked pytest**

Run:

```yaml
python -m pytest -q tests/backend/test_fastapi_foundation.py tests/backend/test_fastapi_route_security.py tests/backend/test_fastapi_safe_reads.py tests/backend/test_fastapi_seller_profile_mutations.py tests/backend/test_fastapi_dz_seller_webhook.py tests/backend/test_fastapi_platega_webhook.py tests/backend/test_fastapi_preview_cors.py tests/backend/test_platega_reconciliation_health.py
```

- [ ] **Step 4: Update only the stale current-runtime invariant**

Require:

```python
assert 'CANONICAL_ROUTE_TARGET = 46' in server
assert 'NATIVE_ROUTE_COUNT = 46' in server
```

Keep the historical cutover verification JSON unchanged.

- [ ] **Step 5: Verify**

Expected: test dependencies install, backend tests pass, and the final invariant step passes on current 46-operation runtime.

### Task 4: Integrated regression gate

**Files:**
- No product/runtime files planned.
- PR metadata only after the three repair tasks are committed.

**Interfaces:**
- Consumes: cumulative UI-9 + Tasks 1–3.
- Produces: one PR-to-main merge ref that triggers full relevant CI.

- [ ] **Step 1: Audit final branch diff against main**

Confirm the candidate is the cumulative UI-9 diff plus exactly the approved integration docs and the three repair files; no accidental SQL/runtime/business change.

- [ ] **Step 2: Open one integration PR to main**

Title: `DZ UI Integrity: integrate UI-1 through UI-9`.

Document that #108/#109/#110 are superseded candidates but remain open until this PR is verified.

- [ ] **Step 3: Review fresh workflows**

Require fresh results for:
- DZ Regression Gate;
- FastAPI Final Production Cutover;
- Stage P2.5A;
- Stage 17.7;
- DZ Product Image Pipeline;
- UI interaction/browser workflows triggered by changed paths.

- [ ] **Step 4: Diagnose any RED before editing**

For each failure, read the exact job log, reproduce/classify root cause, and modify only the canonical owner. Do not weaken a guard merely to make CI green.

- [ ] **Step 5: Final review and supersession cleanup**

Only after all required gates are GREEN: compare the final PR against main, inspect every changed file, confirm mergeability, close #108/#109/#110 as superseded, merge the integrated candidate, then perform production verification appropriate to the merged scope.
