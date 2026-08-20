# Stage P2.17A — DZ Control Plane Categories

## Status

Candidate-only Stage on top of P2.16D. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

**The SQL migration in this Stage has NOT been applied to live Supabase. No production deployment or promotion is part of P2.17A.**

## AUDIT

Read-only audit used the current GitHub candidate chain plus live Supabase schema as sources of truth.

Verified before implementation:

- DZ already has a trusted Control Plane; creating a second admin/CMS would duplicate authority.
- Live `home_banners` and `control_media_assets` already provide the proven Home banner/media path.
- P2.12C already owns candidate merchandising Collections/`Подборки`; P2.17A must not duplicate it.
- `products.category` remains a text code and there is no dedicated live category taxonomy table.
- Buyer navigation is still route-bound to exactly five codes: `clothes`, `shoes`, `beauty`, `accessories`, `perfume`.
- Seller/category UI also still assumes those stable codes.
- The visible category title, summary, image and order are currently hardcoded in buyer JS, so changing that content requires deploy.
- Live `control_media_assets` permits only `home_banner`, and its existing dimension constraint is banner-oriented; category images therefore need a kind-aware constraint before the same trusted media registry can be reused safely.

## DESIGN

P2.17A moves **presentation metadata for the existing five route-compatible category codes** to trusted server authority.

Editable without deploy after the candidate is eventually released:

- title;
- short summary;
- category image;
- display position;
- visibility;
- featured metadata.

P2.17A deliberately does **not** expose creation or renaming of category codes. The current buyer still maps the five codes to five static pages; allowing a new code now would create a category that buyers could not open. Generic category routing should be implemented before enabling a `New category` action.

`products.category` is intentionally unchanged. No foreign key or mass product migration is introduced.

## DDL candidate

Candidate migration:

`sql/20260820_stage_p2_17a_marketplace_categories.sql`

It creates `public.marketplace_categories` with:

- stable `code` primary key;
- `title`, `summary`, `image_url`;
- optional `media_asset_id -> control_media_assets(id) ON DELETE SET NULL`;
- `position`, `is_visible`, `is_featured`;
- optimistic `version`;
- created/updated Telegram actor IDs;
- timestamps and soft archive field.

Security:

- RLS enabled;
- `anon` and `authenticated` table privileges revoked;
- trusted `service_role` only;
- browser never receives database credentials.

The existing `control_media_assets` registry is extended instead of creating another media table:

- `kind`: `home_banner | category_image`;
- existing Home banner dimension policy remains unchanged;
- `category_image`: JPEG/PNG, 256–6000 px in both dimensions, ratio from 1:2 through 2:1;
- existing maximum upload size remains 4 MB.

Seed is limited to the five codes that already work in the current buyer routes and copies their current canonical title/summary/image metadata. No new marketplace taxonomy is invented.

The migration contains no `ON DELETE CASCADE`, no `ALTER products`, no order/seller/payment mutation and no Platega surface.

## IMPLEMENT

### Trusted backend

New module:

`bot/category_taxonomy.py`

Routes:

- `GET /public/categories`;
- `POST /control/categories/list`;
- `POST /control/categories/save`;
- `POST /control/categories/archive`;
- `POST /control/categories/media/upload`.

`/public/categories` is registered in the existing Telegram-only public middleware.

Control mutations:

- verify Telegram `initData` server-side;
- resolve superadmin authority server-side;
- are rate-limited;
- validate route-compatible category code;
- use optimistic `expected_version`;
- use required audit events;
- validate uploaded image bytes and dimensions server-side;
- accept only registered `category_image` assets;
- prevent archive while products still reference the code.

No seller/admin authority is accepted from the browser.

### Buyer runtime

New runtime:

`webapp/js/dz-category-taxonomy.js`

Behavior:

- loads trusted `/public/categories` metadata;
- keeps the current five-code metadata as a frozen fail-safe fallback;
- never queries Supabase from the browser;
- applies server-owned title/summary/image/order/visibility to existing Home, Catalog Hub, category headers and All Categories surfaces;
- product counts still come from the already trusted loaded catalog;
- does not replace product/inventory/search/routing authority;
- does not create new category codes.

If the candidate backend/schema is not available, the current buyer fallback remains usable rather than breaking the catalog.

### DZ Control Plane

The same runtime extends the existing `superadmin.html` shell with a `Категории` tab rather than creating another admin application.

The editor supports:

- read-only stable code;
- title;
- summary;
- position;
- visibility;
- featured metadata;
- category image upload through trusted backend.

There is intentionally **no** `Новая категория` action in P2.17A.

Visual owner:

`webapp/css/dz-category-control-plane.css`

It consumes the P2.16A `--dz-*` foundation and follows Telegram-native grouped rows, 44 px touch controls and non-promotional styling.

### Explicit composition

`webapp/js/frontend-composition.js` explicitly composes P2.17A for buyer and superadmin surfaces. The composition owner remains loader-only and contains no API/database business logic.

### Ownership

`webapp/css/dz-ui-ownership.json` declares:

- component: `control_plane_categories`;
- visual owner: `webapp/css/dz-category-control-plane.css`;
- runtime: `webapp/js/dz-category-taxonomy.js`;
- status: `canonical-P2.17A`.

Existing Home banner and P2.12C Collections ownership is preserved.

## VERIFY / REGRESSION

P2.17A adds:

- Python syntax checks for the taxonomy backend/API composition/regression gate;
- JavaScript syntax checks for taxonomy runtime and frontend composition;
- JSON ownership validation;
- exact native-PR file-scope verification;
- static DDL safety checks;
- backend auth/version/audit/media guards;
- browser no-Supabase/no-secret/no-polling guards;
- frozen five-code/no-new-code UI guard;
- Control Plane ownership checks;
- full inherited candidate regression chain through the P2.5A bank-review regression.

Final CI and Vercel exact-head status are recorded in the PR after the grouped commit is created.

## Risks closed

- avoids a second CMS/admin authority;
- avoids browser-side Supabase category mutation;
- avoids frontend-trusted admin identity;
- avoids category metadata deploy dependency;
- preserves current product category codes and order history;
- prevents a false `New category` feature before generic routing exists;
- reuses the existing trusted Control Plane media registry;
- preserves Home banner validation while adding separate category-image constraints;
- provides fail-safe buyer fallback if taxonomy backend/schema is unavailable.

## Remaining

While Platega hold remains active:

- do not apply the SQL migration to live Supabase;
- do not deploy/promote the backend candidate;
- do not merge/promote the frontend candidate to production.

After the hold is explicitly lifted, release verification must apply/verify schema first, then trusted backend, then buyer/Control Plane frontend, with rollback/fallback checks between steps.

A later Stage should replace the five static buyer category routes with a generic category route. Only after that should Control Plane enable creation of entirely new category codes.

## Next Stage

Continue candidate-side Control Plane work only where it does not require live database mutation. Production remains frozen until the Platega review completes and the hold is explicitly lifted.
