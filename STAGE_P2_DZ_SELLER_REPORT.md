# Stage P2 — DZ Seller Bot Foundation

## Audit
- Platega confirmed that a separate Telegram bot is sufficient; no second Mini App or custom domain is required for moderation.
- Existing Payment Core is reused: `seller_subscription_orders`, `seller_payment_transactions`, and `dz_apply_subscription_order(...)` remain authoritative.
- Existing marketplace bot keeps its own `telegram-polling` lease.
- No SQL/DDL is required for this stage.

## Changed
- Added isolated `bot/dz_seller_bot.py` using only `DZ_SELLER_BOT_TOKEN`.
- Added separate distributed polling lease `telegram-polling-dz-seller`.
- Added Business (9,990 RUB / 30 days) and Pro (19,990 RUB / 30 days) seller software plans.
- Added explicit pre-checkout disclosure that the purchase is 30-day access to seller software functions in `@dz_app_bot` and is not a physical-goods purchase.
- Added seller subscription status lookup by authoritative Telegram ID.
- Added documents/support/marketplace navigation.
- Kept provider checkout fail-closed: no charge is created until Platega is actually connected.
- Extended the existing bot supervisor to start the DZ Seller child only when `DZ_SELLER_BOT_TOKEN` is configured.
- Added seller-child health observability.
- Added permanent Stage P2 regression coverage to the main regression gate.

## Security
- No reuse of the marketplace `BOT_TOKEN` by DZ Seller.
- No Mini App `initData` or browser auth is introduced.
- No Stars/XTR/sendInvoice path exists in DZ Seller.
- Seller identity comes from Telegram server-side update identity and is matched to `sellers.telegram_id`.
- No provider credentials or secrets are exposed to frontend/client code.
- Existing Payment Core remains the future payment authority.

## Verification plan
- Python syntax for the new bot and supervisor.
- Full existing NEVO/DZ regression suite plus Stage P2 regression.
- Review branch diff against `main`.
- Merge only after clean Gate.
- Production activation requires setting `DZ_SELLER_BOT_TOKEN` in the existing Timeweb bot service environment and restarting the app.
- After restart verify `seller_configured=true`, `seller_child_alive=true`, the separate lease heartbeat, and `/start` in `@dz_seller_bot`.

## Remaining
- Real Platega checkout adapter and authenticated callback are a separate Stage P3 after merchant credentials/endpoints are available.
- Marketplace subscription purchase CTAs should be redirected to `@dz_seller_bot` only after the new bot is live and verified.
