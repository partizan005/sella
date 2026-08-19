# Stage P2.12A — Buyer Discovery & Merchandising

## Status
CLOSED / VERIFIED / PRODUCTION HOLD

## Audit
- Current buyer Home already has search, three managed hero slots, five category entries, and `Новинки`; adding another top-level category would spread a catalog of only 16 products even thinner.
- Live catalog snapshot at audit time: clothes 9, shoes 5, accessories 1, perfume 1, beauty 0.
- Existing marketplace runtime already contains category presets/subcategory filters and sorting. P2.12A does not duplicate them.
- Existing `product_events` contains view/cart/favorite/share history and is written through authenticated Telegram buyer actions.
- The legacy `/track-event` handler verifies Telegram initData and rate-limits writes, but currently accepts only `view`, `favorite`, and `cart`; the browser already emits `share`, so that signal was being rejected in current code.
- Live behavioral snapshot at audit time: 307 views, 48 carts, 30 favorites, 6 historical shares. The last 30 days contain multiple unique buyers on the strongest products, so ranking can use unique-buyer signals instead of raw click volume.
- `home_banners` remains the canonical no-deploy hero content source. Live rows still contain old public `Nevo · ...` kicker text; P2.12A does not bypass the existing DZ Control Plane to mutate that content.

## Design
P2.12A introduces a presentation-only discovery layer, not a second catalog authority.

### Ranking
- New Telegram-only `GET /public/merchandising` endpoint.
- 30-day engagement window with 7-day recency priority.
- Signals: view, favorite, cart, share.
- One buyer contributes at most once per product/event/window bucket, limiting repeated-tap gaming.
- Completed orders from the previous 90 days are the strongest signal and contribute at most once per product/order.
- The endpoint returns only ordered product IDs and ranking metadata. It never exposes Telegram IDs, raw event counts, seller authority, or payment data.
- Results are cached for 120 seconds; `/public-catalog` remains the authority for whether a product is visible and usable.

### Buyer Home
- Adds a Telegram-native `Сейчас выбирают` block before `Новинки` when at least two eligible ranked products exist.
- Browser intersects ranked IDs with the already trusted current catalog.
- First four cards enforce category diversity: maximum two products from the same category.
- Empty category entries are suppressed on the marketplace Home/catalog navigation instead of advertising an empty aisle.
- Existing category presets, filters, search, product cards, and `Новинки` remain canonical and are not reimplemented.

### Share signal repair
- A narrow compatibility middleware accepts only the missing `share` event at the existing `/track-event` path.
- Telegram initData is verified server-side.
- Share events are limited to one per buyer/product every five minutes at ingestion; ranking deduplication adds a second anti-gaming layer.
- Other event types fall through unchanged to the legacy handler.

## Safety invariants
P2.12A does **not**:
- change product, seller, order, subscription, or payment business data;
- create or alter SQL/schema/RLS;
- add a new top-level product category;
- expose buyer Telegram IDs or raw behavioral counts publicly;
- trust ranking as product/inventory authority;
- add browser Supabase access;
- modify Platega/Stars/tariffs;
- merge/promote/deploy production.

The only new database mutation path in candidate code is the missing buyer telemetry `share` insert into the existing `product_events` table. No live share event was triggered during Stage verification.

## CI composition
P2.11's exact-scope workflow inherited the same descendant-Stage issue previously found in P2.8B. P2.12A makes that workflow stack-aware: exact scope remains enforced when P2.11 runs against its native P2.8B base; descendant Stages run P2.11 invariants without treating child files as P2.11 scope.

The first P2.12A CI run exposed a false positive in the new privacy regression check: it treated the internal variable name `event_rows` inside `_score_products(...)` as if it were a serialized response key. The gate was corrected to forbid quoted JSON/mapping keys such as `"telegram_id":`, `"event_rows":`, and raw count fields. This makes the privacy assertion more precise without weakening it.

## Verification
- Python syntax: passed.
- JavaScript syntax: passed.
- Dedicated P2.12A scope/security/authority regression gate: passed.
- P2.11 entitlement origin safety: passed.
- P2.8B approval handoff: passed.
- P2.10D release composition: passed.
- P2.10B subscription authority: passed.
- P2.7 subscription lifecycle: passed.
- Stage 17.6 frontend composition: passed.
- Stage 17.7 Supabase hardening: passed.
- P2.5A bank-review regression: passed.
- Candidate branch is exactly one commit ahead of P2.11 with nine changed files and zero SQL files after final squash.
- Vercel Preview is required to remain `READY` with `target=null`; production is not promoted.
- Vercel Preview is protected by Vercel SSO, so a protected asset request returning SSO redirect is not claimed as authenticated Telegram runtime smoke.
- Live Supabase read-only post-check: 5 sellers, 5 active sellers, 16 products, 18 orders, 391 product events, 0 seller subscription orders, 0 subscription payments; P2.7 trial tables remain absent. These counts match the pre-implementation control state relevant to this Stage.
- Production remains on the recovery P2.5A release and was not changed by P2.12A.

## Risks closed
- Raw repeated clicks no longer define merchandising authority; unique-buyer/window deduplication and recency are explicit.
- Completed orders can strengthen discovery without exposing order or buyer data to the browser.
- Empty category entry points no longer need to advertise a zero-product aisle when the candidate is released.
- Existing frontend `share` intent has a server-verified, rate-limited telemetry path in the candidate.
- Merchandising cannot become a second stock/product authority because buyer rendering intersects IDs with the trusted current catalog.
- Existing filters/subcategory logic is preserved instead of being duplicated.

## Remaining
- The three live Home hero kickers with old `Nevo · ...` copy must be changed through the existing DZ Control Plane, not direct SQL.
- Authenticated Telegram runtime smoke for the new backend ranking endpoint and `share` ingestion must wait for a controlled candidate backend environment or the approved release path; Preview frontend alone does not deploy Timeweb backend code.
- P2.12B can focus on category/search conversion polish: compact mobile filter sheet, applied-filter visibility, and search/category empty-state refinement, reusing existing filter logic rather than replacing it.
- Production remains held for the Platega bank review.

## Next Stage
Continue buyer growth work under hold with P2.12B unless Platega approval arrives first. If approval arrives, pause the growth branch and execute the previously defined release/payment sequence from a fresh read-only audit.
