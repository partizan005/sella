# Stage P2.16D — Product Detail Refinement

## Status

Candidate-only buyer UX Stage on top of P2.16C. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

## AUDIT

The read-only audit found that Product Detail already has strong functional foundations and should not be rebuilt from scratch:

- P2.15A already owns buyer media consistency: detail media uses a stable 4:5 frame, `contain`, and a bounded mobile height;
- size/color selection and variant stock validation already live in the canonical marketplace runtime;
- add-to-cart and buy-now require selected variants and reuse current stock checks;
- product reviews already use the existing verified reviews flow;
- seller contact, delivery and return trust cues already exist through the P2.12D presentation layer;
- no new backend endpoint, Supabase query, seller identity authority or payment behavior is needed.

The UX debt was information architecture. Description was a separate card, characteristics/delivery/returns were horizontal tabs, and reviews required a separate discovery path. On a narrow Telegram WebView this fragmented the decision flow.

## DESIGN

The approved mobile information order is:

`media -> product summary -> seller/trust -> variants -> vertical product information -> action bar`

The product information section is a Telegram/iOS-style grouped disclosure with five rows:

1. Description
2. Characteristics
3. Delivery
4. Exchange & Returns
5. Reviews

One disclosure is open at a time. Description opens first when available; otherwise characteristics, then delivery. Existing trust-layer calls to `activateProductInfoTab('delivery'|'returns')` remain compatible and now open the corresponding disclosure row.

## IMPLEMENT

P2.16D intentionally reuses the already-composed P2.12D buyer trust assets rather than adding another loader or terminal override layer.

### Runtime

`webapp/js/dz-buyer-trust-decision.js` now:

- keeps the original P2.12D build and trust behavior;
- adds the P2.16D build marker;
- presentation-only upgrades existing Product Detail DOM after canonical `openProductDetail` runs;
- moves the existing description element into the grouped information section without changing its source data;
- reuses the existing characteristics, delivery and returns panels;
- adds a reviews disclosure using current product rating/review summary and the existing `openReviewsPage()` flow;
- keeps `activateProductInfoTab(details|delivery|returns)` as a compatibility adapter;
- keeps one disclosure open at a time;
- adds no API call, Supabase client, polling, observer or seller identity authority.

### Visual owner

`webapp/css/dz-buyer-trust-decision.css` owns only the Product Detail information-disclosure subcomponent:

- 52px grouped rows;
- 44px minimum interaction targets;
- system-blue interactive accent;
- no promotional gradient;
- no decorative glass;
- no independent hard-coded P2.16D palette;
- no ordinary-card shadow;
- reduced-motion behavior.

Product media, variants and fixed action bar remain owned by `webapp/css/nevo-native-catalog-product.css`. This prevents P2.16D from becoming a second owner for the whole Product Detail page.

### Ownership contract

`webapp/css/dz-ui-ownership.json` now splits Product Detail responsibilities explicitly:

- `catalog_product`: media / variants / action shell;
- `product_detail_information`: vertical information disclosure.

The new subcomponent owner is the already-loaded buyer trust CSS/runtime pair.

### CI compatibility

P2.16C's workflow is made exact on its native P2.16B base and invariant on descendant Stages. This prevents legitimate P2.16D ownership-manifest evolution from being misclassified as a P2.16C scope regression.

## SECURITY / REGRESSION RISKS CLOSED

- no backend or bot change;
- no SQL, schema, RLS or storage change;
- no payment or Platega change;
- no browser price/seller authority added;
- no new API endpoint or direct Supabase browser access;
- no polling or MutationObserver;
- P2.15A media behavior is explicitly guarded;
- canonical variant/cart/buy-now/reviews functions are guarded;
- P2.12D trust navigation remains compatible;
- inherited regression chain runs through the bank-review baseline.

## VERIFY PLAN

Candidate-ready requires:

1. syntax validation for the P2.16D runtime, regression and ownership manifest;
2. exact-scope P2.16D regression;
3. inherited P2.16C -> P2.5A regression success;
4. draft PR remains unmerged;
5. exact-head Vercel deployment, if the account accepts a Preview build, must be `READY` with `target=null`;
6. Telegram WebView visual acceptance remains manual and must not be confused with production promotion.

## Production hold

Do not merge or promote this candidate while Platega bank review is pending. No live Supabase mutation belongs to P2.16D.
