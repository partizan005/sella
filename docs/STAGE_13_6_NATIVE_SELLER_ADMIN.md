# Stage 13.6 — Native Seller Admin

## Scope

The seller workspace is moved to one opaque Telegram-native design owner.

- dashboard metrics and attention feed;
- product catalogue, filters, editor and exact inventory controls;
- seller order processing;
- analytics;
- shop profile, appearance and subscription sheets;
- light and dark themes;
- safe-area and reduced-motion support.

## Structural changes

- Seller navigation is no longer a bottom dock. It is a sticky workspace tab rail below the top bar.
- `admin.css` and `admin-shell.css` are removed.
- `nevo-native-admin.css` is the only seller-admin design owner.
- Permanent bars and cards are opaque; no Liquid Glass or background blur is used.
- Product form legacy dark inline surfaces are replaced with reusable native classes.

## Version

- Seller Admin UI: `3C.17.0-native-seller-workspace`
- Marketplace runtime remains `3C.30.0`; no backend or SQL changes are required.
