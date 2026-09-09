# DZ UI18B — Catalog Hub V2 Design

Date: 2026-09-09
Status: APPROVED DESIGN
Base branch: `ui/ui17-home-v2`
Base HEAD at audit: `7174be9380d9abc9b05699da81283386ccbb4e05`

## Product intent

UI18B turns the buyer Catalog Hub from a duplicated category gallery into a fast Telegram-native shopping index. The Catalog must help the buyer understand what is inside each top-level category and jump directly to a real subcategory with minimal navigation depth.

Canonical product-finding model:
- Home = discovery, merchandising and inspiration
- Catalog = navigation, taxonomy and speed
- PLP = products, filters and sorting
- PDP = purchase decision

The Catalog must not behave like a second Home and must not use oversized editorial category imagery as its main content.

## Approved direction

Approved option: **DZ Hybrid C**.

Each visible top-level category is rendered as one full-width horizontal card containing:
- a compact representative category image
- category name
- truthful product count
- up to four real subcategory chips
- a compact `Ещё N` affordance only when additional real subcategories exist
- category navigation from the card body / chevron
- direct PLP navigation from a subcategory chip

The visual language must reuse the canonical UI18A buyer palette and Telegram-native density. Images support recognition; text and subcategory actions remain the primary navigation surface.

## Category order and naming

Canonical top-level order:
1. `clothes` → `Одежда`
2. `shoes` → `Обувь`
3. `beauty` → `Косметика`
4. `accessories` → `Аксессуары`
5. `perfume` → `Парфюмерия`

The legacy Catalog label `Красота` is removed. Buyer-facing naming must match the Home V2 canonical label `Косметика`.

## Empty-category rule

Approved rule: **Variant A — hide empty categories**.

A top-level category is visible only when the current public buyer catalog contains at least one eligible product in that category. The buyer must never be shown a `0 товаров` category card or a navigation dead end.

When the first eligible product appears in a previously empty category, the category appears automatically from catalog data; no deploy is required for that content change.

If a category has products but no products currently contain a non-empty `subcategory`, the top-level category card remains visible and simply renders without fake subcategory chips.

## Subcategory truthfulness

Subcategory chips are data-derived only.

Rules:
- use only non-empty real `product.subcategory` values found in the current public catalog
- never invent chips such as `Худи`, `Часы` or `Сумки` when no matching product data exists
- deduplicate labels after trimming whitespace
- preserve the stored buyer-facing label rather than guessing or renaming it in UI18B
- display at most four direct chips on the card
- when more than four real subcategories exist, show `Ещё N`
- `Ещё N` opens the full top-level category in UI18B; it does not introduce a second accordion or nested Catalog layer

Current live-data audit at design time showed sparse taxonomy, including real values such as `Брюки`, `Пальто`, `Рубашки`, `Кроссовки`, `Сандалии`, `Туфли`, and perfume legacy `Женский`, with several products still having an empty subcategory. UI18B must adapt to sparse data rather than mask it with invented taxonomy.

## Navigation behavior

Top-level card tap:
- calls the existing category navigation flow
- opens the corresponding PLP with no new subcategory restriction

Subcategory chip tap:
- must stop propagation so it does not also trigger the card action
- calls the existing `navigateToCategory(category, { subcategory })` path
- therefore reuses the existing PLP filter store and does not duplicate filter state or introduce a new router

`Ещё N`:
- opens the full top-level PLP
- does not expand the Catalog card in UI18B

The current `navigateToCategory()` implementation already accepts `subcategory` and applies it through the canonical PLP filter store. UI18B must reuse that contract.

## Catalog screen hierarchy

Final Catalog Hub order:
1. existing buyer / Catalog page header
2. Catalog search entry
3. `Категории` section title
4. dynamic one-column DZ Hybrid category cards
5. canonical bottom navigation

Remove from the Catalog Hub:
- the legacy two-column category image grid
- the duplicated `Быстрый выбор` section
- the redundant `Все` action beside the `Категории` heading
- placeholder Lucide category media where a real canonical category asset is available
- the hidden decorative `DZ` kicker / description remains non-essential; no new marketing copy is added to Catalog

Catalog contains no promo banner, editorial rail, store rail or recommendation module in UI18B.

## Card composition and geometry

Target mobile composition:
- one column
- page inline padding: 16px
- inter-card gap: 10–12px
- category card target min-height: approximately 128–136px
- category card radius: approximately 20–22px
- card internal padding: approximately 14px
- representative image: approximately 88×88px
- image radius: approximately 18px
- title: approximately 18–20px, strong weight
- product count: approximately 13px, secondary text
- subcategory chips: approximately 30px high, compact pill radius, 7–8px gaps
- chevron uses a compact but accessible tap target

These dimensions are design targets, not permission to break existing buyer max-width or safe-area rules. Final CSS must remain visually balanced on the project iPhone/WebKit viewport and must not introduce horizontal overflow.

## Visual tokens

Do not introduce a new Catalog color system.

Reuse UI18A canonical buyer surfaces:

Light:
- page `#F4F6F8`
- surface `#FFFFFF`
- strong surface `#EEF1F4`

Dark:
- page `#11161C`
- surface / nav `#1B222A`
- strong surface `#242C35`

Use existing `--nv-*` buyer tokens / aliases so Catalog follows the accepted Light/Dark foundation. No warm legacy nav colors and no unrelated gradients.

## Category imagery

Use the existing canonical category image assets already referenced by the buyer app where available:
- clothes: `ChatGPT clothes.png?v=2`
- shoes: `ChatGPT shoes.png?v=2`
- beauty: `ChatGPT beauti.png?v=2`
- accessories: `ChatGPT acces.png?v=2`
- perfume: `ChatGPT parfem.png?v=2`

UI18B must stop using icon-only placeholders for Accessories / Perfume when their canonical image assets are available.

The image must remain secondary to text navigation and must not become a large editorial tile.

## Data flow and ownership

Source of truth remains the existing trusted backend public catalog flow:
1. `marketplace-app.js` loads `/public-catalog`
2. product data is normalized and stored in `window._catalog`
3. category-specific arrays continue to be exposed through `window._products`
4. Catalog Hub V2 derives a read-only presentation model from the already-normalized buyer catalog
5. navigation delegates to existing `openCategory()` / `navigateToCategory()` / PLP filter store contracts

UI18B does not query Supabase directly from the browser and does not introduce a second public catalog API.

Preferred ownership:
- new `webapp/js/dz-catalog-hub-v2.js` — pure Catalog Hub model + DOM renderer
- new `webapp/css/dz-catalog-hub-v2.css` — Catalog V2 visual owner
- `webapp/js/frontend-composition.js` — loads the dedicated V2 CSS/runtime with a build token
- `webapp/index.html` — retains a stable Catalog shell/root but removes the legacy duplicated static gallery/list markup
- `webapp/js/marketplace-app.js` — only a narrow render hook after normalized catalog data is ready; no new Catalog business logic is to be embedded here

Avoid growing `marketplace-app.js` with a second renderer. Keep model derivation testable as pure functions in the dedicated module.

## Home audience correction included in UI18B

Buyer-visible Home audience rail becomes:
- `Мужчинам`
- `Женщинам`
- `Все`

Standalone `Унисекс` is removed from the visible Home control only. `unisex` remains valid product metadata.

Matching semantics remain:
- `Мужчинам` = men + unisex
- `Женщинам` = women + unisex
- `Все` = all eligible products

Legacy saved preference migration:
- if `dz_home_audience` contains `unisex`, normalize it to `all`
- write the normalized value back so the removed visible state cannot persist indefinitely
- unknown values also normalize safely to `all`

Do not delete or remap underlying `extra_fields.audience = unisex` product data.

Perfume audience architecture is **not** refactored in UI18B. The existing perfume PLP still treats `subcategory` as `Для кого`; the canonical perfume audience/facet migration remains UI18D and requires its own reviewed design / data-compatibility work.

## Already-closed trust strip geometry

The Home trust/service icon-container widening requested before UI18B is already implemented and contract-tested on the current branch:
- icon container `46×40`
- radius `16px`

UI18B must not touch trust icon glyphs, semantic colors, text, vertical rhythm or container geometry unless a proven regression is discovered.

## Error and sparse-data behavior

Catalog renderer must tolerate:
- catalog loading before data is available
- zero total products
- category with products but no subcategories
- duplicate subcategory values
- missing category image source
- long Russian subcategory labels
- stale/legacy audience preference `unisex`

Failure behavior:
- do not invent categories or subcategories
- do not show stale cards from a previous successful load after the catalog has been cleared
- use existing buyer loading/error/offline behavior rather than introduce a new global error system
- no horizontal scroll caused by chips; chips wrap within the card

## Security / architecture risks

UI18B is read-only buyer presentation and navigation. It introduces no privileged mutations, SQL/DDL, RLS changes, seller/admin authority or secrets.

Security requirements:
- no direct browser Supabase query for taxonomy
- no interpolation into inline JavaScript from untrusted product data
- render dynamic labels through DOM text APIs / existing escaping rules
- category keys are restricted to the known buyer category set
- navigation uses existing category/PLP APIs

## TDD implementation gates

Before implementation changes, add failing unit contracts for the new design.

Required RED coverage:
1. Catalog model hides a category with zero products
2. Catalog model keeps a category with products even when no subcategory exists
3. real subcategories are trimmed, deduplicated and exposed as chips
4. no invented subcategories appear
5. first four real subcategories are direct chips and remaining count is truthful
6. category names use canonical `Косметика`
7. Catalog legacy `Быстрый выбор` markup is absent
8. redundant `Категории → Все` action is absent
9. Accessories and Perfume use their canonical image assets instead of placeholders
10. subcategory action delegates to `navigateToCategory(category, { subcategory })`
11. Home exported visible audience list is `men`, `women`, `all`
12. legacy stored `unisex` preference migrates to `all`
13. men/women matching still includes unisex products
14. trust icon geometry remains `46×40` / `16px`
15. UI18A light/dark canonical buyer surface contract remains green

Then implement the minimum code required to turn the new tests GREEN.

## Verification

Fresh verification after implementation must include:
- new UI18B unit contract
- existing UI17 Home merchandising / Home V2 contracts adjusted only where the approved audience contract intentionally changed
- existing UI16C PLP architecture tests
- existing UI17 trust glyph/geometry tests
- existing UI18A buyer surface unification test
- relevant buyer Playwright smoke in Chromium mobile
- relevant buyer Playwright smoke in iPhone WebKit when locally available

GitHub Actions quota must not be treated as the primary verification source; use fresh local/preview evidence.

## Regression check

Explicitly verify that UI18B does not alter:
- UI16B Profile Seller Hub geometry
- UI16C PLP filter/sheet geometry beyond normal use of the existing subcategory contract
- UI16D sheet swipe behavior
- UI17.5 trust strip appearance
- seller workspace/storefront behavior
- Orders
- cart/checkout
- notifications
- backend / Supabase / Control Plane
- bottom-nav canonical behavior

## Preview / UAT gate

After tests pass and the agreed code is committed/pushed:
- verify Vercel preview is READY
- verify preview deployment SHA exactly matches the branch HEAD
- verify preview target is non-production / `null`
- production remains untouched

Required iPhone Telegram WebView UAT:
- Light Catalog
- Dark Catalog
- cards fit without horizontal overflow
- category card opens full PLP
- chip opens correct filtered PLP
- back navigation returns correctly
- empty categories are absent
- categories with sparse taxonomy still render correctly
- Home shows only `Мужчинам / Женщинам / Все`
- old `unisex` local preference does not produce an invisible selected state
- trust strip remains unchanged

Do not freeze UI18B before iPhone Telegram WebView approval.

## Out of scope

- perfume audience/facet migration (UI18D)
- new Stores Index / `Все магазины` routing (UI18C)
- public Storefront V2 / seller storefront redesign (UI18E)
- Control Plane category ordering / featured subcategory merchandising
- SQL/DDL or taxonomy migration
- seller editor taxonomy redesign
- new recommendation engine
- Home hero / product card / promo / stores redesign
- Profile redesign
- production deploy
