# Stage 13.4 — Native cart and checkout

## Scope

Stage 13.4 moves the buyer cart, checkout flow and successful-order screen to the final Telegram-native NEVO design system.

## UI changes

- Cart products are grouped by seller in native opaque sections.
- Product photo, price, read-only variants, low stock, quantity controls, favorites and removal have one hierarchy.
- Cart summary shows item count, seller count, savings and the final total.
- Checkout is split into native sections for delivery, contacts, payment and order summary.
- Delivery tabs expose correct ARIA state and support Telegram haptic selection.
- The success screen uses a one-shot check animation and success haptic.
- Light/dark themes, safe area and reduced motion are supported.

## Functional guarantees preserved

- Server-authoritative checkout through `/send-order`.
- Telegram `initData` verification before checkout.
- Stable idempotent `checkout_id` retries.
- Exact SKU/shared-pool stock validation before and during checkout.
- Multi-seller order split and seller contacts.
- Existing pickup and Ozon delivery semantics.

## CSS cleanup

Cart/checkout/success ownership was removed from the major legacy layers. The final owner is:

`webapp/css/nevo-native-cart-checkout.css`

The new stylesheet contains no `!important` and no permanent blur.
