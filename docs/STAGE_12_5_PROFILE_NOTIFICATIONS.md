# Stage 12.5 — Buyer profile and Telegram write access

## Scope

- Rebuilt the buyer profile as a compact account dashboard.
- Added a Telegram-native write-access request using `WebApp.requestWriteAccess`.
- The request is only triggered by an explicit user tap.
- `allows_write_to_pm` is used only to display permission state, never for authorization.
- Added a bot handler for Telegram's `write_access_allowed` service message.
- Added a dedicated final CSS layer (`profile-v2.css`) to isolate the redesign from legacy profile styles.

## UX

- Telegram identity card with profile photo or safe initial fallback.
- Fast access to orders and favorites.
- Dedicated notification permission card with enabled, disabled and unsupported states.
- Separate seller and superadmin groups.
- Compact settings, returns, support and home-screen actions.

## Security guarantees

- Backend authorization remains based on validated `initData`.
- The client-side permission flag is presentation-only.
- No permission prompt is shown automatically on page load.
- Refusing write access does not block catalog, checkout or orders.
- The bot records a sanitized audit event when Telegram confirms permission.
