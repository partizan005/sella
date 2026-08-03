# NEVO Stage 13.5 — Native buyer profile and orders

Stage 13.5 finishes the buyer-facing profile and purchase history while preserving the existing Telegram-authenticated backend, grouped checkout model, atomic inventory flow, and verified-review RPCs.

## Buyer profile

- The personal profile is marked as a dedicated native buyer surface.
- Identity, quick actions, notification access, settings, and help rows use the same restrained Telegram + NEVO visual language.
- Seller workspace remains in the existing `profile-v2.css`; Stage 13.5 does not change seller permissions or seller analytics.

## Order history

- Active and completed orders have native segmented tabs with live counters.
- A manual refresh action reloads the authenticated buyer's orders from `/my-orders`.
- Orders remain grouped by `checkout_id`; each seller sub-order keeps its own status and total.
- Product rows show photo, variants, quantity, price, and direct product navigation when a canonical product ID is available.
- Active orders show a three-step status path: assembly, shipped, completed.
- Delivery, address, payment, checkout reference, order IDs, and total are visible without exposing new private database fields.
- Completed orders can be repeated into the cart using current catalog data and current stock validation.

## Verified reviews

- Review actions remain available only for completed purchased items.
- The existing backend-only `/reviews/check`, `/submit-review`, and `/reviews/delete` flow is preserved.
- The review editor is now a native bottom sheet without Liquid Glass or inline styling.
- Editing and deleting a review update the local order state and product review aggregates.

## Design ownership

New stylesheet:

- `webapp/css/nevo-native-profile-orders.css`

It owns the final buyer profile, order history, status timeline, empty/loading/error states, and verified-review sheet. It contains no `!important` and no `backdrop-filter`.

## Versions

- Buyer WebApp: `3C.30.0-native-profile-orders`
- Bot WebApp runtime: `3C.30.0`

No SQL migration is required.
