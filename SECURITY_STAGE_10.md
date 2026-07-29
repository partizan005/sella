# NEVO Security Stage 10 — Verified online presence

Stage 10 fixes the `online_users.user_id` / `telegram_id` mismatch and makes online presence a backend-only, verified subsystem.

## What changed

- Telegram identity is taken only from verified `initData`.
- Browser code no longer writes or reads `online_users` directly.
- `public.online_users.user_id` is the canonical identity column.
- Old `telegram_id` data is migrated when that legacy column exists.
- Duplicate and invalid historical rows are removed before a unique user key is installed.
- Heartbeats use the service-only RPC `nevo_touch_online_user`.
- Superadmin online count uses `nevo_online_user_count` instead of selecting a missing column.
- Hidden/background tabs stop sending active-presence heartbeats.
- Returning to the app triggers an immediate heartbeat.
- Stale presence rows are removed by `nevo_cleanup_online_users` and an hourly backend worker.
- The table has RLS enabled and no direct `anon` or `authenticated` grants.

## Runtime defaults

- heartbeat interval: 20 seconds
- active user window: 45 seconds
- cleanup interval: 3600 seconds
- stale-row retention: 86400 seconds

Optional environment variables:

- `ONLINE_WINDOW_SECONDS`
- `ONLINE_CLEANUP_SECONDS`
- `ONLINE_RETENTION_SECONDS`

## Deployment order

1. Run `sql/20260728_stage10_verified_online_presence.sql` in Supabase SQL Editor.
2. Verify the table, RPC functions, RLS, and direct grants.
3. Run `python scripts/security_regression_check.py`.
4. Compile `bot/api.py` and `bot/bot.py`.
5. Deploy API `3C.18.0`.
6. Open the buyer app and then the superadmin panel.
7. Confirm the online count increases and no `online_users.telegram_id` error appears in Timeweb logs.

## Expected health output

`/health` includes:

```json
{
  "online_presence": {
    "identity": "verified-telegram-user-id",
    "storage": "service-only-postgres-rpc",
    "active_window_seconds": 45,
    "heartbeat_seconds": 20,
    "cleanup_seconds": 3600,
    "retention_seconds": 86400
  }
}
```
