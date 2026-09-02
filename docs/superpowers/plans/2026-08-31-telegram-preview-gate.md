# DZ Telegram Preview Gate Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refresh the already-implemented DZ Telegram Preview Gate in PR #99 onto the current `main`, re-verify it against today’s runtime, and make it ready for a controlled deployment so PR #100 can be smoke-tested as a genuine Telegram Mini App before merge.

**Architecture:** Preserve the existing PR #99 architecture: `bot/dz_preview_gate.py` owns pure URL/origin/admin policy, `bot/dz_preview_bot.py` is the thin buyer-bot adapter installed from `bot/dz_bot_entrypoint.py`, and `bot/fastapi_http_policy.py` owns the narrow preview CORS extension. Refresh by merging current `main` into `stage/telegram-preview-gate` without rebasing/force-pushing, then resolve only Preview Gate-owned files and re-run targeted plus differential regression checks.

**Tech Stack:** Python 3.11, aiogram, FastAPI/Starlette, pytest/pytest-asyncio, Telegram `WebAppInfo`, Vercel Preview Deployment Protection.

**Spec:** `docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md`

## Global Constraints

- Work only on `stage/telegram-preview-gate` / PR #99.
- Current audited `main` before refresh: `9a99afe3de2c97c28e199bec99b8d4d624494dae`.
- Current audited PR #99 head before refresh: `7881c59d25ae5c15a60b68d7071ded0952730129`.
- Preserve `WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"` and all normal production buyer entrypoints.
- Do not disable or weaken Vercel Deployment Protection.
- Do not add `VERCEL_AUTOMATION_BYPASS_SECRET`, `BOT_TOKEN`, `_vercel_share`, or another credential to frontend, repository configuration, Supabase, or persistent storage.
- Existing backend Telegram `initData` signature verification remains authoritative.
- `/preview` remains superadmin-only, private-chat-only, non-forwarded, and fail-closed.
- Unknown CORS origins receive no `Access-Control-Allow-Origin` grant; accepted/rejected responses vary by `Origin`.
- Do not modify legacy `bot/api.py`, SQL, Supabase schema/RLS/storage, payments, buyer/seller business logic, Dockerfile, or dependency files.
- PR #100 (`stage/pdp-post-merge-polish`) remains Draft until a real Telegram/iPhone preview smoke succeeds.
- No Timeweb production deployment until refreshed tests, exact diff audit, and runtime-role mapping are verified.

---

### Task 1: Refresh PR #99 onto current main without history rewrite

**Files:**
- Preserve: `bot/dz_preview_gate.py`
- Preserve: `bot/dz_preview_bot.py`
- Modify only if current-main integration requires it: `bot/dz_bot_entrypoint.py`
- Modify only if current-main integration requires it: `bot/fastapi_http_policy.py`
- Preserve: `tests/backend/test_dz_preview_gate.py`
- Preserve: `tests/backend/test_dz_preview_bot.py`
- Preserve: `tests/backend/test_fastapi_preview_cors.py`
- Preserve/update: `docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md`
- Update: `docs/superpowers/plans/2026-08-31-telegram-preview-gate.md`

**Interfaces:**
- Consumes: current `main` runtime at `9a99afe3de2c97c28e199bec99b8d4d624494dae`; existing Preview Gate policy and adapter from PR #99.
- Produces: one non-force merge commit whose first parent is the existing PR #99 head and whose second parent is current `main`, with only the nine PR #99 files differing from `main`.

- [ ] **Step 1: Re-check both refs immediately before integration**

Run/verify equivalent of:

```bash
git fetch origin main stage/telegram-preview-gate
git rev-parse origin/main
git rev-parse origin/stage/telegram-preview-gate
git diff --name-status origin/main...origin/stage/telegram-preview-gate
```

Expected before integration: `main` still equals the audited SHA or any movement is re-audited before proceeding; PR #99 still contains only its nine Preview Gate files.

- [ ] **Step 2: Merge current main into the Preview Gate branch without rebase or force**

```bash
git checkout stage/telegram-preview-gate
git merge --no-ff origin/main
```

Expected: no history rewrite. If `bot/dz_bot_entrypoint.py` or `bot/fastapi_http_policy.py` conflicts, resolve by starting from the current `main` version and re-applying only the already-reviewed Preview Gate delta.

- [ ] **Step 3: Audit the post-merge runtime delta**

```bash
git diff --name-status origin/main...HEAD
git diff --check origin/main...HEAD
```

Expected runtime delta remains limited to:

```text
bot/dz_bot_entrypoint.py
bot/dz_preview_bot.py
bot/dz_preview_gate.py
bot/fastapi_http_policy.py
```

plus the existing three Preview Gate test files and two docs files.

- [ ] **Step 4: Commit only if the merge tool did not already create the merge commit**

```bash
git status --short
git commit -m "chore: refresh DZ preview gate onto current main"
```

---

### Task 2: Re-prove Preview Gate behavior on the refreshed runtime

**Files:**
- Test: `tests/backend/test_dz_preview_gate.py`
- Test: `tests/backend/test_dz_preview_bot.py`
- Test: `tests/backend/test_fastapi_preview_cors.py`
- Verify: `bot/dz_preview_gate.py`
- Verify: `bot/dz_preview_bot.py`
- Verify: `bot/dz_bot_entrypoint.py`
- Verify: `bot/fastapi_http_policy.py`

**Interfaces:**
- Consumes: refreshed branch from Task 1.
- Produces: fresh targeted GREEN evidence on the actual post-refresh commit.

- [ ] **Step 1: Run pure Preview Gate policy tests**

```bash
python -m pytest tests/backend/test_dz_preview_gate.py -q
```

Expected: all policy tests pass, including strict DZ Vercel host validation, exactly one non-empty `_vercel_share`, production/main rejection, forwarded-command rejection, and exact admin/private-chat authorization.

- [ ] **Step 2: Run bot adapter tests**

```bash
python -m pytest tests/backend/test_dz_preview_bot.py -q
```

Expected: `/preview` handler ordering, fail containment, token non-logging, valid button construction, and unauthorized denial all pass.

- [ ] **Step 3: Run FastAPI preview CORS tests**

```bash
python -m pytest tests/backend/test_fastapi_preview_cors.py -q
```

Expected: production/Telegram origins remain accepted, DZ preview origins are accepted, arbitrary/look-alike Vercel origins receive no ACAO, and `Vary: Origin` is present.

- [ ] **Step 4: Run the combined targeted suite and syntax checks**

```bash
python -m pytest tests/backend/test_dz_preview_gate.py tests/backend/test_dz_preview_bot.py tests/backend/test_fastapi_preview_cors.py -q
python -m py_compile bot/dz_preview_gate.py bot/dz_preview_bot.py bot/dz_bot_entrypoint.py bot/fastapi_http_policy.py
git diff --check origin/main...HEAD
```

Expected: targeted suite GREEN and syntax clean.

---

### Task 3: Differential regression against today’s main

**Files:**
- No production code changes unless a reproducible Preview Gate-caused regression is found.

**Interfaces:**
- Consumes: refreshed, targeted-GREEN Preview Gate branch.
- Produces: evidence that PR #99 adds no new backend regression relative to current `main`.

- [ ] **Step 1: Run the agreed broader backend suite on PR #99 head**

```bash
python -m pytest tests/backend -q
```

Record exact pass/fail/error counts and exact failing test names.

- [ ] **Step 2: Run the same suite on the exact current-main baseline**

```bash
git checkout --detach origin/main
python -m pytest tests/backend -q
```

Record exact counts and failures, then return to `stage/telegram-preview-gate`.

- [ ] **Step 3: Compare failures by identity, not only by count**

Expected: no new failure/error introduced by Preview Gate. Existing baseline failures are documented separately and are not “fixed” inside this Stage unless Preview Gate caused them.

- [ ] **Step 4: Re-check CI and branch status**

Confirm GitHub Actions status for the refreshed head. Any global red gate must be traced to an exact failure and compared with `main` before it is classified as related or baseline debt.

---

### Task 4: Refresh operator docs for PR #100 and final pre-deploy audit

**Files:**
- Modify: `docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md`
- Modify: PR #99 description metadata only

**Interfaces:**
- Consumes: verified Preview Gate behavior.
- Produces: current operational instructions whose immediate use case is PR #100, not the already-merged PR #98.

- [ ] **Step 1: Update only stale operational references**

Replace the immediate-use-case references to PR #98 with:

```text
PR #100 — Stage: DZ Buyer PDP Post-Merge Polish
branch: stage/pdp-post-merge-polish
```

Do not rewrite the approved security architecture.

- [ ] **Step 2: Exact changed-file audit**

```bash
git diff --name-status origin/main...HEAD
git diff --check origin/main...HEAD
```

Expected exactly nine PR #99 files and no Dockerfile/requirements/SQL/frontend/PDP files.

- [ ] **Step 3: Verify production routing invariant**

Confirm source still contains:

```python
WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"
```

and Preview Gate is installed only as the private `/preview` path.

---

### Task 5: Controlled deployment gate and real Telegram preview smoke

**Files:**
- Deployment only; no new source changes unless verification finds a reproducible defect.

**Interfaces:**
- Consumes: refreshed reviewed PR #99 commit.
- Produces: live `/preview` capability without changing the normal production Mini App route.

- [ ] **Step 1: Verify live runtime-role mapping before deployment**

Confirm the exact Timeweb services/roles currently serving:

```text
Docker DZ       -> canonical FastAPI API (+ seller webhook runtime)
DZ MARKETPLACE  -> @dz_app_bot polling runtime
```

Do not deploy if the live mapping differs from this documented topology; audit first.

- [ ] **Step 2: Deploy the exact reviewed Preview Gate commit only to those two existing roles**

No third runtime, no dependency change, no database migration.

- [ ] **Step 3: Post-deploy production regression smoke**

Verify:

```text
/health/live and /health/ready healthy
@dz_app_bot /start works
normal “Открыть DZ” still opens sella-chi.vercel.app
production catalog loads
unauthorized /preview receives no preview button
```

- [ ] **Step 4: Generate a temporary Vercel share URL for PR #100**

Use the current PR #100 Preview deployment. Do not disable project protection.

- [ ] **Step 5: Real Telegram/iPhone Preview smoke**

In the superadmin private chat send:

```text
/preview <temporary Vercel share URL for PR #100>
```

Open `DZ Preview` and verify the page is genuinely the PR #100 build, then perform the PDP smoke: separate storefront + `Написать`, no standalone media share, size/color/cart/buy, light/dark.

- [ ] **Step 6: Only after successful smoke, close the integration loop**

Mark Preview Gate deployment verified, then return to PR #100 for its final review/merge sequence.

---

## Self-review

- Spec coverage: preserved superadmin authorization, strict Vercel host/share validation, production URL immutability, Telegram auth authority, narrow CORS, protected Vercel deployment, controlled deployment, and real iPhone smoke.
- Placeholder scan: no TBD/TODO or undefined implementation steps.
- Type/interface consistency: `validate_preview_share_url`, `is_allowed_dz_preview_origin`, `is_preview_command_authorized`, `install_preview_gate`, and `WEBAPP_BASE_URL` match the existing PR #99 implementation.
- Scope: one subsystem only; no PDP, payments, Supabase, SQL, Dockerfile, or dependency work is included.
