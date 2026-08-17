# Stage 17.8 — Observability & Sentry Readiness Runbook

## Scope

Stage 17.8 adds production diagnostics without changing DZ Marketplace URLs,
Telegram usernames, payment behavior, Platega review content, database schema,
or the bot singleton-lease model.

Runtime contracts:

- `/health/live` proves only that the process and HTTP loop are alive;
- `/health/ready` proves Supabase connectivity and, when explicitly enabled,
  DZ Seller webhook registration;
- every API response carries `X-Request-ID`;
- critical runtime events are one-line JSON records;
- legacy stdout/stderr is scrubbed before it reaches platform logs;
- Sentry is optional and fail-open. No DSN means `sentry=disabled`, not a
  startup failure.

## Timeweb environment

Set these only on backend runtime applications. They are not frontend/Vercel
variables.

| Variable | Required | Recommended value | Notes |
|---|---:|---|---|
| `SENTRY_DSN` | For Sentry only | Secret DSN from the Sentry Python project | Store as a secret; never paste it into source, tickets, or logs. |
| `SENTRY_ENVIRONMENT` | No | `production` | Defaults to `production`. |
| `SENTRY_RELEASE` | No | deployed Git commit SHA | Falls back to the Stage 17.8 service release label. |
| `SENTRY_TRACES_SAMPLE_RATE` | No | `0.05` | Clamped to `0..1`; health and Telegram webhook transactions are always dropped. |
| `SENTRY_STARTUP_CHECK` | Temporary | `true` for one restart | Sends one safe startup event. Remove it after verification. |
| `READINESS_CACHE_TTL_SECONDS` | No | `15` | Successful Supabase checks are cached; allowed range `2..60`. |
| `READINESS_FAILURE_CACHE_TTL_SECONDS` | No | `5` | Failed checks are cached briefly; allowed range `1..30`. |
| `READINESS_DATABASE_TIMEOUT_SECONDS` | No | `3` | Supabase readiness timeout; allowed range `0.5..10`. |

Do not enable Sentry automatic logs. Stage 17.8 intentionally disables the
logging integration and captures only scrubbed exceptions and fixed-name
operational events.

## Safe activation

1. Create one Sentry Python project for the backend. Use service tags to split
   `nevo-api`, `dz-marketplace-bot`, `dz-seller-bot`, and the bot supervisor.
2. Add `SENTRY_DSN`, `SENTRY_ENVIRONMENT=production`,
   `SENTRY_TRACES_SAMPLE_RATE=0.05`, and temporarily
   `SENTRY_STARTUP_CHECK=true` to the API and bot Timeweb apps.
3. Restart/redeploy without changing public URLs or Telegram configuration.
4. Confirm platform logs contain `observability.initialized` with
   `sentry_enabled=true` and `observability.startup_check_sent`.
5. Confirm the safe `observability.startup_check` event appears in Sentry with
   the expected `service`, `runtime_role`, `environment`, and `release` tags.
6. Remove `SENTRY_STARTUP_CHECK`; do not leave a recurring synthetic event.
7. Run:

   ```bash
   python scripts/live_release_smoke_check.py
   ```

8. Confirm the marketplace bot lease heartbeat continues and DZ Seller webhook
   readiness is either `ready` (when enabled) or `disabled` (when intentionally
   disabled).

The current Platega bank review requires the bot/site to remain online. Keep the
platform liveness probe on `/health/live`; use `/health/ready` for deployment
gates and external monitoring unless the platform supports distinct liveness
and readiness probes.

## Suggested alerts

Configure Sentry alerts for:

- any `api.fatal`, `marketplace_bot.fatal`, `dz_seller.fatal`, or
  `bot.supervisor.fatal` event;
- any `bot.child.exited` operational event;
- a first, fourth, or tenth consecutive
  `seller_webhook.registration_retry` exception;
- `readiness.database_failed`;
- a sustained increase in unhandled HTTP 5xx events.

Do not alert on ordinary 4xx responses, successful health probes, or successful
Telegram webhook deliveries.

## Privacy guarantees

- Request bodies, form fields, cookies, authorization headers, query strings,
  client IPs, Telegram init data, usernames, chat/user IDs, emails, and phones
  are not emitted by the structured logger.
- The Sentry SDK uses `send_default_pii=false`, no local variables, no source
  context, no request bodies, no breadcrumbs, and no automatic logging capture.
- A final recursive scrubber removes common Telegram tokens, JWTs, Supabase
  keys, bearer tokens, Sentry DSNs, emails, phones, and secret query values.
- Performance envelopes retain endpoint timing but remove child spans that can
  contain outgoing URL filters or identifiers.

## Triage

1. Copy the `X-Request-ID` returned to the client.
2. Search Timeweb JSON logs for the same `request_id`.
3. In Sentry, filter by the `request_id`, `service`, `runtime_role`, and
   `release` tags.
4. Check `/health/ready`:
   - `database=timeout|unavailable` means Supabase connectivity;
   - `seller_webhook=config_invalid` means an enabled webhook lacks valid
     configuration;
   - `seller_webhook=registration_retry` means Telegram registration is being
     retried with bounded backoff.
5. Never ask a user to send Telegram init data, bot tokens, authorization
   headers, or full request payloads for diagnosis.

## Rollback

Telemetry-only rollback: remove `SENTRY_DSN` and redeploy. The app continues
with structured/redacted platform logs and reports `sentry=disabled`.

Code rollback: restore the previous known-good Git commit using the normal
deployment workflow. Do not rename or disable `@dz_seller_bot`, do not change
the approved project URL, and do not toggle seller webhook mode merely to
disable Sentry.

