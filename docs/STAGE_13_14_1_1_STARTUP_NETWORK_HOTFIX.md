# Stage 13.14.1.1 — Startup Network Hotfix

## Problem
A transient Telegram API timeout during `deleteWebhook` raised `TelegramNetworkError`
before polling started. Because the exception escaped `main()`, the combined API+bot
process exited and Timeweb restarted it repeatedly.

## Fix
- `deleteWebhook` is now best-effort.
- Up to three short retries are attempted.
- A Telegram network timeout no longer kills the HTTP API process.
- Polling starts afterward and uses aiogram's built-in reconnect behavior.
- Bot build: `3C.10.3`.

## Scope
Only `bot/bot.py` startup behavior changes. No SQL, orders, inventory, payments,
custom emoji data, or API authorization behavior is changed.
