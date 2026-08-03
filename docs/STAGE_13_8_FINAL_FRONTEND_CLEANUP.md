# Stage 13.8 — Final frontend cleanup

## Scope

This stage removes obsolete style ownership after the buyer, seller-admin and superadmin redesigns. It deliberately avoids deleting functional compatibility CSS that is still referenced by live components.

## Removed stylesheets

- `buyer-final-pass.css`
- `buyer-ui-reset.css`
- `checkout-profile-refinement.css`
- `final-interface.css`
- `home-categories-accordion.css`
- `home-refinement.css`
- `no-liquid-glass.css`

The removed files were either no longer linked, empty compatibility shells, or superseded by the Stage 13 native owners.

## Inline presentation cleanup

Static presentation was moved from HTML into component owners for:

- home shop banner and shop information rows;
- reviews and returns pages;
- fullscreen media controls, size guide and sharing icons;
- seller product form helpers;
- seller subscription renewal, warnings and consent rows;
- dynamic category labels, specification templates and validation messages.

Data-driven inline values such as chart percentages, media URLs and runtime visibility remain inline by design.

## Ownership

- shared tokens and utilities: `nevo-native-core.css`
- home and shop banner: `nevo-native-home-search.css`
- product media and size guide: `nevo-native-catalog-product.css`
- reviews and returns: `nevo-native-profile-orders.css`
- seller workspace: `nevo-native-admin.css`

## Builds

- Buyer runtime: `3C.31.0-native-cleanup`
- Seller admin: `3C.18.0-native-cleanup`
- Superadmin: `3C.22.0-native-cleanup`
- Bot WebApp runtime: `3C.31.0`

No SQL migration is required.
