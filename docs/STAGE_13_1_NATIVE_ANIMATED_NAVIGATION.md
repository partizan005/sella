# NEVO Stage 13.1 — Native animated navigation

## Goal

Replace the buyer marketplace floating capsule with one final Telegram-native bottom navigation component while preserving NEVO branding, page routing, badges, Telegram haptics and accessibility.

## What changed

- Added `webapp/css/nevo-native-navigation.css` as the single owner of buyer bottom navigation.
- Replaced Lucide navigation icons with four inline NEVO SVG icons.
- Added semantic tap animations:
  - Home assembles its roof/body/door.
  - Favorites performs one heart beat and fill pulse.
  - Cart swings while an item drops into the bag.
  - Profile redraws the head and shoulders.
- Added one Telegram `selectionChanged` haptic per navigation tap.
- Replays the animation even when the already active tab is tapped.
- Added animated cart/favorites badges when their count increases.
- Added `aria-current="page"` and dynamic accessible labels for badge counts.
- Added `prefers-reduced-motion` support.
- Replaced the old floating dock with a full-width opaque system bar, a thin top divider and iPhone safe-area support.
- Removed bottom-navigation rules from five legacy CSS owners:
  - `marketplace.css`
  - `navigation-refinement.css`
  - `buyer-ui-reset.css`
  - `no-liquid-glass.css`
  - `final-interface.css`

The search-only visibility rule remains in `marketplace.css`; visual ownership is now entirely in `nevo-native-navigation.css`.

## Security and business logic

No authorization, Telegram session verification, catalog, cart, favorites, orders, seller verification, payment or Supabase behavior was changed. The existing page functions remain the route handlers:

- `goHome()`
- `openFavorites()`
- `openCart()`
- `openProfile()`

## Runtime

- Marketplace build: `3C.26.0-native-navigation`
- Bot WebApp runtime: `3C.26.0`
- No SQL migration required.

## Verification

Run:

```text
node --check webapp/js/marketplace-app.js
node scripts/native_animated_navigation_regression_check.js
node scripts/native_design_foundation_regression_check.js
node scripts/profile_native_settings_regression_check.js
node scripts/seller_profile_regression_check.js
python scripts/security_regression_check.py
```
