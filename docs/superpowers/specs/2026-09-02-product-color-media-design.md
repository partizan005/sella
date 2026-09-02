# DZ Product Color Media / Variant Gallery — Design

Date: 2026-09-02
Stage branch: `stage/product-color-media`
Status: design approved in chat; implementation not started

## 1. Goal

Add marketplace-grade color-specific product media without rebuilding the existing SKU/inventory system.

For a product with multiple colors, the buyer can select a color and immediately see photos of that exact color. Size continues to control availability through the existing `product_variants` matrix. General product photos remain the fallback for legacy products and colors without dedicated media.

This is a commercial UX feature, not only visual polish: it reduces uncertainty about shade/appearance, makes apparel and footwear cards feel like a mature marketplace, and keeps multiple colors inside one strong product card instead of forcing duplicate listings.

## 2. Current state confirmed by audit

- `products.photo` stores the product cover.
- `products.photos` stores up to five general product photos.
- `products.colors` stores the color option list.
- `product_variants` is the authority for exact `size + color + stock` inventory.
- Buyer PDP currently changes selected color and SKU availability, but always renders the general product gallery.
- Seller Workspace currently manages one general photo collection plus one optional global video.
- Cart snapshots currently use the general product cover.
- Checkout is server-authoritative and writes order item snapshots itself; it currently stores the general `product.photo`.
- Media upload is already server-owned, seller-scoped, registered in `media_assets`, inspected, quota-limited, and audited.
- Product delete and media delete reference checks currently know only `photo`, `photos`, and `video_url`.
- Live Supabase audit on 2026-09-02 showed 16 products total, 12 with colors, and 7 with multiple colors.

## 3. Product principles

1. One product remains one listing.
2. Color changes the visual representation of that product.
3. Size and color continue to select the stock variant.
4. The buyer must still explicitly choose color before purchase; no automatic first-color selection.
5. Old products must continue to work unchanged.
6. Seller UX must expose business language only; no JSON or internal field names.
7. Backend remains authoritative for media ownership, canonical colors, checkout snapshots, and sensitive mutations.
8. Do not copy WB/Ozon internal complexity that DZ does not yet need.

## 4. Chosen data model

Add one first-class JSONB field to `products`:

```text
products.color_media JSONB NOT NULL DEFAULT '{}'
```

Canonical shape:

```json
{
  "Чёрный": [
    "https://.../black-1.jpg",
    "https://.../black-2.jpg"
  ],
  "Белый": [
    "https://.../white-1.jpg"
  ]
}
```

Existing media fields remain authoritative for general presentation:

```text
photo       -> general cover
photos[]    -> general/fallback gallery
video_url   -> one global product video
color_media -> per-color photo galleries
```

`product_variants` is not changed. It remains the sole inventory authority.

### Why JSONB instead of a new table

A dedicated `product_color_media` table would add RLS, new joins, new CRUD paths, and more synchronization risk without a current business need for per-media rows. `color_media` is bounded presentation metadata on one product and is naturally replaced atomically with the product edit. A JSONB object is therefore the lowest-complexity model that still provides an explicit schema contract.

Do not store this data inside `extra_fields`; color media is core product behavior, not optional descriptive metadata.

## 5. Exact DDL plan

No SQL has been executed yet.

The schema migration will contain only the following structural change:

```sql
ALTER TABLE public.products
ADD COLUMN color_media jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE public.products
ADD CONSTRAINT products_color_media_object_check
CHECK (jsonb_typeof(color_media) = 'object');
```

No new table, storage bucket, RLS policy, trigger, index, or product-variant column is required for V1.

The same migration set will also update the existing checkout reservation database function so order item snapshots select the first valid photo for the canonical chosen color, falling back to `products.photo`. The active DZ RPC contract remains `dz_create_checkout_reservation`; the current compatibility implementation may continue delegating internally to the existing database function. This Stage does not broaden into brand-debt cleanup.

### Migration order

1. Add `products.color_media` and object check.
2. Update checkout reservation snapshot logic with backward-compatible fallback.
3. Verify the column, constraint, function definitions, and representative legacy rows.
4. Only then deploy backend/frontend code that writes or reads color media.

Old code safely ignores the new column, so schema-first rollout is compatible.

### Rollback posture

A code rollback does not require dropping the column. The new field can remain unused with default `{}`. The checkout function always falls back to the existing general cover, so rollback is non-destructive.

## 6. Server-side color-media validation

Add one canonical helper in the product mutation service layer. Create and update paths reuse it; validation logic must not be duplicated in HTTP adapters or frontend code.

Rules:

- Missing `color_media` on create means `{}`.
- Missing `color_media` on update preserves the existing mapping, supporting older clients/metadata-only updates.
- A supplied value must be a JSON object.
- Maximum color keys: same canonical color option limit as the product editor/runtime, currently 40.
- Each key must resolve case-insensitively to exactly one canonical value from the normalized `products.colors` list.
- Unknown colors are rejected.
- Ambiguous duplicate keys after case-folding, such as `Black` and `black`, are rejected.
- Each value must be an array.
- Maximum five images per color.
- Duplicate URLs inside one color array are removed while preserving order.
- A URL may intentionally be reused across multiple colors.
- Every URL must pass seller ownership validation as `product_image`; arbitrary external URLs are rejected.
- Existing previously accepted URLs may be preserved during updates using the same compatibility principle already applied to general product media.
- Empty arrays are normalized away; the final stored object contains only colors with at least one image.
- Global `photo/photos/video_url` keep their current validation and limits.
- At least one general product photo remains required. Color-specific galleries are additional, not a replacement for the product cover/fallback gallery.

Security property: the frontend may suggest a mapping, but it cannot grant itself access to foreign media or introduce a non-existent color.

## 7. Public read architecture: lazy color media

Do **not** add full `color_media` to the general `/public-catalog` payload.

Reason: a product may have multiple colors with up to five URLs each. Returning all color galleries for every catalog card would inflate initial Mini App payloads even though most products are never opened.

Instead add one safe-read path dedicated to the opened PDP, for example:

```text
GET /public/product-media?product_id=<id>
```

It returns only sanitized public media metadata needed by the product page:

```json
{
  "ok": true,
  "product_id": "123",
  "color_media": {
    "Чёрный": ["https://..."],
    "Белый": ["https://..."]
  }
}
```

Requirements:

- implemented through existing `fastapi_safe_reads.py` + framework-neutral `fastapi_read_service.py` pattern;
- IP rate-limited using the existing safe-read limiter;
- product must exist, be published, and belong to an active seller;
- no seller-private fields are returned;
- no Telegram auth is required because product media is public catalog data;
- errors fail contained without raw backend details;
- buyer caches the resolved mapping in memory per product ID for the session.

This preserves fast catalog startup and scales better than embedding every color gallery in every catalog response.

## 8. Seller Workspace UX

The seller must not see `color_media` or JSON.

Inside the existing `Фото и видео` section, add photo scopes based on the current product colors:

```text
Фото товара
[Общие] [Чёрный] [Белый] [Коричневый]
```

### General scope

- preserves the existing photo workflow;
- 1–5 general photos;
- first general photo remains the marketplace cover;
- existing crop/quality/image pipeline remains unchanged;
- global video remains managed here and remains global in V1;
- AI description continues using the general cover.

### Color scopes

- generated from the same normalized `Цвета` field used by variants;
- no second independent color list;
- 0–5 photos per color;
- uses the existing image preparation/upload pipeline;
- reordering within a color gallery is supported like the general gallery;
- no separate cover flag is required: the first image is the color cover.

### Removing a color

If a seller removes a color that already has dedicated photos, the editor must not silently discard the mapping.

At save time, show one confirmation listing affected colors and explaining that their photo bindings will be removed. On confirmation, prune those mappings and proceed. Removed uploads become eligible for existing media cleanup only after the product update succeeds.

### Dirty state and cleanup

The editor fingerprint/dirty-state calculation, unsaved upload cleanup, post-save obsolete-media cleanup, and `originalMedia` tracking must include all color-specific media URLs.

## 9. Buyer PDP behavior

On product open:

1. render existing product data and general gallery immediately;
2. start lazy fetch of public color media;
3. cache the result by product ID;
4. keep normal size/color selection usable even if the media request is still in flight.

On color selection:

1. set the canonical selected color;
2. refresh exact SKU availability exactly as today;
3. resolve that color's media from the loaded cache;
4. if dedicated photos exist, rebuild the gallery from those photos plus the global video;
5. move the visible hero to the first color photo so the visual change is immediate;
6. if no dedicated photos exist, use the general `photos[]` fallback;
7. preserve swipe, dots, fullscreen, and adaptive hero aspect behavior;
8. dispatch an explicit product-media-changed event so presentation adapters can resync aspect/layout without MutationObserver healing.

If the buyer taps a color before lazy media has loaded, stock selection must succeed immediately. General media remains visible until the response arrives; if the same color is still selected, the gallery then switches once.

No color is auto-selected on initial PDP open.

### Ownership boundary

- `marketplace-app.js` remains business/interaction authority for selected color and gallery content.
- `dz-buyer-product.js` remains presentation authority and reacts to explicit events only.
- no duplicate media-selection business logic in the presentation adapter.

## 10. Cart and Buy Now snapshots

Introduce one buyer helper for resolving the display image of a chosen product variant.

Priority:

```text
first photo in color_media[selectedColor]
    -> product.photo
    -> first product.photos[]
    -> null
```

When Add to Cart or Buy Now is initiated from a PDP whose color media is loaded, persist that resolved image in the item snapshot.

Existing cart refresh code must not overwrite a colored item's stored snapshot with the general product cover merely because `color_media` is lazy and absent from the main catalog payload. Legacy cart rows without a variant-specific image continue to fall back to the general cover.

Client-side snapshots are presentation only; checkout never trusts a client-provided photo for the authoritative order record.

## 11. Authoritative order snapshot

Checkout already canonicalizes product, seller, size, color, price, and stock server-side. Extend the existing database checkout snapshot logic to choose the photo server-side after the color has been canonicalized.

Algorithm:

```text
canonical color
  -> products.color_media[canonical color]
  -> first valid array item if present
  -> products.photo fallback
```

The chosen URL is written to `orders.items[].photo` together with the existing name/price/size/color snapshot.

This ensures:

- My Orders shows the variant the buyer actually selected;
- seller order views show the same variant image;
- historical order media remains stable if the product card changes later;
- the client cannot inject a fake photo URL.

No new order column is required because order items are already JSON snapshots.

## 12. Media reference safety and deletion

Color-specific media introduces URLs that may exist only inside `products.color_media`; therefore both existing reference paths must be extended.

### Product deletion

`fastapi_product_delete_service.py` must:

- select `color_media` along with current media fields;
- collect all nested image URLs;
- deduplicate the union of general photos, color photos, and video;
- return the complete cleanup set after successful product deletion.

### Individual media deletion

`_media_url_is_referenced_sync` must scan `color_media` in addition to `photo`, `photos`, and `video_url`.

A color photo still referenced by any seller product must return `Media is still in use` and must not be deleted.

This is mandatory to avoid broken galleries and orphaned storage references.

## 13. Backward compatibility

The feature must be additive.

Legacy product with no color media:

```text
color_media = {}
```

Behavior is identical to today.

Product with a color but no dedicated gallery:

```text
selected color -> general photos fallback
```

Old seller clients that omit `color_media` during update must preserve the existing mapping rather than erase it.

Old cart rows remain readable.

Checkout of products without color media still writes `product.photo` exactly as before.

## 14. Scope boundaries for V1

Included:

- up to five photos per color;
- general fallback gallery;
- lazy public media read;
- seller assignment UI;
- server validation;
- PDP gallery switching;
- cart/buy-now display snapshot;
- server-authoritative order photo snapshot;
- media reference/delete safety;
- legacy compatibility;
- Telegram/iPhone Preview smoke.

Explicitly excluded:

- different prices by color;
- per-color video;
- per-color descriptions;
- per-color article/barcode;
- new inventory engine;
- new storage bucket;
- a second color authority;
- broad NEVO/DZ database compatibility cleanup;
- unrelated PDP redesign.

## 15. Expected code/schema touch points

Likely schema/database:

- one migration adding `products.color_media` and check constraint;
- checkout reservation function update for server-side variant photo snapshot.

Likely backend:

- `bot/fastapi_product_mutation_common.py`
- `bot/fastapi_product_create_service.py`
- `bot/fastapi_product_update_service.py`
- `bot/fastapi_product_delete_service.py`
- `bot/fastapi_media_service.py`
- `bot/fastapi_read_service.py`
- `bot/fastapi_safe_reads.py`
- route-count/version assertions only if existing FastAPI parity tests require them after the new safe-read route.

Likely frontend:

- `webapp/js/seller-workspace-products.js`
- seller workspace product CSS only where necessary for media scope tabs;
- `webapp/js/marketplace-app.js`
- `webapp/js/dz-buyer-product.js` only for explicit presentation resync/event handling;
- no new permanent MutationObserver.

Likely tests:

- product mutation validation tests;
- media reference/delete tests;
- safe-read tests;
- checkout/order snapshot tests;
- seller editor Playwright contracts;
- buyer PDP/color gallery Playwright contracts;
- cart/buy-now snapshot regressions;
- legacy product regressions.

The exact changed-file set will be determined by TDD and implementation audit; unrelated files must not enter the Stage.

## 16. Test strategy

### Backend RED/GREEN contracts

- create accepts canonical valid mapping;
- unknown color rejected;
- case-fold duplicate color keys rejected;
- foreign seller media rejected;
- more than five photos in one color rejected;
- missing update field preserves existing mapping;
- explicit `{}` clears mappings;
- media delete refuses a URL referenced only by `color_media`;
- product delete includes color-only URLs;
- public product-media read hides unpublished/inactive products;
- checkout chooses first canonical color photo;
- checkout falls back to general photo when mapping is absent.

### Frontend RED/GREEN contracts

- seller tabs derive from the same color options;
- each color maintains independent ordered media;
- removing a mapped color requires confirmation before save;
- legacy product editor still loads/saves normally;
- PDP initially shows general gallery;
- choosing a mapped color changes hero/gallery;
- choosing an unmapped color preserves general fallback;
- size/stock behavior does not regress;
- changing colors resets to first matching color photo;
- fullscreen/swipe/dots remain functional;
- cart and buy-now retain selected color image;
- cart refresh does not clobber variant image.

### Verification

- targeted Python/backend suite;
- focused Playwright suite;
- existing product image pipeline suite;
- canonical PDP regression;
- relevant full backend differential against current `main` if baseline failures remain;
- Supabase schema/function verification after migration;
- Vercel Preview READY;
- Timeweb backend health after deploy;
- real Telegram/iPhone Preview smoke with one multi-color product;
- light and dark theme visual check.

## 17. Security and regression risks

### Foreign media injection
Mitigation: server validates every URL against seller-owned product image storage/accepted existing media.

### Unknown color keys / stale seller state
Mitigation: canonical case-insensitive resolution against normalized current product colors; reject unknown/ambiguous mappings.

### Catalog payload growth
Mitigation: lazy PDP-only public media read; do not add full mapping to general catalog.

### Broken storage cleanup
Mitigation: extend both reference checking and product-delete media collection before enabling seller writes.

### Cart snapshot regression
Mitigation: preserve variant image snapshots during catalog refresh and cover with regression tests.

### Checkout trust regression
Mitigation: client never controls authoritative order photo; database derives it from canonical product/color state.

### Existing products break after migration
Mitigation: non-null default `{}`, fallback behavior, schema-first rollout, update-omission preservation.

### Scope creep into SKU architecture
Mitigation: `product_variants` remains untouched.

## 18. Implementation order after spec approval

1. Write detailed implementation plan from this spec.
2. Add tests first for backend/data contracts.
3. Apply the approved schema/function migration and verify live Supabase.
4. Implement backend color-media validation/read/delete/snapshot behavior.
5. Implement Seller Workspace color media scopes.
6. Implement Buyer PDP lazy media loading and switching.
7. Implement cart/buy-now snapshot preservation.
8. Run focused and differential verification.
9. Create/maintain Draft PR.
10. Deploy Preview/backend only when required by the Stage plan.
11. Run real Telegram/iPhone smoke.
12. Regression check.
13. Commit/push complete agreed file set.
14. Stage report.

## 19. Success criteria

The Stage is complete only when all of the following are true:

- seller can assign up to five images to each configured color without creating a second color list;
- old products require no migration work by sellers;
- selecting a color on PDP visibly switches to that color's gallery when available;
- fallback gallery works when no dedicated photos exist;
- size/color/stock selection remains correct;
- cart/buy-now show the selected color image;
- authoritative order snapshot stores the selected color image server-side;
- foreign media URLs cannot be persisted;
- referenced color photos cannot be deleted;
- deleting a product accounts for color-only media;
- public catalog startup is not burdened by full color galleries;
- focused tests, regressions, Vercel, Timeweb health, and Telegram/iPhone smoke are green.
