# Stage 13.11.3 — Buyer Theme Isolation

## Goal

Make Auto, Light and Dark mutually exclusive resolved themes instead of mixing Telegram theme variables with explicit user choices.

## Changes

- Added `data-nevo-theme="light|dark"` and `data-nevo-theme-mode="system|light|dark"` before buyer UI render.
- Replaced direct native-token dependency on Telegram CSS theme variables with deterministic NEVO light and dark palettes.
- Kept Telegram `colorScheme` only as the resolver for Auto mode.
- Synchronized the Telegram header, app background and bottom bar with the resolved NEVO theme.
- Synchronized the browser `theme-color` meta tag and native form `color-scheme`.
- Made the boot splash follow the resolved NEVO theme instead of OS media independently.
- Updated buyer asset cache markers and bot WebApp runtime to `3C.33.3`.
- Added a source regression that prevents direct `--tg-theme-*` reintroduction into buyer native tokens.

## Scope

No API, checkout, order, inventory, review, seller-admin or superadmin business logic changed.

## Database

No SQL migration is required.
