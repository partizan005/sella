# DZ Telegram Preview Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a reusable, superadmin-only way to open protected DZ Vercel Preview deployments as real Telegram WebApps before merge, without changing the production Mini App URL, disabling Vercel protection, adding SQL, or weakening Telegram authorization.

**Architecture:** Put all preview URL/origin/authorization rules in one pure shared module (`bot/dz_preview_gate.py`). Keep `bot/bot.py` as a thin Telegram adapter. Apply preview CORS only in the canonical production FastAPI HTTP boundary (`bot/fastapi_http_policy.py`). Do not modify legacy aiohttp CORS because `bot/fastapi_server.py` is the current production authority and explicitly installs `DZFastAPIHTTPPolicyMiddleware`.

**Tech Stack:** Python 3.11, aiogram 3.31.0, FastAPI 0.141.0 / Starlette 1.3.1, pytest/pytest-asyncio, Vercel Preview Deployment Protection, Telegram `WebAppInfo`.

**Spec:** `docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md`

## Global Constraints

- Work only on `stage/telegram-preview-gate`.
- Preserve `WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"` and every normal production bot button.
- Do not disable or weaken Vercel Deployment Protection.
- Do not add `VERCEL_AUTOMATION_BYPASS_SECRET` or another Vercel credential to frontend, Timeweb, Supabase, or repository files.
- Do not add or alter SQL, Supabase schema/RLS/storage, payments, seller business logic, buyer business logic, or PR #98 PDP code.
- Existing backend Telegram `initData` signature verification remains authoritative.
- Never log or echo the raw `_vercel_share` token.
- Unknown CORS origins receive no `Access-Control-Allow-Origin` grant.
- Keep the Vercel hostname policy in one shared module; bot and FastAPI import it rather than duplicating hostname rules.
- No production deploy until local tests, exact diff audit, and Docker drift checks are green.
- PR #98 stays Draft until Preview Gate is deployed and a real Telegram/iPhone smoke of PR #98 succeeds.

## Source-of-truth correction from the planning audit

The approved design document names `bot/api.py` as the CORS component because that was the previously inspected aiohttp implementation. The production audit performed before this plan established the current canonical owner:

- `bot/fastapi_runtime_entrypoint.py` loads `bot.fastapi_server`.
- `bot/fastapi_server.py` declares `PRODUCTION_AUTHORITY = True` and installs `DZFastAPIHTTPPolicyMiddleware`.
- `bot/fastapi_http_policy.py` owns production CORS, Telegram-only public access, generic body limits, redirects, and request policy.

Therefore implementation changes `bot/fastapi_http_policy.py`, not legacy `bot/api.py`. The approved behavior/security model is unchanged; only the implementation owner is corrected to avoid duplicate policy layers.

---

## Task 1 — Build the single Preview Gate policy module with TDD

**Files:**
- Create: `bot/dz_preview_gate.py`
- Create: `tests/backend/test_dz_preview_gate.py`

### 1.1 Write RED tests

- [ ] Create `tests/backend/test_dz_preview_gate.py` covering URL validation, origin validation, command parsing, and authorization.

Accepted share URLs:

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

Required rejected cases:

- HTTP instead of HTTPS;
- URL credentials;
- explicit `:443` or any custom port;
- fragment;
- missing, empty, or duplicated `_vercel_share`;
- `sella-chi.vercel.app`;
- `sella-partizan005s-projects.vercel.app`;
- `sella-git-main-partizan005s-projects.vercel.app`;
- look-alike suffix such as `.vercel.app.evil.example`;
- unrelated Vercel project/team hostname;
- control characters;
- URL longer than 2048 characters.

Required authorization cases:

- exact existing admin actor + exact admin private chat + not forwarded → allowed;
- wrong actor → denied;
- wrong chat → denied;
- group/channel → denied;
- forwarded command → denied.

Required origin cases:

- branch preview origin → accepted;
- deployment preview origin → accepted;
- origin with path/query/fragment → rejected;
- arbitrary `*.vercel.app` → rejected;
- production host is not classified as a preview host.

### 1.2 Prove RED

- [ ] Run before creating the module:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py -q
```

Expected: test collection/import fails because `bot.dz_preview_gate` does not exist.

### 1.3 Implement the pure policy module

- [ ] Create `bot/dz_preview_gate.py` with this complete implementation shape. The implementation may be formatted differently, but behavior must remain identical and no network/runtime dependencies may be added.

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
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_HOST_MIDDLE = re.compile(r"[a-z0-9-]+")


class PreviewGateError(ValueError):
    pass


def is_dz_preview_hostname(hostname: str) -> bool:
    host = str(hostname or "").strip().lower().rstrip(".")
    if not host or host in DZ_NON_PREVIEW_HOSTS:
        return False
    if not host.startswith(DZ_PREVIEW_PREFIX):
        return False
    if not host.endswith(DZ_VERCEL_TEAM_SUFFIX):
        return False
    middle = host[len(DZ_PREVIEW_PREFIX):-len(DZ_VERCEL_TEAM_SUFFIX)]
    return bool(middle) and _HOST_MIDDLE.fullmatch(middle) is not None


def _split_https_url(raw: str):
    try:
        parsed = urllib.parse.urlsplit(raw)
        explicit_port = parsed.port
    except ValueError as error:
        raise PreviewGateError("Invalid preview URL") from error
    if parsed.scheme != "https":
        raise PreviewGateError("Invalid preview URL")
    if parsed.username is not None or parsed.password is not None:
        raise PreviewGateError("Invalid preview URL")
    if explicit_port is not None:
        raise PreviewGateError("Invalid preview URL")
    if not is_dz_preview_hostname(parsed.hostname or ""):
        raise PreviewGateError("Invalid preview URL")
    return parsed


def validate_preview_share_url(raw_url: str) -> str:
    raw = str(raw_url or "").strip()
    if not raw or len(raw) > MAX_PREVIEW_URL_LENGTH or _CONTROL_CHARS.search(raw):
        raise PreviewGateError("Invalid preview URL")
    parsed = _split_https_url(raw)
    if parsed.fragment:
        raise PreviewGateError("Invalid preview URL")
    pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    share_values = [value for key, value in pairs if key == "_vercel_share"]
    if len(share_values) != 1 or not share_values[0].strip():
        raise PreviewGateError("Invalid preview URL")
    return raw


def is_allowed_dz_preview_origin(origin: str) -> bool:
    raw = str(origin or "").strip()
    if not raw or len(raw) > MAX_PREVIEW_URL_LENGTH or _CONTROL_CHARS.search(raw):
        return False
    try:
        parsed = _split_https_url(raw)
    except PreviewGateError:
        return False
    return (
        parsed.path == ""
        and parsed.query == ""
        and parsed.fragment == ""
    )


def extract_preview_url_from_command(text: str) -> str:
    parts = str(text or "").strip().split(maxsplit=1)
    if not parts:
        return ""
    command = parts[0].split("@", 1)[0].lower()
    if command != "/preview" or len(parts) != 2:
        return ""
    return parts[1].strip()


def is_preview_command_authorized(
    *,
    actor_id,
    chat_id,
    chat_type,
    is_forwarded: bool,
    admin_chat_id,
) -> bool:
    admin = str(admin_chat_id or "").strip()
    return bool(admin) and (
        str(actor_id or "").strip() == admin
        and str(chat_id or "").strip() == admin
        and str(chat_type or "").strip().lower() == "private"
        and is_forwarded is False
    )
```

### 1.4 Prove GREEN

- [ ] Run:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py -q
python -m compileall -q bot/dz_preview_gate.py
git diff --check -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
```

### 1.5 Commit the isolated policy

- [ ] Inspect and commit only the module and its tests:

```powershell
git status --short
git diff -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
git add -- bot/dz_preview_gate.py tests/backend/test_dz_preview_gate.py
git diff --cached --check
git commit -m "feat: add DZ preview gate policy"
```

---

## Task 2 — Put Preview CORS in the canonical FastAPI owner

**Files:**
- Modify: `bot/fastapi_http_policy.py`
- Create: `tests/backend/test_fastapi_preview_cors.py`

### 2.1 Write RED FastAPI CORS tests

- [ ] Build a minimal `FastAPI` app with `DZFastAPIHTTPPolicyMiddleware` and verify:

1. `https://sella-chi.vercel.app` still receives matching ACAO;
2. `https://web.telegram.org` still receives matching ACAO;
3. `Origin: null` remains accepted;
4. valid DZ branch preview origin receives matching ACAO;
5. valid DZ deployment preview origin receives matching ACAO;
6. arbitrary Vercel origin receives no ACAO;
7. look-alike suffix receives no ACAO;
8. unknown external origin receives no ACAO;
9. accepted and rejected responses include `Vary: Origin`;
10. request-id, allowed-method, and allowed-header behavior remains intact.

- [ ] Run RED:

```powershell
python -m pytest tests/backend/test_fastapi_preview_cors.py -q
```

Expected: preview/unknown-origin assertions fail because current `_cors_origin()` falls back to production.

### 2.2 Implement only the FastAPI HTTP boundary

- [ ] Add:

```python
from bot.dz_preview_gate import is_allowed_dz_preview_origin
```

- [ ] Replace `_cors_origin()` with:

```python
def _cors_origin(request: Request) -> str | None:
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        return origin
    if is_allowed_dz_preview_origin(origin):
        return origin
    return None
```

- [ ] Change `_apply_common_headers()` to:

```python
def _apply_common_headers(
    response: Response,
    *,
    request_id: str,
    allowed_origin: str | None,
) -> Response:
    if allowed_origin is not None:
        response.headers["Access-Control-Allow-Origin"] = allowed_origin
    elif "Access-Control-Allow-Origin" in response.headers:
        del response.headers["Access-Control-Allow-Origin"]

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

- [ ] Do not modify `bot/api.py`.

### 2.3 Prove GREEN + FastAPI regressions

- [ ] Run:

```powershell
python -m pytest tests/backend/test_fastapi_preview_cors.py -q
python -m pytest tests/backend/test_fastapi_foundation.py tests/backend/test_fastapi_cutover_runtime.py tests/backend/test_fastapi_cutover_readiness.py -q
python -m compileall -q bot/fastapi_http_policy.py
git diff --check -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
```

### 2.4 Commit the FastAPI boundary

- [ ] Commit only:

```powershell
git status --short
git diff -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
git add -- bot/fastapi_http_policy.py tests/backend/test_fastapi_preview_cors.py
git diff --cached --check
git commit -m "feat: allow verified DZ preview origins"
```

---

## Task 3 — Add the thin superadmin `/preview` bot adapter

**Files:**
- Modify: `bot/bot.py`
- Create: `tests/backend/test_bot_preview_contract.py`

### 3.1 Write RED wiring tests

- [ ] Use an AST/source contract rather than importing the full live bot runtime. The test must verify that `bot/bot.py`:

- imports the shared Preview Gate helpers;
- registers `@dp.message(Command("preview"))`;
- passes `ADMIN_CHAT_ID` into `is_preview_command_authorized`;
- validates before building `WebAppInfo(url=preview_url)`;
- keeps `WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"` unchanged;
- contains no `VERCEL_AUTOMATION_BYPASS_SECRET`;
- contains no second hostname regex/policy;
- does not log `preview_url` or raw `/preview` text.

Behavioral authorization is covered directly by Task 1 pure tests; this test verifies only wiring into the large bot module.

- [ ] Prove RED:

```powershell
python -m pytest tests/backend/test_bot_preview_contract.py -q
```

### 3.2 Implement the adapter

- [ ] Add package/script compatible imports:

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

- [ ] Add this single handler near existing command handlers:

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

- [ ] Do not add the command to normal buyer menus and do not change `build_marketplace_url()`.

### 3.3 Prove GREEN

- [ ] Run:

```powershell
python -m pytest tests/backend/test_dz_preview_gate.py tests/backend/test_bot_preview_contract.py -q
python -m compileall -q bot/bot.py bot/dz_preview_gate.py
python -c "from pathlib import Path; s=Path('bot/bot.py').read_text(encoding='utf-8'); assert 'WEBAPP_BASE_URL = \"https://sella-chi.vercel.app/index.html\"' in s; print('PRODUCTION_WEBAPP_URL_OK')"
git diff --check -- bot/bot.py tests/backend/test_bot_preview_contract.py
```

### 3.4 Commit the bot adapter

- [ ] Commit only:

```powershell
git status --short
git diff -- bot/bot.py tests/backend/test_bot_preview_contract.py
git add -- bot/bot.py tests/backend/test_bot_preview_contract.py
git diff --cached --check
git commit -m "feat: add superadmin DZ preview command"
```

---

## Task 4 — Full regression/security gate, then Draft PR

### 4.1 Full backend verification

- [ ] Run:

```powershell
python -m compileall -q bot
python -m pytest tests/backend/test_dz_preview_gate.py tests/backend/test_fastapi_preview_cors.py tests/backend/test_bot_preview_contract.py -q
python -m pytest tests/backend -q
git diff --check
git status --short
```

### 4.2 Exact changed-file audit

- [ ] Against base `c52db7e0cb806fa727260bddf8ade47c5396e19b`, require only:

```text
bot/bot.py
bot/dz_preview_gate.py
bot/fastapi_http_policy.py
tests/backend/test_bot_preview_contract.py
tests/backend/test_dz_preview_gate.py
tests/backend/test_fastapi_preview_cors.py
docs/superpowers/specs/2026-08-31-telegram-preview-gate-design.md
docs/superpowers/plans/2026-08-31-telegram-preview-gate.md
```

Run:

```powershell
git diff --name-status c52db7e0cb806fa727260bddf8ade47c5396e19b...HEAD
git log --oneline --decorate c52db7e0cb806fa727260bddf8ade47c5396e19b..HEAD
```

Any unrelated runtime file stops the Stage.

### 4.3 Docker drift/security scan

- [ ] Run:

```powershell
git diff --name-only eb9b4b20...HEAD -- Dockerfile requirements.txt bot
python -c "from pathlib import Path; files=[Path('bot/dz_preview_gate.py'),Path('bot/bot.py'),Path('bot/fastapi_http_policy.py')]; text=chr(10).join(p.read_text(encoding='utf-8') for p in files); assert 'VERCEL_AUTOMATION_BYPASS_SECRET' not in text; print('NO_VERCEL_SECRET_OK')"
python -c "from bot.dz_preview_gate import is_dz_preview_hostname; assert not is_dz_preview_hostname('evil.vercel.app'); assert not is_dz_preview_hostname('sella-git-x-partizan005s-projects.vercel.app.evil.example'); print('PREVIEW_HOST_FAIL_CLOSED_OK')"
```

Expected Docker runtime delta: only `bot/bot.py`, `bot/dz_preview_gate.py`, and `bot/fastapi_http_policy.py`. `Dockerfile` and `requirements.txt` must remain unchanged.

### 4.4 Push and Draft PR

- [ ] Only after all checks above are green:

```powershell
git push -u origin stage/telegram-preview-gate
```

- [ ] Create Draft PR to `main` titled `Stage: DZ Telegram Preview Gate`.
- [ ] PR body records: private superadmin `/preview`, temporary share links only, FastAPI canonical CORS owner, no SQL/schema, no production URL change, no permanent Vercel secret, full backend test result, and required controlled Docker deploy before merge.
- [ ] Verify remote HEAD, exact PR file list, and CI. A runner failure before test steps is recorded separately and does not replace the mandatory local suite.

---

## Task 5 — Controlled Docker DZ deployment and production regression check

### 5.1 Pre-deploy evidence

- [ ] Record:

```powershell
git rev-parse HEAD
git status --short
git diff --name-status eb9b4b20...HEAD -- Dockerfile requirements.txt bot
```

Require clean tree, reviewed SHA, no dependency/Dockerfile changes, and only the three expected runtime files.

### 5.2 Deploy exact reviewed commit

- [ ] Update Docker DZ to the exact reviewed Preview Gate commit using the existing Timeweb pin/deploy workflow.
- [ ] Do not change Vercel production configuration, Supabase, or PR #98 frontend deployment.

### 5.3 Immediate regression check

- [ ] Verify:

1. Docker health/readiness returns green;
2. CPU/RAM stays normal and does not return to the prior OOM pattern;
3. buyer `/start` works;
4. normal `Открыть DZ` still opens `sella-chi.vercel.app`;
5. production buyer catalog loads;
6. seller runtime remains healthy;
7. payments/subscriptions are unchanged;
8. no duplicate Telegram polling conflict appears.

Any production regression triggers immediate rollback to the last verified stable Docker commit.

---

## Task 6 — First real Telegram Preview smoke with PR #98, then Stage closeout

### 6.1 Generate a fresh share link

- [ ] Generate a fresh temporary Vercel share URL for PR #98 head `8ccfab60cc0ac1fca6c65011d1d607f61ef9734b`.
- [ ] Never place the token in GitHub comments, logs, screenshots, or source files.

### 6.2 Open it through Telegram

- [ ] In the buyer bot private admin chat send `/preview <fresh share URL>`.

Expected:

- command is deleted best-effort after successful validation;
- bot replies only `DZ Preview готов.` with one `DZ Preview` WebApp button;
- Vercel protection remains enabled;
- preview opens inside Telegram;
- genuine Telegram `initData` is present;
- `/public-catalog` reaches the production FastAPI API without CORS error.

### 6.3 Security smoke

- [ ] A malformed/look-alike preview URL gets generic rejection and no button.
- [ ] A non-admin/private mismatch cannot obtain a button. Use a fake structurally valid-looking URL for denial testing so the real share token never leaves the admin chat.

### 6.4 PR #98 iPhone smoke

- [ ] Test the same PDP in Telegram light and dark themes.

Require:

- no legacy `Магазин: Leroi Men` line;
- size is `41`, not `41²`;
- canonical circular color swatch, not legacy square control;
- seller → variants → description order;
- media and sticky CTA usable;
- size/color selection works;
- add-to-cart works;
- reopening the PDP restores variants correctly.

Screenshots must not expose `_vercel_share`.

If PR #98 fails, keep it Draft and fix it on its own branch. Preview Gate must not absorb PDP fixes.

### 6.5 Merge order and Stage report

- [ ] Merge Preview Gate only after backend tests, production deploy health, unauthorized denial, and real Telegram preview all pass.
- [ ] Pin/deploy Docker DZ to the merged Preview Gate commit if the branch deployment was temporary and recheck health.
- [ ] Only then decide PR #98 merge from its real Telegram smoke.

Final Stage report records:

- **Changed:** one shared Preview Gate policy, private `/preview`, canonical FastAPI preview CORS, tests.
- **Verified:** full backend suite, production health, normal buyer path, unauthorized denial, real Telegram preview path.
- **Risks closed:** accidental production routing change, arbitrary Vercel origin access, look-alike URL injection, permanent bypass-secret exposure, duplicate CORS ownership.
- **Remaining:** PR #98 result and unrelated legacy NEVO/aiohttp debt as separate work.
- **Next Stage:** finish PR #98 only if its real Telegram smoke is green.

## Rollback

If Preview Gate causes a production regression:

1. repin Docker DZ to the last verified stable commit;
2. verify health/readiness, buyer `/start`, production catalog, and seller runtime;
3. keep or return Preview Gate PR to unmerged state as appropriate;
4. keep PR #98 Draft;
5. investigate the canonical backend owner rather than masking the failure in frontend.

No SQL rollback is required.
