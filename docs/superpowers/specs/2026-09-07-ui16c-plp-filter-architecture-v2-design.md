# DZ UI-16C — PLP Filter Architecture V2 Design

## Goal

Replace the always-expanded catalog control panel with one reusable mobile-first PLP filter architecture for Clothes, Shoes, Beauty, Accessories, Perfume, and future DZ categories. Products must appear immediately below a compact category header, scoped search, filters/sort actions, and removable active chips.

## Source of truth

- Design branch: `ui/ui16c-plp-filter-architecture-v2`.
- Parent: UI16B profile-clean-icon candidate `3bcdc66f0f83eb74484a57b06c9d22937101fdaf`.
- UI16B is profile-only and does not change seller metrics, seller authority, backend authority, payments, Supabase schema/RLS, or the approved profile information order.

## Audit findings

The current owner is `webapp/js/marketplace-app.js`.

- One global `activeFilters` object serves all five category pages.
- The state includes subcategory, preset, halal, pickup city, discount, stock, and sorting.
- Only `sortBy` is persisted in `localStorage`; URL and browser navigation do not serialize PLP state.
- `navigateToCategory()` resets the global filters from options when a category changes.
- `renderCategoryFilters()` renders all available subcategory chips and all common filters directly above the product grid.
- The category search button calls `openSearch()`, which clears `currentCategory`; it is not a real in-category search.
- `applyCategoryFilters()` owns product filtering and sorting. No backend or Supabase authority changes are necessary.

## Options considered

1. Keep a horizontally scrolling control rail and reduce its labels.
   - Lowest implementation cost, but still leaves competing equal-weight controls above products.
2. Keep only quick toggles above products and move the rest to a sheet.
   - Better, but creates an arbitrary split that must be duplicated for every category.
3. **Recommended: compact PLP actions plus one schema-driven filter sheet.**
   - The PLP has only search, filters, sort, active chips, and products. Filter capabilities come from a reusable category schema and are progressively disclosed in one sheet.

## Architecture

### Canonical state

Introduce one in-memory PLP state model scoped by category:

```js
{
  category: 'clothes',
  query: '',
  filters: {
    subcategory: '',
    halalOnly: false,
    pickupCity: '',
    onlyDiscount: false,
    inStock: false
  },
  sortBy: 'newest'
}
```

- Product filtering remains client-side and uses the already-loaded catalog.
- A pure normalization/default helper owns safe values.
- A pure category-capability helper determines which filters a category may expose.
- Sorting is a distinct value from filtering, so it has its own action and does not inflate the filter count.
- Category switching restores that category's state for the active session; it must not leak a subcategory or city into a different category.
- Back navigation and returning from a PDP retain the source PLP state and restore its scroll position.
- No seller/admin identifier, API authority, or URL is trusted or added by this Stage.

### Category capability schema

Every category consumes the same schema interface:

```js
{
  category: 'clothes',
  fields: ['subcategory', 'onlyDiscount', 'inStock', 'pickupCity'],
  searchFields: ['name', 'brand', 'article', 'description']
}
```

Common fields are available only when their data exists in the active category. Beauty and Perfume may expose `halalOnly`; it is not hardcoded as a separate PLP implementation. Future categories add a schema entry and data capabilities, not a copied renderer.

### PLP surface

The regular page order is fixed:

1. category header;
2. real scoped search;
3. two peer controls: `Фильтры` and `Сортировка`;
4. active chips, only when filters are active;
5. product grid or empty result state.

The reset control does not remain on the PLP. Each active chip removes only its own filter. Search has its own clear control. Product count is descriptive, not a primary action.

### Filter and sort sheets

- The Filter sheet renders only fields enabled by the category schema.
- Selection uses a draft state while the sheet is open.
- `Сбросить` clears the draft only when it differs from defaults.
- A sticky bottom area contains the primary `Показать товары` action and result count.
- Apply commits the draft once, closes the sheet, preserves the top-of-grid position, and triggers existing selection haptics.
- Sort is a separate compact sheet/control with one selected option.
- Overlay/backdrop close must discard un-applied filter draft changes.
- This Stage uses the existing overlay/sheet owner and does not implement swipe-down gestures. Markup and state must not depend on a future gesture owner.

### Accessibility and Telegram WebView constraints

- Buttons expose labels and selected state with `aria-pressed` / native selection semantics.
- Minimum control height is 44px.
- Sheets use the established Telegram-native overlay, focus handling, and safe-area spacing patterns.
- No horizontal control rail is required for filtering; active chips may wrap or use the established overflow-safe pattern without creating document-level horizontal scroll.
- Light and dark themes use existing DZ tokens, with no new color system.

## Non-goals

- No native swipe-down mechanics.
- No server-side search/filter endpoint.
- No Supabase schema, RLS, storage, payment, seller, or admin changes.
- No profile changes after UI16B freeze.
- No replacement of product-card, catalog-card, bottom-navigation, haptic, or navigation owners.

## Test and release gate

Targeted contracts must be RED before production code changes, then GREEN:

1. unit contract for the schema/state, scoped search, sorting separation, active chips, reset, category switch, and state isolation;
2. Playwright PLP fixture on Chromium mobile and iPhone WebKit:
   - dark and light themes;
   - scoped search;
   - filter sheet apply/discard/reset;
   - sort selection;
   - active chip removal;
   - empty results;
   - category switching;
   - PDP back navigation and scroll restoration;
   - bottom navigation/haptics;
   - no horizontal overflow;
3. source syntax and targeted CI owner;
4. Vercel Preview inspection only; no production deployment.

The GitHub Actions runner-level failure observed for UI16B must be diagnosed separately before treating any remote workflow as passing.
