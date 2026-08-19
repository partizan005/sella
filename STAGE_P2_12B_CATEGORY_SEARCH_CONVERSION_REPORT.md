# Stage P2.12B — Category & Search Conversion

## Status
CLOSED / VERIFIED / PRODUCTION HOLD

## Parent
- Parent Stage: P2.12A — Buyer Discovery & Merchandising
- Parent SHA: `837401262ffd3c90463c8950679cdc8ab0bba12d`
- Branch: `stage-p2-12b-category-search-conversion`

## Audit
- Existing category filtering is functional and already owns subcategory, home preset, sort, discount, in-stock, halal, pickup city, and canonical stock-aware filtering. P2.12B does not replace that engine.
- Existing category filter presentation uses horizontal chips plus a horizontal row of select/toggle controls; applied filters are not summarized separately.
- Category search entry labels say e.g. `Искать в одежде`, but the existing `openSearch()` clears `currentCategory`, making that search global.
- Existing `closeSearch()` always returns Home, so a buyer who entered search from a category loses category context.
- Existing product-return handling already preserves product-list scroll and must remain intact.
- Existing full search supports live input but has no explicit visible submit button, and its default suggestion chips can include categories with no live products.
- Live read-only facet audit showed useful variation mainly in Clothes and Shoes: brands, sizes, colors, subcategories and price ranges. Sparse categories should not receive decorative/empty facets.

## Design
P2.12B is a presentation-only conversion layer. It wraps proven catalog/search functions rather than moving catalog or filter authority into a new implementation.

### Category conversion
- Preserve existing direct subcategory chips.
- Replace the legacy second horizontal filter rail with two stable actions: `Фильтры` and current sort.
- Use Telegram-native bottom sheets for filters and sorting.
- Show applied-filter chips above the result count; each chip can remove its own filter.
- Show a single `Сбросить всё` action only when filters are active.
- Add dynamic brand, size, color and price facets in browser memory using fields already present in the trusted catalog payload.
- A multi-option facet is rendered only when at least two distinct values exist.
- Price is rendered only when category prices actually vary.
- Discount / in-stock / halal / pickup-city controls are rendered only when the corresponding data has meaningful variation.
- Existing canonical `totalStock()` remains the stock authority for the presentation-level in-stock usefulness check.

### Search conversion
- Search opened from a category is scoped to that category by default.
- A visible scope bar tells the buyer where search is happening and offers `По всему DZ` as an explicit escape hatch.
- Closing/back from scoped search restores the originating category, its legacy filter snapshot and scroll position.
- Returning from a product opened through search preserves the search context.
- Full search gets an explicit search submit button and Enter submission/keyboard dismissal.
- Search relevance uses product name, brand, article, subcategory, shop, color, size and low-weight description matches; exact/prefix product-name matches rank strongest.
- Search suggestion chips for zero-product categories are removed from the rendered state.

## UI / motion
- Uses existing DZ palette, typography, radii and Lucide icon system.
- Uses Telegram HapticFeedback `selectionChanged()` when available for selection changes.
- Bottom sheets respect `safe-area-inset-bottom`.
- Reduced-motion users receive no sheet/button transition animation.
- No new raw decorative emoji are introduced while the dedicated DZ Custom Emoji Pack is not yet produced.

## Safety invariants
P2.12B does **not**:
- add or alter SQL/schema/RLS;
- change backend/API code;
- access Supabase directly from browser code;
- add service-role/secret credentials;
- accept seller/admin/Telegram authority from frontend;
- mutate product, seller, order, subscription or payment business data;
- replace `/public-catalog` authority;
- change Platega/Stars/tariffs;
- merge/promote/deploy production.

## CI composition
- P2.12B has its own exact-scope/security/authority regression gate.
- P2.12A workflow is descendant-aware: exact Stage scope remains enforced on the native P2.12A PR, while descendants run P2.12A invariants without treating P2.12B files as P2.12A scope.
- P2.12B CI runs P2.12A, P2.11, P2.8B, P2.10D, P2.10B, P2.7, Stage 17.6, Stage 17.7 and P2.5A regressions.
- The first P2.12B CI attempt exposed a false positive in the new browser-authority guard: generic `.from(` also matched safe `Array.from(...)`. The guard was made precise by blocking real Supabase/client surfaces such as `supabase.from(`, `window.supabase`, `createClient(`, RPC, secrets and direct network clients. No runtime/business code was weakened to satisfy the gate.

## Verification
- Python syntax for the P2.12B regression gate: passed.
- JavaScript syntax for conversion runtime and frontend composition: passed.
- Dedicated P2.12B scope/security/authority regression gate: passed.
- P2.12A buyer discovery merchandising regression: passed.
- P2.11 entitlement origin safety regression: passed.
- P2.8B seller approval handoff regression: passed.
- P2.10D release composition regression: passed.
- P2.10B subscription authority regression: passed.
- P2.7 seller subscription lifecycle regression: passed.
- Stage 17.6 frontend composition regression: passed.
- Stage 17.7 Supabase hardening regression: passed.
- P2.5A bank-review regression: passed.
- Stage diff is exactly one commit ahead of P2.12A after squash, seven changed files, zero SQL and zero backend files.
- Final candidate Vercel Preview is required to remain `READY` with `target=null`; production is not promoted.
- Vercel protected-file fetch for `/js/dz-category-search-conversion.js` returned HTTP 200 and the exact `P2.12B.0` runtime asset, proving the candidate frontend artifact is actually served from Preview.
- Full Telegram tap-by-tap smoke is not claimed from static fetch alone; the Mini App runtime still requires an authenticated Telegram session for that level of verification.
- Live Supabase post-check: 5 sellers, 5 active sellers, 16 products, 18 orders, 0 seller subscription orders, 0 subscription payments; P2.7 trial tables remain absent. `product_events` moved from 391 to 393 during the work window, but P2.12B contains no backend/write path, so that delta is ambient live buyer telemetry rather than a Stage mutation.
- Production remains on the existing P2.5A recovery release and was not changed by P2.12B.

## Risks closed
- Category-labelled search can no longer silently behave like global search in the P2.12B candidate.
- Closing scoped search preserves buyer context instead of dumping the user on Home.
- Mobile filtering no longer needs a second horizontal row of select controls.
- Buyers can see and remove applied filters individually.
- Sparse categories do not receive useless brand/size/color/price controls.
- Search ranking is more useful without creating new data authority or a backend dependency.
- P2.12B remains a pure presentation/conversion layer over the trusted catalog and existing filter engine.

## Remaining
- Final authenticated Telegram tap/sheet/search smoke should be performed on the controlled release path before production promotion; static Preview verification cannot reproduce a real Telegram initData session.
- Custom DZ animated emoji/sticker assets are a separate design-production task and are intentionally not approximated with random standard emoji in this Stage.
- Production remains held while Platega bank review is active.

## Next Stage
P2.12C can introduce Control-Plane-driven merchandising collections without confusing catalog taxonomy, unless Platega approval arrives first.
