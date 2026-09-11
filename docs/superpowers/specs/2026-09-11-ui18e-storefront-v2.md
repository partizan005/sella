# UI18E — Storefront V2 Design Freeze

Date: 2026-09-11
Branch: `ui/ui18e-storefront-v2`
Base: `44ffb7b7c3b380a6f2dd3f9b04a7e79b46c9c451` (UI18C iPhone UAT-green routing fix)
Status: DESIGN FROZEN

## Goal

Replace the legacy seller-profile-style storefront with a product-first DZ storefront that continues the visual language of Home V2 while behaving as an independent buyer surface.

The storefront must answer, in order:
1. Where am I?
2. Can I trust this shop?
3. What does it sell?
4. Can I find something relevant quickly?
5. What can I buy now?

The architecture follows the agreed product-finding principles used throughout DZ: Home = discovery, Catalog = navigation, PLP = choice. Storefront V2 is a shop-scoped PLP, not a second Home page and not a seller profile.

## Frozen buyer experience

### 1. Dedicated storefront surface

The store is rendered as its own logical page: `storefrontPage`.

It must not render the marketplace Home hero, Home trust strip, Home promo rail, Home recommendations, or Home sections underneath the shop.

The current legacy `shopBanner` presentation becomes hidden while Storefront V2 is active. Legacy data/actions may still be reused as authorities.

### 2. Compact store identity

Above the product list show only conversion-relevant information:

- store logo
- store name
- truthful rating + review count when available
- short description, max two visual lines
- compact secondary `Подписаться` / subscribed action
- overflow `•••` for share and secondary actions

Do not show:

- a large store hero before products
- a large standalone Share CTA
- `На DZ с ...` in the header
- invented `Проверенный магазин`, `Хит`, `Популярное`, or other trust labels without an explicit authority/data contract
- duplicated rating blocks

If optional data is absent, remove the row cleanly; never render empty placeholders such as `— отзывов` or blank delivery rows.

### 3. Shop navigation

Immediately after identity:

- horizontally scrollable category chips derived only from this shop's eligible products
- first chip: `Все`
- canonical categories reuse DZ taxonomy from Catalog V2 (`Одежда`, `Обувь`, `Косметика`, `Аксессуары`, `Парфюмерия`)
- audience is not mixed into category chips; gender/audience remains a filter dimension
- shop-scoped search field
- filter action
- result count
- sort action

Search, filter, category and sort changes must not leave the shop context.

### 4. Product-first grid

Products appear immediately after the compact browse controls in a two-column grid using the established DZ Home/Product-card visual language.

Reuse the existing product-card data model and visual tokens. Storefront cards retain:

- image
- favorite action
- product name
- current price
- previous price + real discount when present
- rating/review count when available

Remove the shop-name line from cards because the seller context is already explicit.

### 5. Commercial promo placement

At most one automatic commercial block may appear after the first 4–6 visible products.

Initial UI18E promo authority is price data only:

- derive from `price` and `previous_price`
- render only when there are at least 2 genuinely discounted products and the maximum valid discount is at least 15%
- copy may be `Скидки до X%`
- clicking it applies the shop's real discounted-product state/filter; it must not fabricate scarcity or popularity

If eligibility is not met, omit the block entirely.

No seller-created storefront banners, campaign editor, AI ranking, paid promotion, or recommendation engine are part of UI18E.

### 6. Secondary trust zone

After the merchandise flow, provide compact expandable/row actions for available information:

- reviews
- delivery
- exchange/returns
- about the shop
- contact seller only when a real supported contact/action exists

These details remain accessible but must not push products below the first meaningful viewport.

`Похожие магазины` is excluded from the main storefront flow. If introduced in a later Stage, it belongs only after the shop assortment is exhausted.

## Data and authority

No SQL/DDL is required.

Reuse the existing trusted contracts:

- `GET /public-catalog?shop=<slug>` for the active shop, published products, variants, buyer-safe seller data and merchandising
- existing review summaries from trusted backend reads
- `POST /shop-subscriptions/status`
- `POST /shop-subscriptions/set`
- existing favorite mutations
- existing share flow

Do not expose `sellers.created_at`; the approved design no longer requires `На DZ с ...`.

Browser code must not query Supabase directly for new storefront data or authorization.

## Frontend architecture

Add isolated UI18E assets:

- `webapp/js/dz-storefront-v2.js`
- `webapp/css/dz-storefront-v2.css`

Load them from `webapp/js/frontend-composition.js` with build marker `UI18E.0`.

`marketplace-app.js` remains the legacy data/action authority. Changes there are limited to the smallest explicit page integration required:

- add `storefrontPage` to the hard-coded `updatePage()` page list
- add `storefrontPage` to Telegram BackButton eligibility if UI18E does not fully own that binding itself

Do not move business logic into the new UI module.

`dz-stores-routing.js` remains the UI18C navigation authority for Stores Index origin/back behavior. UI18E must integrate with it rather than replace it, preserving the already UAT-green atomic path:

`Stores Index -> Storefront -> Back -> Stores Index -> Back -> Home`

A store opened from Home/deep link uses the appropriate origin and must not inherit Stores Index history incorrectly.

## State preservation

When a buyer opens a PDP from Storefront V2 and goes Back, restore:

- selected shop category
- query
- filters
- sort
- storefront scroll position

Bottom navigation exits the storefront cleanly to the chosen canonical destination and clears stale shop UI state.

No Home flash is allowed during storefront navigation.

## UI states

UI18E must explicitly support:

- loading
- active store with products
- active store with zero eligible products
- search/filter with zero results
- shop unavailable/deactivated
- missing logo
- missing description
- no reviews/rating
- no delivery/return text
- light theme
- dark theme

## Accessibility and mobile constraints

Primary authority is iPhone Telegram WebView.

- touch targets must remain comfortably tappable
- horizontal category rail must not create page-level horizontal overflow
- controls need semantic labels and pressed/selected states
- text truncation must not hide prices or primary actions
- filter sheet reuses existing PLP interaction patterns
- light/dark theme follows Telegram/DZ tokens, not duplicated hardcoded theme logic

## Non-goals

UI18E does not redesign:

- Home
- Catalog Hub
- PDP
- cart/checkout
- Stores Index merchandising Control Plane
- seller workspace
- backend authorization
- Supabase schema/RLS

No unrelated cleanup or NEVO compatibility rename is part of this Stage.

## Acceptance criteria

1. Storefront is an independent surface; no Home content is visible underneath it.
2. Products are reachable without scrolling through delivery/returns/profile blocks.
3. Categories/search/filter/sort are shop-scoped.
4. Product cards match current DZ visual language and omit redundant shop name.
5. Discount promo is data-backed or absent.
6. Subscribe/favorite/share continue to use current trusted actions.
7. `Stores -> Store -> Back -> Stores` has no Home flash.
8. PDP opened from store returns to the same storefront state and scroll position.
9. Bottom nav exits cleanly.
10. Light and dark iPhone Telegram WebView UAT pass.
11. Existing Home, Catalog, PDP and UI18C Stores Index show no visual/behavior regression.
12. No SQL/DDL and no new browser-side Supabase authority are introduced.
