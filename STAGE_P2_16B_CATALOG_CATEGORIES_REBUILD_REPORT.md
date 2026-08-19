# Stage P2.16B — Catalog / Categories Rebuild

## Status

Candidate-only buyer UX Stage on top of P2.16A. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

## Audit basis

The read-only audit found that the catalog data and conversion engine were already substantially stronger than the visible Catalog screen:

- `/public-catalog` remains the trusted public catalog source;
- existing `openCatalog` / `navigateToCategory` routing is stable;
- P2.12B already owns useful filters, sorting and category-scoped search;
- P2.15A already owns product media/grid consistency;
- the bottom-nav Catalog Hub duplicated category navigation with both `Категории` and `Быстрый выбор` blocks;
- each category page spent too much of the first viewport on a 108px decorative header before search, filters and products;
- category taxonomy is still hardcoded in multiple frontend/runtime locations and cannot become fully no-deploy until the planned Control Plane taxonomy Stage.

## Design decision

P2.16B does not rebuild trusted catalog or filter business logic. It rebuilds the discovery/navigation shell around them.

The new Catalog experience is:

1. compact `Каталог` title and one-line helper text;
2. immediate 46px search entry;
3. one Telegram-native grouped category list;
4. each category row shows its image, name, useful subcategory summary and live product count;
5. empty categories remain hidden using the already-existing P2.12A category-count behavior;
6. the duplicate Catalog Hub `Быстрый выбор` navigation is not rendered;
7. individual category pages use a compact transparent title/header with 52px image, useful summary and product count;
8. category search remains the existing P2.12B scoped-search path;
9. filters/sort and P2.15A product cards remain their existing owners.

## Ownership

P2.16B extends the already-existing buyer discovery/merchandising owner instead of adding another terminal stylesheet:

- Catalog navigation shell CSS: `webapp/css/dz-buyer-merchandising.css`;
- Catalog navigation shell runtime: `webapp/js/dz-buyer-merchandising.js`;
- product grid/detail remains `webapp/css/nevo-native-catalog-product.css`;
- filters/search conversion remains P2.12B;
- shared values come from P2.16A `--dz-*` tokens.

The ownership manifest records this split explicitly.

## Implementation

### Catalog Hub

The runtime replaces the legacy Catalog Hub children after the trusted marketplace boot completes. It consumes the existing `HOME_CATEGORY_CONFIG`, actual product-derived subcategories and the already-loaded `window._catalog`; it does not make another catalog request.

This deliberately leaves the old source markup as a pre-runtime fallback while removing it from the actual rendered application. The future Control Plane taxonomy Stage can remove the remaining hardcoded fallback when category metadata becomes backend-managed.

### Category pages

The runtime retires the old `native-catalog-header` / `native-catalog-search` presentation by changing those DOM elements to new `dz-category-*` shell classes. The old selector therefore does not compete in the cascade. Product grids and filters are not re-owned.

## Descendant regression compatibility

The first CI run exposed two brittle ancestor guards, not Catalog runtime defects:

- P2.12A rejected safe `Array.from(...)` because its browser-authority guard matched any generic `.from(` token. The guard is narrowed to actual Supabase surfaces (`supabase.from`, `window.supabase`, `createClient`, etc.) while keeping the original security intent.
- P2.16A still enforced its native five-file scope on descendant PRs that intentionally extend the ownership manifest. Its workflow is made native-base exact / descendant invariant, matching the established pattern used by earlier P2 Stages.

Both compatibility changes live only in this child candidate chain; P2.16A's verified branch remains unchanged.

## Security / architecture boundary

P2.16B adds:

- no SQL or DDL;
- no Supabase schema/RLS/storage changes;
- no backend or bot changes;
- no new public API endpoint;
- no seller/admin identity inputs;
- no direct database browser access;
- no payment or Platega changes;
- no production promotion.

The only API call in the touched buyer merchandising runtime remains the pre-existing read-only `/public/merchandising` ranking call from P2.12A.

## Known deferred architecture

Category add/reorder/rename/image/visibility without deploy is intentionally **not** solved in this UI Stage. P2.17A must move taxonomy metadata into the trusted Control Plane while preserving existing product category codes during migration.

## Verification contract

The Stage is candidate-ready only when:

- exact diff is limited to the eight declared files;
- Node/Python syntax and ownership JSON pass;
- P2.16B regression passes;
- P2.16A and the inherited P2 chain remain green in descendant-invariant mode;
- P2.12A merchandising and P2.12B filters/search regressions remain green;
- Vercel exact-head Preview reaches `READY` and serves the P2.16B runtime/CSS;
- no production promotion occurs during the Platega hold.

## Next

After visual acceptance of P2.16B, proceed to P2.16C — Cart / Checkout Refinement. Category taxonomy ownership remains scheduled for P2.17A.
