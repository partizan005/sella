# NEVO Security Stage 12.3.1 — trusted backend catalog

Date: 2026-07-29

## Purpose

Restore buyer catalog, own-shop profile, category counts, and superadmin reads after direct browser permissions were removed in Stage 12.3.

## Controls

- Backend accepts only a Supabase secret key or legacy service-role key.
- Publishable and anon keys are rejected at backend startup.
- Buyer catalog is returned by `/public-catalog` through an explicit public-field allowlist.
- Buyer frontend no longer queries `products`, `sellers`, or `product_variant_catalog` directly.
- Own seller profile is loaded through Telegram-verified `/verify-seller`.
- Product shop, delivery, return, and pickup data reuse the sanitized catalog payload.
- Superadmin and seller backend routes use the privileged server client.
- API version: `3C.19.1`.
- Bot build: `3C.8.2`.

## Required environment

Configure one backend-only variable in Timeweb App Platform:

- `SUPABASE_SERVICE_ROLE_KEY` — legacy service-role JWT, or
- `SUPABASE_SECRET_KEY` — `sb_secret_...`.

Never place either value in frontend files or Git.
## Timeweb runtime lock

- `bot/requirements.txt` delegates to the audited root `requirements.txt`.
- The Timeweb-injected FastAPI stack is pinned to compatible, audited versions.
- Pydantic is pinned to `2.13.4`, which satisfies both aiogram and the Timeweb builder.
- The final lock is installed in a clean Python 3.11 environment, checked with `pip check`, imported, compiled, and audited before commit.
