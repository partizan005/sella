# DZ Telegram Preview Gate — Design

Date: 2026-08-31
Status: Approved in chat; design-only stage
Branch: `stage/telegram-preview-gate`
Base: `main` at `c52db7e0cb806fa727260bddf8ade47c5396e19b`

## Goal

Create a safe, reusable way to open any future DZ Vercel Preview deployment as a real Telegram WebApp before merge, while keeping production routing, Vercel Deployment Protection, Telegram authorization, Supabase, and public users unchanged.

The immediate use case is visual smoke testing PR #98 (`stage/pdp-ownership-cleanup`) on an iPhone inside Telegram before merge.

## Current state

- The buyer bot hard-codes the production Mini App base URL: `https://sella-chi.vercel.app/index.html`.
- All normal buyer buttons use that production URL through `WebAppInfo`.
- The browser shell fails closed when Telegram `initData` is missing.
- The API verifies Telegram `initData` server-side using the bot token and rejects stale or invalid signatures.
- Vercel Preview deployments are protected by Vercel Deployment Protection.
- The API CORS allowlist currently contains the production frontend, `https://web.telegram.org`, and `null` for Telegram Desktop.
- Vercel provides temporary share URLs that bypass Deployment Protection for a specific preview without disabling protection globally.
- Docker DZ is pinned separately. Comparing the stable Docker commit `eb9b4b20` with current `main` shows only frontend/test changes, not bot/backend drift.

## Chosen approach

Use temporary Vercel share URLs with a private superadmin-only Telegram command.

Example operator flow:

1. A PR/branch gets a Vercel Preview deployment.
2. A temporary Vercel share URL is generated outside the bot.
3. The superadmin sends `/preview <share-url>` to the buyer bot in a private chat.
4. The bot validates the URL strictly.
5. The bot returns a `WebAppInfo` button named `DZ Preview` containing that validated share URL.
6. Telegram opens the preview as a real Mini App and supplies genuine Telegram `initData`.
7. The preview frontend calls the existing DZ production API.
8. The API accepts the request only when both the preview origin is an approved DZ Vercel origin and normal Telegram authorization requirements are satisfied.

No preview URL becomes the normal buyer URL, and normal buyer buttons remain production-only.

## Why this approach

### Preferred over a permanent Vercel automation bypass secret

A permanent project-wide bypass secret would have to be placed in Timeweb or exposed inside a Telegram URL. That creates a long-lived credential with broader scope than needed.

Temporary Vercel share links already solve the Deployment Protection problem with limited lifetime and do not require adding a new secret to DZ runtime configuration.

### Preferred over a separate preview project/gateway

A second project would add another deployment topology, domains, environment variables, ownership rules, and operational maintenance. That is unnecessary for the current need.

## Security model

### Command authorization

`/preview` must be available only when all of the following are true:

- the chat is private;
- the Telegram actor is the existing DZ platform superadmin authority;
- the supplied URL passes strict DZ preview validation.

The implementation must reuse the existing server-side `ADMIN_CHAT_ID` authority rather than introducing a second admin identity source.

Ordinary buyers, sellers, groups, channels, and forwarded command messages must not obtain a preview button.

### Preview URL validation

The bot must treat the supplied URL as untrusted input.

A valid URL must:

- use `https`;
- contain no username or password component;
- use the default HTTPS port only;
- have no fragment;
- belong to the DZ Vercel project/team hostname family only;
- be a preview/deployment hostname under the known `partizan005s-projects.vercel.app` project namespace;
- not be the production hostname `sella-chi.vercel.app`;
- include a non-empty `_vercel_share` query parameter;
- remain within a conservative maximum URL length.

Validation must use parsed URL components, not substring matching.

Examples that must be rejected:

- `http://...`
- `https://sella.example.com/...`
- `https://sella-git-main-partizan005s-projects.vercel.app.evil.example/...`
- `https://user:pass@...`
- a valid-looking Vercel host without `_vercel_share`
- the normal production DZ URL

The bot must never echo the raw share URL in response text or logs.

The original `/preview` command message may be deleted on a best-effort basis after successful parsing to reduce accidental token exposure in chat history. Failure to delete must not affect the preview flow.

### Telegram authorization remains authoritative

The Preview Gate does not trust browser-side user IDs.

Existing backend Telegram signature verification remains unchanged and authoritative. The preview frontend gets no privileged backend capability merely because its origin is allowed by CORS.

Allowing the preview origin through CORS only allows the browser to send requests; protected operations must still pass their existing Telegram/server-side authorization checks.

### Vercel Deployment Protection remains enabled

The Stage must not disable Vercel Deployment Protection globally or for production.

The preview uses only the temporary share mechanism for the specific deployment/alias being tested.

## CORS design

The current API CORS middleware has a fixed origin set. The Preview Gate adds a narrow predicate for DZ-owned Vercel preview origins.

Allowed origins remain:

- `https://sella-chi.vercel.app`
- `https://web.telegram.org`
- `null`
- exact HTTPS origins matching the DZ project/team Vercel hostname family

The Vercel preview matcher must be anchored to the known project/team namespace. It must not allow arbitrary `*.vercel.app` origins.

The expected hostname forms include the project deployment and Git branch aliases, for example:

- `sella-<deployment>-partizan005s-projects.vercel.app`
- `sella-git-<branch>-partizan005s-projects.vercel.app`

Unknown origins must fail closed by receiving no usable `Access-Control-Allow-Origin` grant.

Responses that vary by accepted Origin should include `Vary: Origin` so an intermediary cannot reuse one origin-specific CORS response for another origin.

## Components

### `bot/bot.py`

Responsibilities:

- parse the `/preview` command;
- authorize the actor/chat;
- validate the supplied preview share URL through a narrow helper;
- return one Telegram inline `WebAppInfo` button;
- avoid logging or echoing the token;
- optionally best-effort delete the incoming command after successful validation.

This file does not call Vercel APIs and stores no Vercel credentials.

### `bot/api.py`

Responsibilities:

- identify approved DZ frontend origins;
- retain existing production/Telegram origin behavior;
- add only strict DZ Vercel preview-origin support;
- fail closed for unknown origins;
- emit `Vary: Origin` where appropriate.

No Telegram auth rules are weakened.

### Tests

Tests should cover the pure validation boundaries and regression behavior without requiring live Vercel or Telegram credentials.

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

- Missing URL: reply with a short usage message and no button.
- Unauthorized actor/chat: do not create a preview button. Use a generic refusal; do not expose validation details that help probe internal rules.
- Invalid/malicious URL: reject with a generic `Недопустимая DZ Preview ссылка` style message.
- Valid URL but expired Vercel share token: Vercel remains responsible for denying access; the user generates a fresh share URL and retries.
- API CORS rejection: preview should fail visibly during smoke testing; no production fallback or frontend workaround is allowed.
- Telegram `initData` invalid/expired: existing backend behavior remains authoritative.

## Testing and verification

### Unit / contract tests

At minimum test:

1. valid branch preview share URL accepted;
2. valid deployment preview share URL accepted;
3. missing `_vercel_share` rejected;
4. empty `_vercel_share` rejected;
5. HTTP rejected;
6. credentials in URL rejected;
7. custom port rejected;
8. fragment rejected;
9. production hostname rejected for `/preview`;
10. look-alike suffix domain rejected;
11. unrelated Vercel project rejected;
12. non-superadmin actor rejected;
13. non-private chat rejected;
14. production CORS origin still accepted;
15. valid DZ preview origin accepted;
16. arbitrary Vercel origin rejected;
17. existing `web.telegram.org` and `null` behavior preserved;
18. unknown origin receives no usable CORS grant.

### Local/static verification

- Python syntax/compile for changed backend files.
- Existing targeted bot/API tests.
- New Preview Gate tests.
- `git diff --check`.
- Exact changed-file audit before commit/push.

### Deployment verification

This Stage changes bot/API code, so a controlled Docker DZ deploy is required after local verification.

Before deployment:

- verify the exact commit being deployed;
- verify Docker input remains limited to the bot/runtime files expected by the current Dockerfile;
- verify there is no unrelated backend drift relative to the pinned stable runtime.

After deployment:

- `/start` production behavior unchanged;
- normal `Открыть DZ` still opens `sella-chi.vercel.app`;
- buyer catalog still loads normally;
- seller bot/runtime health unaffected;
- `/preview` unavailable to ordinary users;
- `/preview` with a real temporary share URL opens inside Telegram;
- the preview catalog reaches the API successfully with genuine `initData`;
- PR #98 PDP can finally be visually checked on iPhone in light and dark themes.

## Rollback

Rollback is straightforward because there are no schema or data changes.

If the deployment regresses production behavior:

1. repin Docker DZ to the previously verified stable commit;
2. verify `/start`, catalog, and health;
3. leave PR #98 unmerged;
4. inspect Preview Gate failure separately.

No SQL rollback is required.

## Scope boundaries

In scope:

- superadmin-only `/preview` entry;
- strict share URL validation;
- narrow DZ preview CORS support;
- tests;
- one controlled bot/API deployment for verification.

Out of scope:

- disabling Vercel Deployment Protection;
- storing Vercel credentials in Supabase or frontend;
- adding a preview table/schema;
- changing the production Mini App URL;
- changing buyer/seller business logic;
- changing payments;
- changing PDP code in PR #98;
- building a general-purpose URL opener;
- automatic Vercel API integration inside the bot.

## Success criteria

The Stage is complete only when:

1. production DZ behavior remains unchanged;
2. unauthorized users cannot obtain a preview WebApp button;
3. arbitrary external or Vercel URLs are rejected;
4. Vercel Deployment Protection stays enabled;
5. the superadmin can open a current DZ PR preview as a true Telegram WebApp;
6. the preview can call the existing API with real Telegram `initData`;
7. a real iPhone Telegram smoke test can be performed before merging a frontend PR;
8. no SQL/Supabase schema changes were required.
