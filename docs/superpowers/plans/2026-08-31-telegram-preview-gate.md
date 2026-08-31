# DZ Telegram Preview Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a reusable, superadmin-only way to open protected DZ Vercel Preview deployments as real Telegram WebApps before merge, without changing the production Mini App URL, disabling Vercel protection, adding SQL, or weakening Telegram authorization.

**Architecture:** Put all preview URL/origin/authorization rules in one pure shared module (`bot/dz_preview_gate.py`). Keep the marketplace bot integration thin via `bot/dz_preview_bot.py` and `bot/dz_bot_entrypoint.py`. Apply preview CORS only in the canonical production FastAPI HTTP boundary (`bot/fastapi_http_policy.py`). Do not modify legacy aiohttp CORS.

**Live runtime proof (2026-08-31):** current Timeweb logs confirm Docker DZ executes `DZ_RUNTIME_TARGET=fastapi` via `fastapi_runtime_entrypoint.py`; older `target=api` entries in the same log are historical pre-cutover entries. DZ MARKETPLACE executes `DZ_RUNTIME_TARGET=bot` via `bot_service.py`. This confirms the FastAPI CORS ownership used by the implementation.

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

## Implemented architecture

1. `bot/dz_preview_gate.py` owns strict Vercel preview URL/origin validation and superadmin authorization predicates.
2. `bot/fastapi_http_policy.py` owns production CORS acceptance for verified DZ preview origins while preserving production/Telegram origins and failing closed for unknown origins.
3. `bot/dz_preview_bot.py` owns the `/preview` Telegram adapter; it never logs or echoes the share token and keeps delivery failures out of the global aiogram error pipeline.
4. `bot/dz_bot_entrypoint.py` installs the Preview Gate adapter into the existing marketplace polling runtime without modifying normal production WebApp URLs.
5. No SQL, Supabase schema, payment, PDP, Dockerfile, or dependency changes are part of this Stage.

## Verification evidence

- Targeted Preview Gate suite on tested tree `dd7c3b414adcb07c70c26f03079854894021023d`: **64 passed**.
- Full branch backend: **17 failed, 290 passed, 44 warnings, 8 errors**.
- Base `c52db7e0cb806fa727260bddf8ade47c5396e19b`: **17 failed, 226 passed, 44 warnings, 8 errors**.
- The exact same 17 failures and 8 errors occur on base and branch; the +64 passes are the Preview Gate tests.
- Current head `0c33ecaa1629c362d97d2a5fd5788b8f609837ea` is file-identical to tested `dd7c3b4`; an exploratory aiohttp test was added and removed with zero net file diff.
- GitHub Actions remains unavailable because jobs fail before steps with no runner assignment; this is not counted as GREEN.

## Deployment plan

Do **not** merge PR #99 before the live smoke.

1. Deploy exact branch commit `0c33ecaa1629c362d97d2a5fd5788b8f609837ea` to the two existing Timeweb roles only.
2. Docker DZ must keep `DZ_RUNTIME_TARGET=fastapi` and all existing environment variables/resources/domains unchanged.
3. DZ MARKETPLACE must keep `DZ_RUNTIME_TARGET=bot` and all existing environment variables/resources/domains unchanged.
4. Verify Docker DZ `/health/live` and `/health/ready`, Seller webhook readiness, and normal buyer API traffic.
5. Verify DZ MARKETPLACE buyer `/start` and normal `Открыть DZ` still open production `sella-chi.vercel.app`.
6. Verify unauthorized `/preview` requests are denied.
7. Use a temporary Vercel share URL for PR #98 and run `/preview <share-url>` from the existing superadmin private chat.
8. Open the resulting `DZ Preview` button inside Telegram on iPhone and smoke PR #98 light/dark PDP plus catalog/API access.
9. Only after the smoke succeeds, merge PR #99 and repin both Timeweb apps to the resulting main commit.

## Rollback

No schema/data rollback is required.

- Docker DZ rollback: `eb9b4b20f9650d7269159d84a55e526f589f5e2d`.
- DZ MARKETPLACE rollback: `c52db7e0cb806fa727260bddf8ade47c5396e19b`.
- After rollback verify `/health/live`, `/health/ready`, Seller webhook readiness, buyer `/start`, and production catalog.

## Success criteria

The Stage is complete only when production behavior remains unchanged, unauthorized users cannot obtain a preview button, arbitrary preview URLs/origins remain rejected, Vercel protection stays enabled, and the superadmin successfully opens PR #98 as a genuine Telegram WebApp before merge.
