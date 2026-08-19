# Stage P2.12C — Merchandising Collections / DZ Control Plane

## Status
CLOSED / VERIFIED CANDIDATE / PRODUCTION HOLD

## Parent
- Parent Stage: P2.12B — Category & Search Conversion
- Parent SHA: `e248bcb3c46caf45af7548e94e6d97c0e33833f5`
- Branch: `stage-p2-12c-merchandising-collections-control-plane`
- Draft PR: `#71`

## Audit
- Existing Stage 16.1 Control Plane is the canonical no-deploy management boundary for the three Home hero banners. Browser code does not read or mutate `home_banners` directly; `/public/home` serializes safe buyer data and superadmin writes require verified Telegram initData, optimistic version checks and audit logging.
- Live Supabase contains `home_banners` and `control_media_assets` with RLS enabled and no browser policies. There is no existing table, function or alternate implementation for curated merchandising collections.
- P2.12A already owns algorithmic `Сейчас выбирают`; P2.12C therefore adds manual curated collections without replacing or duplicating that ranking logic.
- Current live assortment remains 16 products across a sparse taxonomy; this Stage does not add top-level categories.
- Live Home still contains three stale legacy public kickers (`Nevo · Одежда`, `Nevo · Косметика`, `Nevo · Парфюм`) and the beauty hero targets a currently empty category. This is content state, not a schema/code reason to bypass the Control Plane. No direct SQL content mutation is performed.
- Audit found a real P2.12A integration regression: backend middleware protects `/public/merchandising`, but the shared browser API client's Telegram-only path set contained only `/public-catalog` and `/public/home`. A future full backend release would therefore reject the P2.12A merchandising request with 403. P2.12C aligns the shared client with all protected buyer routes rather than weakening backend auth.

## Design
P2.12C separates two merchandising modes:
1. **Algorithmic discovery** — P2.12A `Сейчас выбирают`, generated from privacy-safe engagement/order signals.
2. **Curated collections** — superadmin-managed Home sections such as `Для подарка`, `До 5 000 ₽`, or a future DZ editorial selection.

Curated collections are content, not taxonomy. A product may participate in more than one collection. Collection rows store only ordered product IDs and presentation metadata; `/public-catalog` remains authoritative for product visibility, seller data, price and inventory.

## Migration candidate
One new server-only aggregate table is proposed:

`public.merchandising_collections`

Fields:
- UUID primary key;
- stable collection `key` and fixed `surface = 'home'`;
- title/subtitle;
- ordered `bigint[] product_ids`, bounded to 24;
- position and active flag;
- optional starts/ends scheduling;
- optimistic `version`;
- created/updated superadmin Telegram IDs;
- timestamps and soft archive timestamp.

Guards:
- lowercase slug key;
- max 24 product IDs, positive IDs only;
- valid schedule window;
- partial unique `(surface, key)` for non-archived rows;
- active Home ordering index;
- RLS enabled;
- all privileges revoked from `anon` and `authenticated`;
- service-role backend access only;
- no seed/content DML.

The migration exists only as a release candidate file. It is **not applied to live Supabase during the Platega production hold**.

## Backend
New trusted module: `bot/merchandising_collections.py`.

### Buyer
`GET /public/collections`
- protected by the same verified Telegram initData middleware as `/public-catalog`;
- rate limited by verified buyer identity;
- returns at most four currently active Home collections;
- serializes only collection ID/key/title/subtitle/position and ordered product IDs;
- no buyer IDs, seller IDs, contacts, payment data, stock or privileged fields;
- fails soft to `collections: []` with `schema_ready: false` if release ordering reaches backend before the migration, so optional merchandising cannot blank Home.

### Superadmin
- `POST /control/merchandising/collections/list`
- `POST /control/merchandising/collections/save`
- `POST /control/merchandising/collections/archive`

All mutations:
- verify Telegram initData server-side against the canonical platform superadmin;
- apply rate limits;
- normalize and bound input;
- validate every selected product against the trusted products table and reject explicitly unpublished products;
- require at least two products for an active collection;
- cap active Home collections at four;
- use optimistic versions and return `VERSION_CONFLICT` on stale writes;
- record required audit `requested`, `success` and failure terminal outcomes.

## Buyer UI
New `dz-merchandising-collections.js` and CSS:
- waits for trusted marketplace catalog boot;
- fetches collection metadata from the backend;
- intersects ordered collection IDs with `window._catalog`;
- drops products explicitly unavailable using the same stock-resolver semantics already used by verified P2.12A;
- suppresses a collection if fewer than two eligible products remain;
- renders up to four products in the Home section and provides a Telegram-native `Все` bottom sheet for longer collections;
- skips shop-slug storefront mode;
- reuses the established P2.12A merchandising product-card language;
- uses safe-area and reduced-motion handling;
- introduces no raw decorative emoji while the dedicated DZ Custom Emoji Pack is not yet produced.

## DZ Control Plane UI
New superadmin `Подборки` tab:
- list of curated Home collections and active/hidden state;
- create/edit title, subtitle and position;
- optional scheduling;
- iOS/Telegram-like active switch;
- trusted catalog product picker with search;
- maximum 24 selected products;
- explicit up/down ordering and removal;
- two-tap archive confirmation;
- optimistic conflict handling;
- clear `COLLECTION_SCHEMA_NOT_READY` state while production schema is intentionally held.

Once the migration/backend/frontend release is promoted, ordinary collection content changes use this Control Plane and require no deploy.

## P2.12A auth regression repair
`webapp/js/api-client.js` Telegram-only route set is aligned to:
- `/public-catalog`
- `/public/home`
- `/public/merchandising`
- `/public/collections`

The existing shared client still waits for a real Telegram session and attaches `X-Telegram-Init-Data`; backend fail-closed enforcement remains unchanged.

## CI composition
- Dedicated P2.12C exact-scope/security/schema/authority gate.
- P2.12B remains exact on its native P2.12A base and runs invariant-only on descendant PRs.
- P2.10D still enforces its exact two-SQL composition on its native `main` PR, but descendant Stages run its architectural invariants without misclassifying a later reviewed migration as P2.10D SQL scope.
- P2.12C CI runs P2.12B, P2.12A, P2.11, P2.8B, P2.10D, P2.10B, P2.7, Stage 17.6, Stage 17.7 and P2.5A regression gates.

## Verification
- Python syntax: new backend module, API composition, P2.10D descendant-aware gate and P2.12C regression gate — passed.
- JavaScript syntax: shared API client, buyer collection runtime, superadmin Control Plane runtime and frontend composition — passed.
- Dedicated P2.12C exact scope/security/schema/authority gate — passed.
- P2.12B category/search regression — passed.
- P2.12A buyer merchandising regression — passed.
- P2.11 entitlement-origin regression — passed.
- P2.8B seller-approval handoff regression — passed.
- P2.10D release-composition regression — passed.
- P2.10B subscription-authority regression — passed.
- P2.7 seller subscription lifecycle regression — passed.
- Stage 17.6 frontend-composition regression — passed.
- Stage 17.7 Supabase-hardening regression — passed.
- P2.5A bank-review regression — passed.
- All separate top-level workflows triggered by shared files also completed successfully after the descendant-scope correction.
- First CI attempt correctly exposed a historical P2.10D gate assumption: `main...HEAD` had to contain exactly its original two SQL files. The correction preserves that exact rule on P2.10D's native `main` PR and disables only that scope assertion for descendants; no product/security invariant was removed.
- Vercel Preview for the verified candidate was `READY` with `target=null`; no production promotion occurred. Protected static asset fetch remained behind Vercel SSO (HTTP 302), so no browser-runtime success is claimed from that fetch.
- Live Supabase read-only post-check: 5 sellers, 5 active sellers, 16 products, 18 orders, 393 product events, 0 seller subscription orders and 0 subscription payments.
- `to_regclass('public.merchandising_collections')` remained false after implementation, proving the P2.12C migration was not applied live.
- P2.7 trial tables also remain absent live.
- Backend E2E for `/public/collections` is intentionally not claimed because the candidate backend and migration are not deployed during the hold.

## Risks closed
- Curated Home sections no longer need code deployments for future content changes once the release is promoted.
- Browser roles have no database authority over collection content.
- Collection product metadata cannot override trusted catalog price/seller/inventory authority.
- Stale frontend/admin writes are rejected through optimistic versions.
- Superadmin collection changes are auditable and terminal outcomes are required.
- Sparse or stale collections fail closed visually instead of producing broken Home sections.
- P2.12A `/public/merchandising` now has the same Telegram-header path as its backend fail-closed requirement.
- Parent CI gates remain useful on stacked descendants instead of failing only because later reviewed SQL exists.

## Safety invariants
P2.12C does **not**:
- apply the migration to live Supabase during the hold;
- seed or directly edit merchandising content through SQL;
- merge/promote/deploy production;
- expose service-role/secret credentials to browser code;
- accept seller/admin authority from the frontend;
- allow browser roles direct access to the collections table;
- move product/price/inventory authority out of `/public-catalog`;
- replace P2.12A algorithmic ranking;
- alter Platega, Stars, subscription prices or seller entitlements;
- directly edit stale live legacy hero kickers.

## Remaining
- Apply the P2.12C migration only on the controlled release path after the Platega hold is removed.
- Deploy the corresponding trusted backend candidate before expecting `/public/collections` to become live.
- Perform authenticated Telegram tap-by-tap buyer and superadmin smoke on that controlled release path.
- Correct stale legacy hero banner copy through authenticated DZ Control Plane rather than direct SQL.
- Produce/integrate the dedicated DZ Custom Emoji/animated asset pack separately.

## Next Stage
After P2.12C, either:
- Platega approval takes priority and the payment integration/release path resumes; or
- continue buyer growth/trust work with the next audited Stage while keeping the production hold intact.
