# DZ Telegram Preview Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a reusable, superadmin-only way to open protected DZ Vercel Preview deployments as real Telegram WebApps before merge, without changing the production Mini App URL, disabling Vercel protection, adding SQL, or weakening Telegram authorization.

**Architecture:** Put all preview URL/origin/authorization rules in one pure shared module (`bot/dz_preview_gate.py`). Keep `bot/bot.py` as a thin Telegram adapter. Apply preview CORS only in the canonical production FastAPI HTTP boundary (`bot/fastapi_http_policy.py`). Do not modify the legacy aiohttp CORS layer because `bot/fastapi_server.py` is the current production authority and explicitly installs `DZFastAPIHTTPPolicyMiddleware`.

**Tech Stack:** Python 3.11, aiogram 3.31, FastAPI/Starlette, pytest/pytest-asyncio, Vercel Preview Deployment Protection, Telegram WebAppInfo.

**Spec:** `docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md`

## Global Constraints

- Work only on branch `stage/telegram-preview-gate`.
- Preserve `WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"` and all normal production bot buttons.
- Do not disable or weaken Vercel Deployment Protection.
- Do not add `VERCEL_AUTOMATION_BYPASS_SECRET` or any other Vercel credential to frontend, Timeweb, Supabase, or repository files.
- Do not add or alter SQL, Supabase schema, RLS, storage, payments, seller business logic, buyer business logic, or PR #98 PDP code.
- Do not trust browser-supplied Telegram IDs. Existing backend `initData` signature verification remains authoritative.
- Never log or echo the raw `_vercel_share` token.
- Unknown CORS origins must receive no `Access-Control-Allow-Origin` grant.
- Keep the Vercel hostname rule in one shared module; bot and FastAPI must import it instead of duplicating regex/string rules.
- No production deploy until all local tests, exact diff audit, and Docker drift checks are green.
- PR #98 remains Draft and unmerged until Preview Gate is deployed and a real Telegram/iPhone smoke of PR #98 succeeds.

## Source-of-truth correction discovered during planning

The approved design document names `bot/api.py` as the CORS component because that was the earlier observed aiohttp implementation. A read-only production audit after design approval found the canonical runtime owner:

- `bot/fastapi_runtime_entrypoint.py` loads `bot.fastapi_server`.
- `bot/fastapi_server.py` declares `PRODUCTION_AUTHORITY = True` and installs `DZFastAPIHTTPPolicyMiddleware`.
- `bot/fastapi_http_policy.py` owns CORS, Telegram-only public access, generic body limits, redirects, and request policy.

Therefore this plan intentionally modifies `bot/fastapi_http_policy.py`, not legacy `bot/api.py`. This changes only the implementation owner, not the approved Preview Gate behavior or security model.

---

## Task 1 — Create one canonical Preview Gate policy module

**Files:**
- Create: `bot/dz_preview_gate.py`
- Create: `tests/backend/test_dz_preview_gate.py`

### 1.1 Write the RED tests first

- [ ] Create `tests/backend/test_dz_preview_gate.py` with table-driven tests for URL validation, hostname validation, origin validation, command extraction, and command authorization.

Use concrete accepted examples:

```python
VALID_BRANCH_SHARE = (
    "https://sella-git-stage-pdp-ownership-cleanup-"
    "partizan005s-projects.vercel.app/?_vercel_share=abc123"
)
VALID_DEPLOYMENT_SHARE = (
    "https://sella-oyb8j1iez-partizan005s-projects.vercel.app/"
    "index.html?_vercel_share=abc123"
)
```

Required accepted cases:

```python
@pytest.mark.parametrize("url", [VALID_BRANCH_SHARE, VALID_DEPLOYMENT_SHARE])
def test_validate_preview_share_url_accepts_dz_preview(url):
    assert validate_preview_share_url(url) == url
```

Required rejected URL cases:

```python
@pytest.mark.parametrize(
    "url",
    [
        "http://sella-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://user:pass@sella-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app:444/?_vercel_share=x",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=x#frag",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app/",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=a&_vercel_share=b",
        "https://sella-chi.vercel.app/?_vercel_share=x",
        "https://sella-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-main-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-stage-x-partizan005s-projects.vercel.app.evil.example/?_vercel_share=x",
        "https://other-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-stage-x-someone-projects.vercel.app/?_vercel_share=x",
    ],
)
def test_validate_preview_share_url_rejects_untrusted_urls(url):
    with pytest.raises(PreviewGateError):
        validate_preview_share_url(url)
```

Also test:

- control characters are rejected;
- URL length over 2048 is rejected;
- branch/deployment origins are accepted without query strings;
- origins with path/query/fragment are rejected;
- arbitrary `*.vercel.app` is rejected;
- production host is not classified as a preview host;
- `/preview <url>` extracts exactly one URL;
- missing argument returns empty string;
- authorization is true only for the existing admin ID in the same private chat and false for wrong actor, wrong chat, group, channel, forwarded command.

### 1.2 Prove RED

- [ ] Run only the new test file before creating the module:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py -q
```

Expected result: collection/import failure because `bot.dz_preview_gate` does not exist yet.

### 1.3 Implement the minimal shared policy

- [ ] Create `bot/dz_preview_gate.py` with no network access, no Telegram API calls, no Supabase calls, and no environment-secret reads.

Use these public contracts:

```python
from __future__ import annotations

import re
import urllib.parse

MAX_PREVIEW_URL_LENGTH = 2048
DZ_VERCEL_TEAM_SUFFIX = "-partizan005s-projects.vercel.app"
DZ_PREVIEW_PREFIX = "sella-"
DZ_NON_PREVIEW_HOSTS = frozenset({
    "sella-chi.vercel.app",
    "sella-partizan005s-projects.vercel.app",
    "sella-git-main-partizan005s-projects.vercel.app",
})


class PreviewGateError(ValueError):
    pass


def is_dz_preview_hostname(hostname: str) -> bool:
    ...


def validate_preview_share_url(raw_url: str) -> str:
    ...


def is_allowed_dz_preview_origin(origin: str) -> bool:
    ...


def extract_preview_url_from_command(text: str) -> str:
    ...


def is_preview_command_authorized(
    *,
    actor_id,
    chat_id,
    chat_type,
    is_forwarded: bool,
    admin_chat_id,
) -> bool:
    ...
```

Implementation rules:

- normalize hostname to lowercase;
- reject `DZ_NON_PREVIEW_HOSTS` before suffix matching;
- require hostname to start with `sella-` and end exactly with `-partizan005s-projects.vercel.app`;
- validate the middle hostname segment with `re.fullmatch(r"[a-z0-9-]+", middle)`;
- URL validation uses `urllib.parse.urlsplit`, never substring matching;
- scheme must be exactly `https`;
- `username`, `password`, explicit port, and fragment must be absent;
- catch `ValueError` from malformed ports;
- require exactly one `_vercel_share` pair and a non-empty value;
- return the stripped original URL, preserving the share token without logging it;
- origin validation requires a pure origin: HTTPS scheme + trusted preview hostname + no credentials/port/path/query/fragment;
- authorization compares actor/chat/admin IDs as strings, requires `private`, and rejects forwarded input.

### 1.4 Prove GREEN

- [ ] Run:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py -q
python -m compileall -q bot/dz_preview_gate.py
git diff --check -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
```

Expected: all Preview Gate policy tests pass and compile/diff checks are clean.

### 1.5 Commit the isolated policy layer

- [ ] Inspect exact diff, then commit only these two files:

```powershell
git status --short
git diff -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
git add -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
git diff --cached --check
git commit -m "feat: add DZ preview gate policy"
```

---

## Task 2 — Integrate Preview CORS into the canonical FastAPI HTTP owner

**Files:**
- Modify: `bot/fastapi_http_policy.py`
- Create: `tests/backend/test_fastapi_preview_cors.py`

### 2.1 Write FastAPI CORS RED tests

- [ ] Create `tests/backend/test_fastapi_preview_cors.py` using `fastapi.testclient.TestClient` against a minimal `FastAPI` app with `DZFastAPIHTTPPolicyMiddleware`.

Test these exact contracts:

1. production `https://sella-chi.vercel.app` still receives matching ACAO;
2. `https://web.telegram.org` still receives matching ACAO;
3. `Origin: null` remains accepted;
4. a valid DZ branch preview origin receives matching ACAO;
5. a valid DZ deployment preview origin receives matching ACAO;
6. arbitrary Vercel origin receives no `Access-Control-Allow-Origin`;
7. look-alike suffix domain receives no ACAO;
8. unknown external origin receives no ACAO;
9. accepted origin responses contain `Vary: Origin`;
10. rejected origin responses also contain `Vary: Origin` because response selection varies by origin;
11. existing request-id and allowed-method/header policy remains intact.

Example core test:

```python
def test_fastapi_cors_accepts_dz_preview_origin():
    app = FastAPI()
    app.add_middleware(DZFastAPIHTTPPolicyMiddleware)

    @app.get("/probe")
    async def probe():
        return {"ok": True}

    origin = (
        "https://sella-git-stage-pdp-ownership-cleanup-"
        "partizan005s-projects.vercel.app"
    )
    response = TestClient(app).get("/probe", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "Origin" in response.headers["vary"]
```

### 2.2 Prove RED against the current default-origin fallback

- [ ] Run:

```powershell
python -m pytest tests/backend/test_fastapi_preview_cors.py -q
```

Expected: preview-origin and unknown-origin assertions fail because current `_cors_origin()` falls back to production.

### 2.3 Implement the canonical FastAPI change only

- [ ] Import the shared predicate in `bot/fastapi_http_policy.py`:

```python
from bot.dz_preview_gate import is_allowed_dz_preview_origin
```

- [ ] Replace the current fallback-style `_cors_origin()` with an optional origin result:

```python
def _cors_origin(request: Request) -> str | None:
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        return origin
    if is_allowed_dz_preview_origin(origin):
        return origin
    return None
```

- [ ] Change `_apply_common_headers()` so it only emits ACAO when the origin is allowed and always safely merges `Vary: Origin`:

```python
def _apply_common_headers(
    response: Response,
    *,
    request_id: str,
    allowed_origin: str | None,
) -> Response:
    if allowed_origin is not None:
        response.headers["Access-Control-Allow-Origin"] = allowed_origin
    else:
        response.headers.pop("Access-Control-Allow-Origin", None)

    response.headers["Access-Control-Allow-Methods"] = ALLOWED_METHODS
    response.headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
    response.headers[REQUEST_ID_HEADER] = request_id

    vary = {
        value.strip()
        for value in response.headers.get("Vary", "").split(",")
        if value.strip()
    }
    vary.add("Origin")
    response.headers["Vary"] = ", ".join(sorted(vary))
    return response
```

- [ ] Do not edit `bot/api.py` in this Stage. Its aiohttp CORS is legacy compatibility debt and is not the current production HTTP owner.

### 2.4 Prove GREEN and no FastAPI regression

- [ ] Run:

```powershell
python -m pytest tests/backend/test_fastapi_preview_cors.py -q
python -m pytest tests/backend/test_fastapi_foundation.py tests/backend/test_fastapi_cutover_runtime.py tests/backend/test_fastapi_cutover_readiness.py -q
python -m compileall -q bot/fastapi_http_policy.py
git diff --check -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
```

Expected: preview CORS tests and existing FastAPI runtime-policy tests pass.

### 2.5 Commit FastAPI boundary change

- [ ] Inspect and commit only these files:

```powershell
git status --short
git diff -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
git add -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
git diff --cached --check
git commit -m "feat: allow verified DZ preview origins"
```

---

## Task 3 — Add the private superadmin `/preview` Telegram adapter

**Files:**
- Modify: `bot/bot.py`
- Create: `tests/backend/test_bot_preview_contract.py`

### 3.1 Write RED integration-contract tests

- [ ] Create `tests/backend/test_bot_preview_contract.py` as a narrow source/AST contract test. Do not import the full live bot runtime because importing `bot/bot.py` creates Bot/Supabase runtime objects and would make a small adapter test depend on secrets or network stubs.

Assert that the source:

- imports `validate_preview_share_url`, `extract_preview_url_from_command`, and `is_preview_command_authorized` from the shared module;
- registers `@dp.message(Command("preview"))`;
- passes `ADMIN_CHAT_ID` into the authorization helper;
- builds `WebAppInfo(url=preview_url)` only after validation;
- keeps `WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"` unchanged;
- contains no `VERCEL_AUTOMATION_BYPASS_SECRET`;
- does not add a second preview hostname regex/policy;
- does not log `preview_url` or the raw command text.

The behavioral authorization and URL security are already directly tested in `test_dz_preview_gate.py`; this file verifies only correct wiring into the large legacy bot module.

### 3.2 Prove RED

- [ ] Run:

```powershell
python -m pytest tests/backend/test_bot_preview_contract.py -q
```

Expected: fails because `/preview` adapter is not present.

### 3.3 Implement the thin aiogram adapter

- [ ] Add imports from the shared policy module. Use package/script compatibility because production launches `/app/bot/dz_bot_entrypoint.py` with `/app/bot` as the working directory:

```python
try:
    from .dz_preview_gate import (
        PreviewGateError,
        extract_preview_url_from_command,
        is_preview_command_authorized,
        validate_preview_share_url,
    )
except ImportError:
    from dz_preview_gate import (
        PreviewGateError,
        extract_preview_url_from_command,
        is_preview_command_authorized,
        validate_preview_share_url,
    )
```

- [ ] Add one handler near existing command handlers:

```python
@dp.message(Command("preview"))
async def preview_command(message: Message):
    chat_type = getattr(message.chat.type, "value", message.chat.type)
    authorized = is_preview_command_authorized(
        actor_id=getattr(message.from_user, "id", None),
        chat_id=getattr(message.chat, "id", None),
        chat_type=chat_type,
        is_forwarded=getattr(message, "forward_origin", None) is not None,
        admin_chat_id=ADMIN_CHAT_ID,
    )
    if not authorized:
        await message.answer("Недоступно.")
        return

    raw_url = extract_preview_url_from_command(message.text or "")
    if not raw_url:
        await message.answer("Использование: /preview <Vercel Share URL>")
        return

    try:
        preview_url = validate_preview_share_url(raw_url)
    except PreviewGateError:
        await message.answer("Недопустимая DZ Preview ссылка.")
        return

    try:
        await message.delete()
    except Exception:
        pass

    await message.answer(
        "DZ Preview готов.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[nevo_button(
            text="DZ Preview",
            emoji_key="open",
            style="primary",
            web_app=WebAppInfo(url=preview_url),
        )]]),
    )
```

Security notes:

- do not include the URL/token in any response text;
- do not call Vercel APIs;
- do not save the URL/token;
- do not expose `/preview` in normal buyer menus;
- best-effort message deletion is privacy cleanup, not authorization;
- production `build_marketplace_url()` remains untouched.

### 3.4 Prove GREEN and bot syntax stability

- [ ] Run:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py tests/backend/test_bot_preview_contract.py -q
python -m compileall -q bot/bot.py bot/dz_preview_gate.py
git diff --check -- bot/bot.py tests/backend/test_bot_preview_contract.py
```

- [ ] Also prove the production URL contract explicitly:

```powershell
python -c "from pathlib import Path; s=Path('bot/bot.py').read_text(encoding='utf-8'); assert 'WEBAPP_BASE_URL = \"https://sella-chi.vercel.app/index.html\"' in s; print('PRODUCTION_WEBAPP_URL_OK')"
```

### 3.5 Commit the Telegram adapter

- [ ] Inspect and commit only:

```powershell
git status --short
git diff -- bot/bot.py tests/backend/test_bot_preview_contract.py
git add -- bot/bot.py tests/backend/test_bot_preview_contract.py
git diff --cached --check
git commit -m "feat: add superadmin DZ preview command"
```

---

## Task 4 — Full regression gate before any push/deploy

**Files:** no new runtime files expected.

### 4.1 Run the complete local verification set

- [ ] Run:

```powershell
python -m compileall -q bot
python -m pytest tests/backend/test_dz_preview_gate.py tests/backend/test_fastapi_preview_cors.py tests/backend/test_bot_preview_contract.py -q
python -m pytest tests/backend -q
git diff --check
git status --short
```

Expected:

- all new Preview Gate tests pass;
- full backend suite passes;
- no syntax errors;
- no whitespace errors;
- working tree contains only the plan/spec state expected for this branch.

### 4.2 Exact changed-file audit

- [ ] Compare branch against its base `c52db7e0cb806fa727260bddf8ade47c5396e19b` and require only:

```text
bot/dz_preview_gate.py
bot/fastapi_http_policy.py
bot/bot.py
tests/backend/test_dz_preview_gate.py
tests/backend/test_fastapi_preview_cors.py
tests/backend/test_bot_preview_contract.py
docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md
docs/superpowers/plans/2026-08-31-telegram-preview-gate.md
```

Run:

```powershell
git diff --name-status c52db7e0cb806fa727260bddf8ade47c5396e19b...HEAD
git log --oneline --decorate c52db7e0cb806fa727260bddf8ade47c5396e19b..HEAD
```

Any unrelated file stops the Stage.

### 4.3 Docker/runtime drift check

- [ ] Verify Docker still copies only `requirements.txt` and `bot/` and that no dependency file changed:

```powershell
git diff --name-only eb9b4b20...HEAD -- Dockerfile requirements.txt bot
```

Expected runtime changes are only the three Preview Gate bot files:

```text
bot/bot.py
bot/dz_preview_gate.py
bot/fastapi_http_policy.py
```

If additional `bot/` files appear, inspect them before push/deploy. Do not deploy an unexplained set.

### 4.4 Security regression scan

- [ ] Run static checks:

```powershell
python -c "from pathlib import Path; files=[Path('bot/dz_preview_gate.py'),Path('bot/bot.py'),Path('bot/fastapi_http_policy.py')]; s='\n'.join(p.read_text(encoding='utf-8') for p in files); assert 'VERCEL_AUTOMATION_BYPASS_SECRET' not in s; print('NO_VERCEL_SECRET_OK')"
python -c "from bot.dz_preview_gate import is_dz_preview_hostname; assert not is_dz_preview_hostname('evil.vercel.app'); assert not is_dz_preview_hostname('sella-git-x-partizan005s-projects.vercel.app.evil.example'); print('PREVIEW_HOST_FAIL_CLOSED_OK')"
```

---

## Task 5 — Push branch and create a Draft PR

### 5.1 Push only after Task 4 is fully green

- [ ] Push:

```powershell
git push -u origin stage/telegram-preview-gate
```

- [ ] Create a **Draft** PR targeting `main` with title:

```text
Stage: DZ Telegram Preview Gate
```

PR body must state:

- superadmin-only `/preview`;
- temporary Vercel share URLs only;
- canonical FastAPI CORS owner changed, legacy aiohttp untouched;
- no SQL/Supabase schema;
- no production Mini App URL change;
- no permanent Vercel secret;
- backend tests result;
- controlled Docker deploy required before merge;
- PR #98 remains Draft pending the new Telegram preview smoke.

### 5.2 Remote verification

- [ ] Confirm remote head SHA equals local HEAD.
- [ ] Inspect PR changed files and require the exact approved set.
- [ ] Check CI. If GitHub Actions again fails before executing steps (`steps: null` / runner infrastructure), record it as infrastructure evidence but do not count it as an application test failure; local backend suite remains mandatory.

---

## Task 6 — Controlled production deployment of Preview Gate

This is the only production-affecting step in the Stage. It happens after code review and remote verification, not merely because the branch exists.

### 6.1 Pre-deploy gate

- [ ] Record:

```powershell
git rev-parse HEAD
git status --short
git diff --name-status eb9b4b20...HEAD -- Dockerfile requirements.txt bot
```

Require:

- clean working tree;
- exact reviewed commit SHA;
- no `requirements.txt` or Dockerfile change;
- only expected Preview Gate runtime files differ from stable Docker input.

### 6.2 Deploy the reviewed Preview Gate commit to Docker DZ

- [ ] Update the Docker DZ deployment to the exact reviewed Preview Gate commit according to the existing Timeweb deployment/pinning workflow.
- [ ] Do not deploy PR #98 frontend code through Docker; Dockerfile does not copy `webapp/`.
- [ ] Do not change Supabase or Vercel production settings.

### 6.3 Immediate health/regression check

- [ ] Verify:

1. Docker DZ becomes healthy/ready;
2. CPU/RAM do not return to the previous OOM pattern;
3. buyer bot `/start` responds;
4. normal `Открыть DZ` still opens `https://sella-chi.vercel.app`;
5. production buyer catalog loads;
6. seller bot/runtime remains healthy;
7. payments/subscription flows are untouched;
8. no Telegram polling conflict is introduced.

Any regression triggers immediate rollback to the previously verified stable Docker commit.

---

## Task 7 — First real Telegram Preview smoke using PR #98

### 7.1 Generate a fresh temporary share URL

- [ ] Use the current Vercel Preview deployment for PR #98 head `8ccfab60cc0ac1fca6c65011d1d607f61ef9734b` and generate a fresh temporary Vercel share URL.
- [ ] Do not paste the share token into GitHub issues, PR comments, logs, screenshots, or source files.

### 7.2 Open through the private bot command

- [ ] In the buyer bot private chat, the superadmin sends:

```text
/preview <fresh temporary Vercel share URL>
```

Expected:

- input command is deleted best-effort after validation;
- bot replies only `DZ Preview готов.` with one `DZ Preview` WebApp button;
- button opens inside Telegram as a real WebApp;
- Vercel protection is bypassed only by the temporary share mechanism;
- Telegram supplies genuine `initData`;
- preview can load `/public-catalog` from the production FastAPI API;
- no CORS error appears.

### 7.3 Security smoke

- [ ] Confirm a malformed/look-alike URL returns generic rejection and no button.
- [ ] Confirm a non-admin/private mismatch cannot obtain a preview button. Do not expose the real share token to another account merely to test denial; use a fake structurally valid-looking URL so no credential leaves the admin chat.

### 7.4 PR #98 visual smoke

- [ ] Open the same PDP that previously exposed the ownership regression and inspect both Telegram light and dark themes on iPhone.

Require:

- no legacy `Магазин: Leroi Men` line;
- size shows `41`, not `41²`;
- color uses the canonical DZ circular swatch, not legacy square control;
- seller → variants → description order is correct;
- sticky CTA and product media remain usable;
- size/color selection still works;
- add-to-cart behavior still works;
- returning/reopening product does not restore a broken variant state.

Capture screenshots without showing the `_vercel_share` token.

If PR #98 fails visual/behavior smoke, keep it Draft and fix it in its own branch. Preview Gate remains independently useful and should not absorb PDP fixes.

---

## Task 8 — Stage closeout and merge order

### 8.1 Preview Gate merge criteria

- [ ] Merge the Preview Gate PR only when:

- all local new tests pass;
- full backend suite passes;
- reviewed production deploy is healthy;
- production `/start` and catalog are unchanged;
- unauthorized preview access is blocked;
- a real Vercel Preview successfully opens inside Telegram and reaches the FastAPI API with genuine `initData`;
- no SQL/Supabase changes occurred.

### 8.2 Merge order

- [ ] Merge **Preview Gate first**.
- [ ] Pin/deploy Docker DZ to the merged Preview Gate commit if the branch deploy was temporary.
- [ ] Re-run health check.
- [ ] Only then return to PR #98 and decide its merge based on the actual Telegram/iPhone smoke.

### 8.3 Final Stage report

Record:

- **Changed:** shared Preview Gate policy, private `/preview`, FastAPI preview CORS, tests.
- **Verified:** full backend suite, Docker health, production buyer path, real Telegram preview path, unauthorized denial.
- **Risks closed:** accidental production routing change, arbitrary Vercel origin access, look-alike URL injection, permanent bypass-secret exposure, duplicate CORS ownership.
- **Remaining:** PR #98 visual/behavior result, plus any unrelated legacy NEVO/aiohttp cleanup as separate future debt.
- **Next Stage:** finish PR #98 only if its real Telegram smoke is green.

## Rollback

If Preview Gate deployment causes any production regression:

1. repin Docker DZ to the last verified stable commit;
2. confirm `/health/live`/readiness, `/start`, buyer catalog, and seller runtime;
3. keep Preview Gate PR unmerged or revert its merge if already merged;
4. keep PR #98 Draft;
5. investigate the failure in the correct backend owner instead of adding a frontend workaround.

No SQL rollback is needed because this Stage has no database changes.
