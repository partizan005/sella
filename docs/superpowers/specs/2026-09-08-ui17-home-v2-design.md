# DZ UI17 — Home V2 Design

Date: 2026-09-08
Status: APPROVED DESIGN
Base: `ui/ui16d-native-sheet-swipe` @ `cc98f07c1416fdebaab0dbd2a105c2d0c0478f87`
Target branch: `ui/ui17-home-v2`

## Product intent

Home V2 turns the existing buyer Home from a hero + expandable category list + newest-products page into a Telegram-native marketplace storefront that improves discovery, trust, seller visibility and repeat browsing without imitating a large general-purpose marketplace.

DZ is Russia-first. Local availability/pickup may be surfaced when truthful, but the Home architecture must not limit growth to one city or region.

## Canonical visual direction

Approved direction is the second Home V2 mockup as the visual/marketplace foundation, combined with the audience switcher from the first mockup.

Both light and dark themes are canonical. DZ/Telegram blue remains the system action color. Red/pink is reserved for merchandising/promo accents and must not become a global UI action color.

## Final hierarchy

1. Buyer topbar
   - DZ wordmark
   - compact value caption: `Больше, чем покупки в Telegram`
   - Notifications action
   - Favorites action

2. Global search
   - placeholder: `Поиск товаров, брендов и магазинов…`
   - search icon
   - global discovery filter action

3. Audience switcher
   - `Мужчинам`
   - `Женщинам`
   - `Унисекс`
   - `Все`
   - last selection persists locally
   - this is a preference, never a hard access wall

4. One hero spotlight
   - one active visual, not an auto-rotating carousel
   - managed by DZ Control Plane
   - target can be category/product/shop/none
   - content must never intentionally route to an empty category
   - copy may vary by audience when Control Plane V2 is introduced

5. Trust strip
   - `Проверенные магазины`
   - `Актуальное наличие`
   - `Выгодные предложения`
   - `Поддержка в Telegram`
   - no unsupported promise such as universal fast delivery

6. Popular categories
   - visual photo tiles
   - only categories that currently contain eligible published products are visible
   - no tiny product-count copy during early low-supply stage
   - CTA: `Все →`

7. Primary product rail
   - launch label: `Популярное сейчас` or `Стоит посмотреть`
   - do not claim `Для вас` until sufficient behavioural data exists
   - product card: image, favorite, name, current price, previous price/discount when real, seller identity, seller rating only when trustworthy data exists

8. Promo / discount module
   - promotional red accent and red `Смотреть →` CTA are approved
   - displayed only when enough real discounted products exist
   - discount percentage is derived from real catalog data; never hard-code `50%`
   - fallback title when percentage promotion is weak: `Выгодные предложения`

9. `Магазины DZ`
   - eligible active stores only
   - a store with no eligible products is not promoted
   - show real rating only when meaningful; otherwise use neutral trust/status copy, never fabricated ratings

10. `Новинки`
   - subtitle: `Свежие поступления от магазинов DZ`
   - real newest eligible products

11. Compact seller acquisition CTA
   - `Продаёте товары?`
   - `Откройте магазин в DZ и продавайте внутри Telegram.`
   - `Стать продавцом →`
   - visually quieter than buyer commerce modules

12. Existing bottom navigation remains canonical
   - Главная / Категории / Корзина / Заказы / Профиль

## Audience semantics

The Home audience switch must reuse canonical product metadata rather than infer gender from image/name.

Reliable audience signals:
- `products.extra_fields.audience` where present (`men`, `women`, `unisex`, later `kids`)
- perfume may temporarily normalize a legacy gender subcategory when `extra_fields.audience` is absent

Rules:
- `Все`: all eligible products
- `Мужчинам`: explicit men + unisex
- `Женщинам`: explicit women + unisex
- `Унисекс`: explicit unisex only
- unknown audience is never guessed into men/women/unisex; it remains available in `Все`

The audience preference can influence Home merchandising and search prioritization, but must never make other catalog content inaccessible.

## Empty and low-data rules

Home V2 is adaptive and self-compressing:
- empty categories are hidden
- empty product modules are hidden
- empty stores are hidden from the store rail
- insufficient-discount promo is hidden or uses truthful neutral copy
- no fake recommendation/personalisation copy
- no fake ratings or sales counts
- no empty visual placeholders after load failure; use existing error/offline patterns

## Data ownership

Existing public catalog remains source of truth for products, variants and embedded public seller metadata.
Existing PLP audience/filter semantics should be reused instead of duplicated where practical.
Home content configuration remains trusted-Control-Plane owned.

Current `home_banners` schema is Stage 16.1 and currently represents three slots. Home V2 changes the buyer presentation to one hero. Any database/API contract change required for audience-aware hero scheduling must be handled as a separate reviewed Control Plane V2 migration with an exact SQL/DDL plan before execution.

## Architecture

Prefer a dedicated Home V2 owner:
- `webapp/js/dz-home-v2.js`
- `webapp/css/dz-home-v2.css`
- composed by `webapp/js/frontend-composition.js`

Avoid further growth of `marketplace-app.js`. Core may expose/call one narrow Home V2 render hook after catalog load, but business logic and Home DOM composition live in the dedicated owner.

Do not rewrite `webapp/index.html` wholesale. Reuse the stable `#homePage` shell and existing navigation/search/product entry points, then progressively compose Home V2 from the dedicated runtime.

## Control Plane

Phase 1 reuses the current trusted `/public/home` banner source safely and presents one active hero.

Phase 2 (only after Home buyer UAT) may extend Control Plane to manage:
- audience-aware hero variants
- promo module copy/target/schedule
- curated category imagery/order
- optional store/editorial modules

Content management must remain deploy-free.

## UAT gates

Buyer iPhone Telegram WebView is required before freeze:
- light + dark theme
- male / female / unisex / all switching
- preference persists after reopen
- empty categories never appear
- favorite heart opens favorites
- search remains usable and filter action behaves correctly
- hero target navigation works
- promo percentage is truthful
- seller cards open correct stores
- product cards/favorites work
- no horizontal overflow
- no stale WebView assets after cache revision change
- bottom-nav state remains correct

## Explicitly out of scope for UI17 buyer shell

- ML recommendations
- geolocation/local-only Home
- fake personalised `Для вас`
- loyalty/cashback
- paid seller ads
- large-scale promotion engine
- arbitrary direct database access from browser
