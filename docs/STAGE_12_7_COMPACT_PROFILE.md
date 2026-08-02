# Stage 12.7 — Compact profile and notification toggle

## UI

- Replaced the large notification card with a compact iOS-style toggle row.
- The toggle controls a server-side NEVO preference; switching it off suppresses automated buyer messages without pretending Telegram permission itself was revoked.
- Combined the four seller metrics into one compact 2x2 panel.
- Removed the duplicated “Управление магазином” list.
- Added four daily seller actions: add product, orders, products, statistics.
- Moved shop settings to the gear button in the seller hero.
- Made the plan pill open subscription management.
- Added storefront and share actions directly to the seller hero.
- Split lower profile functions into compact “Приложение” and “Помощь” groups.
- Increased safe bottom spacing above the fixed navigation.

## Security and behavior

- Notification preference is authenticated only with verified Telegram initData.
- Preference records are service-role only and protected by RLS/revoked browser roles.
- Direct bot conversations are not muted.
- Automated buyer order confirmations, status changes, price drops, and new-product messages honor the opt-out.
- Existing Telegram write access is requested only when the user turns the toggle on.
