# NEVO Stage 12.6 — Seller Profile Workspace

## Goal

Extend the Stage 12.5 buyer profile with a backend-verified seller workspace without weakening Telegram authorization or adding direct browser access to Supabase.

## Seller profile

The seller sees an additional workspace only after `/verify-seller` returns an owned seller record for verified Telegram `initData`.

The workspace contains:

- branded shop header with logo, status and current plan;
- product, order, revenue and view counters;
- primary actions for adding a product and processing orders;
- dashboard, products, analytics and shop profile routes;
- subscription management;
- buyer-facing shop preview;
- safe shop sharing.

The buyer profile, favorites, buyer orders, theme and Telegram write-access controls remain available to sellers because a seller can also purchase from other shops.

## Security boundaries

- Seller visibility is controlled by the backend response, never by `initDataUnsafe` or a browser Telegram ID.
- Seller metrics use `/seller-analytics`, which resolves the shop from verified Telegram `initData`.
- No direct Supabase client was added to the marketplace profile.
- Shop text is rendered through `textContent`.
- Shop logos are restricted through `safeHttpsUrl` and created with DOM APIs.
- Telegram write access remains a notification preference and is not used for authorization.

## Admin deep links

The profile routes sellers to existing admin functions:

- `tab=dashboard`
- `tab=products`
- `tab=orders`
- `tab=stats`
- `tab=profile`
- `action=add-product`
- `sheet=subscription`

`admin.html` processes these launch intents only after the authenticated seller and product state have loaded.

## Versions

- Marketplace frontend: `3C.22.0`
- Admin shell: `3C.16.0`
- Bot marketplace runtime: `3C.22.0`

## Verification

Run:

```text
python -m py_compile bot/bot.py bot/api.py
python scripts/dependency_lock_check.py
python scripts/security_regression_check.py
node --check webapp/js/marketplace-app.js
node scripts/write_access_regression_check.js
node scripts/storage_migration_regression_check.js
node scripts/seller_profile_regression_check.js
```
