# NEVO Security Audit — Stage 8

## Scope

Stage 8 adds an append-only audit journal for security-sensitive actions performed by sellers and the NEVO superadmin.

## Logged actions

- seller registration submission;
- seller approval, rejection, blocking, unblocking and deletion;
- manual plan changes and successful subscription payments;
- recurring subscription renewal changes;
- product creation, editing and deletion;
- exact SKU inventory edits through the product update endpoint;
- shop profile and logo changes;
- order status changes;
- media uploads and deletions.

## Privacy guarantees

The journal does **not** store:

- Telegram `initData`;
- bot tokens, API keys or authorization headers;
- buyer phone numbers or delivery addresses;
- payment/provider charge identifiers;
- raw IP addresses or storage object paths.

Client IPs are stored only as keyed SHA-256 hashes. Metadata is recursively sanitized and capped in size before it reaches PostgreSQL.

## Database guarantees

Migration: `sql/20260727_stage8_append_only_audit_log.sql`

- `public.audit_logs` has RLS enabled;
- `anon` and `authenticated` have no table access;
- writes are accepted only through the service-role RPC `nevo_append_audit_log`;
- a trigger rejects every `UPDATE` and `DELETE`, including privileged attempts;
- metadata must be a JSON object no larger than 8 KiB;
- journal rows use immutable correlation IDs and timestamps.

## Runtime behavior

For state-changing API routes, a `requested` event is written before the mutation. If the audit RPC is unavailable, the mutation is rejected with HTTP `503` and code `AUDIT_UNAVAILABLE`. A second `success` event is appended after the mutation is confirmed.

Bot-side events are best-effort so a confirmed Telegram payment cannot be invalidated solely because the journal is temporarily unavailable. Failures are printed as `[bot_audit]` errors for operator review.

## Superadmin viewer

The Superadmin Mini App includes a **Журнал** tab showing the latest 100 sanitized events. The browser never reads `audit_logs` directly; it receives a restricted response from `/superadmin-data` after Telegram superadmin verification.

## Version markers

- API: `3C.16.0`
- Bot: `3C.8.1`
- Health marker: `audit_log.mode = append-only-service-rpc`
