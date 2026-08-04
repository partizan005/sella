# Stage 13.11.2 — Personal Profile Center and Color Correction

This corrective stage closes two remaining buyer-profile regressions without changing checkout, inventory, reviews, seller-admin, or superadmin behavior.

## Changes

- Adds a dedicated `profile-v2-identity--centered` marker to the personal profile header.
- Uses a strong component-owned selector to force the avatar, name, username, and Telegram status into a centered vertical stack.
- Stops fallback profile icon styles from overriding semantic color classes.
- Preserves semantic colors for orders, favorites, notifications, appearance, home-screen, help, support, and platform management.
- Updates buyer asset/runtime cache markers to `3C.33.2`.
- Adds a permanent regression check for profile alignment and icon ownership.

No SQL changes are required.
