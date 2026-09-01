# DZ Telegram Preview Gate — Design

Date: 2026-08-31
Refreshed: 2026-09-01
Status: Approved in chat; implementation verified on refreshed branch
Branch: `stage/telegram-preview-gate`
Current base: `main` at `9a99afe3de2c97c28e199bec99b8d4d624494dae`

## Goal

Create a safe, reusable way to open any future DZ Vercel Preview deployment as a real Telegram WebApp before merge, while keeping production routing, Vercel Deployment Protection, Telegram authorization, Supabase, and public users unchanged.

The immediate use case is visual smoke testing PR #100 (`stage/pdp-post-merge-polish`) on an iPhone inside Telegram before merge.

## Current state

- The buyer bot hard-codes the production Mini App base URL: `https://sella-chi.vercel.app/index.html`.
- All normal buyer buttons use that production URL through `WebAppInfo`.
- The browser shell fails closed when Telegram `initData` is missing.
- The API verifies Telegram `initData` server-side using the bot token and rejects stale or invalid signatures.
- Vercel Preview deployments are protected by Vercel Deployment Protection.
- The API CORS allowlist contains the production frontend, `https://web.telegram.org`, and `null` for Telegram Desktop.
- Vercel provides temporary share URLs that bypass Deployment Protection for a specific preview without disabling protection globally.
- The Preview Gate branch has been refreshed onto current `main` without force-push/history rewrite.

## Chosen approach

Use temporary Vercel share URLs with a private superadmin-only Telegram command.

Example operator flow:

1. A PR/branch gets a Vercel Preview deployment.
2. A temporary Vercel share URL is generated outside the bot.
3. The superadmin sends `/preview <share-url>` to the buyer bot in a private chat.
4. The bot validates the actor/chat and URL strictly.
5. The bot returns a `WebAppInfo` button named `DZ Preview` containing that validated share URL.
6. Telegram opens the preview as a real Mini App and supplies genuine Telegram `initData`.
7. The preview frontend calls the existing DZ production API.
8. The API accepts the browser origin only when it is an approved DZ Vercel preview origin; protected operations still require their existing Telegram/server-side authorization.

No preview URL becomes the normal buyer URL, and normal buyer buttons remain production-only.

## Why this approach

### Preferred over a permanent Vercel automation bypass secret

A permanent project-wide bypass secret would have to be placed in runtime configuration or exposed in a Telegram URL. That creates a long-lived credential with broader scope than needed.

Temporary Vercel share links already solve the Deployment Protection problem with limited lifetime and do not require adding a new secret to DZ runtime configuration.

### Preferred over a separate preview project/gateway

A second project would add another deployment topology, domains, environment variables, ownership rules, and operational maintenance. That is unnecessary for this need.

## Security model

### Command authorization

`/preview` is available only when all of the following are true:

- the chat is private;
- Telegram actor ID equals the existing DZ platform `ADMIN_CHAT_ID` authority;
- chat ID equals that same admin authority;
- the message is not forwarded;
- the supplied URL passes strict DZ preview validation.

Ordinary buyers, sellers, groups, channels, forwarded commands, and other private users cannot obtain a preview button.

The implementation reuses the existing server-side `ADMIN_CHAT_ID` authority rather than introducing a second admin identity source.

### Preview URL validation

The bot treats the supplied URL as untrusted input.

A valid URL must:

- use `https`;
- contain no username or password component;
- use no explicit port;
- have no fragment;
- belong to the DZ Vercel project/team hostname family only;
- be a preview/deployment hostname under the known `partizan005s-projects.vercel.app` namespace;
- not be the production hostname or known project/main aliases;
- include exactly one non-empty `_vercel_share` query parameter;
- remain within a conservative maximum URL length;
- contain no control characters.

Validation uses parsed URL components, not substring matching.

Examples rejected by policy include:

- `http://...`
- `https://sella.example.com/...`
- `https://sella-git-main-partizan005s-projects.vercel.app.evil.example/...`
- `https://user:pass@...`
- a valid-looking Vercel host without `_vercel_share`
- the normal production DZ URL
- the project/main Vercel aliases

The bot never echoes the raw share URL in response text or logs.

The original valid `/preview` command is deleted on a best-effort basis after validation to reduce accidental token exposure in chat history. Failure to delete does not affect the preview flow.

Unexpected handler failures are fail-contained. Observability records only a fixed event name and exception type, never the URL, share token, or exception message.

### Telegram authorization remains authoritative

The Preview Gate does not trust browser-side user IDs.

Existing backend Telegram signature verification remains unchanged and authoritative. The preview frontend gets no privileged backend capability merely because its origin is accepted by CORS.

Allowing the preview origin through CORS only allows the browser to send requests; protected operations must still pass their existing Telegram/server-side authorization checks.

### Vercel Deployment Protection remains enabled

The Stage does not disable Vercel Deployment Protection globally or for production.

The preview uses only Vercel's temporary share mechanism for the specific deployment being tested. No permanent Vercel bypass credential is stored by DZ.

## CORS design

The canonical FastAPI HTTP policy owns the browser-origin decision. Preview Gate adds a narrow predicate for DZ-owned Vercel preview origins.

Allowed origins remain:

- `https://sella-chi.vercel.app`
- `https://web.telegram.org`
- `null`
- exact HTTPS origins matching the DZ project/team Vercel preview hostname family

The Vercel preview matcher is anchored to the known project/team namespace. It does not allow arbitrary `*.vercel.app` origins.

Expected hostname forms include project deployment and Git branch aliases, for example:

- `sella-<deployment>-partizan005s-projects.vercel.app`
- `sella-git-<branch>-partizan005s-projects.vercel.app`

Known production/project/main aliases are explicitly rejected by preview policy.

Unknown origins fail closed by receiving no usable `Access-Control-Allow-Origin` grant.

Responses vary by `Origin`, preventing an intermediary from reusing an origin-specific CORS response for another origin.

## Components

### `bot/dz_preview_gate.py`

Pure policy owner. Responsibilities:

- parse and validate DZ Vercel preview hostnames;
- validate temporary Vercel share URLs;
- validate preview origins for CORS;
- parse the `/preview` command argument;
- enforce exact admin/private-chat/non-forwarded authorization.

It has no Telegram network calls, Vercel API calls, secrets, or persistent state.

### `bot/dz_preview_bot.py`

Thin buyer-bot adapter. Responsibilities:

- register the `/preview` command through the existing aiogram dispatcher;
- install the handler ahead of legacy/FSM message handlers so active state cannot swallow it;
- call the pure policy owner;
- return generic denials/errors without leaking validation detail;
- best-effort delete the valid incoming command;
- return one `DZ Preview` `WebAppInfo` button;
- fail-contain unexpected delivery errors and sanitize observability.

### `bot/dz_bot_entrypoint.py`

Composition point for the `@dz_app_bot` polling runtime. It installs the existing brand/payment-readiness composition and the Preview Gate adapter before entering the proven marketplace bot runtime.

Normal production WebApp routing is not changed.

### `bot/fastapi_http_policy.py`

Canonical FastAPI HTTP policy owner. Responsibilities for this Stage:

- retain existing production/Telegram CORS behavior;
- accept only strict DZ-owned Vercel preview origins through `is_allowed_dz_preview_origin`;
- fail closed for unknown origins by omitting `Access-Control-Allow-Origin`;
- emit `Vary: Origin`;
- leave Telegram `initData` verification and protected endpoint authority unchanged.

Legacy aiohttp `bot/api.py` is intentionally untouched.

### Tests

- `tests/backend/test_dz_preview_gate.py` covers pure validation/security boundaries.
- `tests/backend/test_dz_preview_bot.py` covers aiogram registration, authorization, token non-leakage, handler ordering and fail containment.
- `tests/backend/test_fastapi_preview_cors.py` covers CORS allow/deny behavior and existing-origin regression.

## Data flow

```text
Git branch / PR
      |
      v
Vercel Preview deployment
      |
      v
Temporary Vercel share URL
      |
      v
/preview <url> in private superadmin chat
      |
      v
DZ buyer bot validates actor + URL
      |
      v
Telegram WebAppInfo button
      |
      v
Telegram WebView + genuine initData
      |
      +----> Vercel preview frontend
                    |
                    v
             DZ production API
                    |
          strict CORS origin check
                    |
          existing Telegram auth checks
```

## Error handling

- Missing URL: short usage message and no button.
- Unauthorized actor/chat/forwarded message: no preview button; generic refusal.
- Invalid/malicious URL: generic `Недопустимая DZ Preview ссылка.` response.
- Valid URL but expired Vercel share token: Vercel denies access; generate a fresh share URL and retry.
- API CORS rejection: fail visibly during smoke testing; no production fallback or frontend workaround.
- Telegram `initData` invalid/expired: existing backend behavior remains authoritative.
- Telegram/button delivery error: fail-contained and logged without URL/token/error-message content.

## Testing and verification

### Unit / contract tests

The refreshed targeted suite covers, among other cases:

1. valid branch preview share URL accepted;
2. valid deployment preview share URL accepted;
3. missing/empty/duplicate `_vercel_share` rejected;
4. HTTP rejected;
5. credentials rejected;
6. explicit ports rejected;
7. fragments rejected;
8. production/project/main hostnames rejected;
9. look-alike suffix domains rejected;
10. unrelated Vercel projects rejected;
11. non-superadmin actors rejected;
12. non-private chats rejected;
13. forwarded commands rejected;
14. handler ordering preserved;
15. raw share token never appears in response/observability;
16. production CORS origin remains accepted;
17. valid DZ preview origin accepted;
18. arbitrary/look-alike Vercel origins rejected;
19. `web.telegram.org` and `null` behavior preserved;
20. unknown origins receive no usable CORS grant;
21. `Vary: Origin` is emitted.

### Refreshed verification evidence

On the refreshed branch, with test-only canonical `schemathesis==4.25.0` installed in a temporary CI verifier:

- targeted Preview Gate suite: **65 passed, 1 warning**;
- Python syntax/compile for all four runtime files: **GREEN**;
- full backend suite on Preview Gate branch: **17 failed, 291 passed, 44 warnings, 8 errors**;
- full backend suite on exact base `9a99afe3de2c97c28e199bec99b8d4d624494dae`: **17 failed, 226 passed, 44 warnings, 8 errors**;
- failing/error test identities are identical on branch and base: **25 vs 25**;
- **NEW_BAD=0**.

The +65 passing tests are the Preview Gate targeted coverage. Existing backend red items remain baseline debt and are not broadened into this Stage.

### Deployment verification

This Stage changes bot/API runtime code, so controlled deployment is required after source verification.

Before deployment:

- verify the exact reviewed commit being deployed;
- verify live Timeweb role-to-instance mapping;
- verify Docker input remains limited to expected runtime files;
- verify there is no unrelated backend drift.

After deployment:

- `/health/live` and `/health/ready` remain healthy;
- `/start` production behavior unchanged;
- normal `Открыть DZ` still opens `sella-chi.vercel.app`;
- buyer catalog still loads normally;
- seller bot/runtime health unaffected;
- `/preview` unavailable to unauthorized users;
- `/preview` with a real temporary share URL opens inside Telegram;
- the preview catalog reaches the API successfully with genuine `initData`;
- PR #100 PDP can be visually checked on iPhone in light and dark themes.

## Rollback

Rollback is straightforward because there are no schema or data changes.

If deployment regresses production behavior:

1. repin the affected runtime role(s) to the previously verified stable commit;
2. verify `/start`, catalog, API health/readiness, and seller webhook health;
3. leave PR #100 unmerged;
4. inspect Preview Gate failure separately.

No SQL rollback is required.

## Scope boundaries

In scope:

- superadmin-only `/preview` entry;
- strict temporary share URL validation;
- narrow DZ preview CORS support;
- tests;
- controlled deployment to the two existing runtime roles;
- real Telegram/iPhone preview smoke.

Out of scope:

- disabling Vercel Deployment Protection;
- storing Vercel credentials in Supabase or frontend;
- adding a preview table/schema;
- changing the production Mini App URL;
- changing buyer/seller business logic;
- changing payments;
- changing PDP code in PR #100;
- building a general-purpose URL opener;
- automatic Vercel API integration inside the bot;
- unrelated backend/brand debt cleanup.

## Success criteria

The Stage is complete only when:

1. production DZ behavior remains unchanged;
2. unauthorized users cannot obtain a preview WebApp button;
3. arbitrary external or Vercel URLs are rejected;
4. Vercel Deployment Protection stays enabled;
5. the superadmin can open a current DZ PR preview as a true Telegram WebApp;
6. the preview can call the existing API with real Telegram `initData`;
7. a real iPhone Telegram smoke test is performed before merging the frontend PR;
8. no SQL/Supabase schema changes are required.
