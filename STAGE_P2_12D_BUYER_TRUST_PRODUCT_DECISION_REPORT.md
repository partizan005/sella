# Stage P2.12D — Buyer Trust & Product Decision Layer

## Status
CLOSED / VERIFIED CANDIDATE / PRODUCTION HOLD

## Parent
- Parent Stage: P2.12C — Merchandising Collections / DZ Control Plane
- Parent SHA: `092b961d42dd5fd95e0ffd0ff333bc36ceb7e847`
- Branch: `stage-p2-12d-buyer-trust-product-decision`
- Draft PR: `#72`

## Read-only audit
P2.12D started from current GitHub candidate plus live Supabase. No writes were made during the audit.

### Already implemented — not duplicated
- Product detail already has brand/name/shop/price/product rating/stock.
- Seller name on product detail already opens the internal seller storefront when a public slug exists.
- Product description and required size/color selection already exist.
- Product information is already split into Details / Delivery / Returns tabs.
- Seller contact already uses the P2.10A opaque contact-token authority. P2.12D does not create another contact path.
- Review eligibility is server-authoritative after completed orders.
- Public review payload is sanitized and public review lists include only `verified_purchase=true` and `is_visible=true` rows.
- Existing review UI labels public reviews as `Покупка подтверждена`.
- Seller public-catalog payload already contains safe presentation fields needed by this Stage: shop name/slug/logo, delivery/return/pickup data and aggregate rating/review count.
- P2.9A already owns the checkout payment boundary: DZ does not accept payment for goods; payment is agreed with the seller.

### Live trust-data snapshot
- 5 active sellers.
- 16 products.
- 8 review rows total, of which 4 are verified purchases and visible publicly.
- Verified public review average: 4.50.
- Verified public reviews currently span 2 sellers and 3 products.
- Seller #1 has 10 completed / 4 cancelled historical orders and 2 verified public reviews at 4.00.
- Seller #8 has 4 completed / 0 cancelled historical orders and 2 verified public reviews at 5.00.
- 4 of 5 active sellers currently have no seller-authored `delivery_info`, `return_policy`, `pickup_city` or `pickup_address`.
- Product data is reasonably populated for the current catalogue: 14/16 descriptions, 8/16 structured specs, 15/16 brands, 11/16 sizes and 12/16 colors.

### Decision friction found
1. Product detail exposes product rating but does not surface the already-available seller-level rating/review trust signal near the decision point.
2. Product delivery copy says the Ozon pickup point can be selected inside the app, while reviewed P2.9A checkout says the pickup point is agreed after checkout. That copy is inconsistent.
3. When a seller has no return policy, product detail falls back to a generic legal-style statement instead of honestly saying that seller-specific terms were not supplied.
4. Because 4/5 current sellers have incomplete policy fields, these fallback states affect most of the early catalogue rather than an edge case.
5. No backend/schema gap is required to solve these buyer-decision problems.

## Design decision
P2.12D is intentionally frontend-only.

It adds one compact Telegram-native `О покупке` panel on product detail using only the trusted seller object already included in `/public-catalog`.

The panel contains:
- store name;
- seller aggregate rating and verified-review count when present;
- neutral `Подтверждённых отзывов пока нет` when the seller has none;
- delivery readiness/status;
- return-policy readiness/status;
- a concise DZ order/payment handoff note.

Interactions reuse existing authority:
- store row -> existing internal storefront click path;
- delivery row -> existing Delivery tab;
- returns row -> existing Returns tab;
- no new network request;
- no new seller/contact route;
- no new product/order mutation.

## Copy consistency repair
Product delivery copy is aligned with reviewed checkout behavior:
- old implication: buyer selects the Ozon pickup point inside DZ;
- P2.12D: pickup point and delivery details are agreed with the seller after checkout.

When no seller-authored delivery policy exists, buyer UI now explicitly says so rather than pretending the seller supplied terms.

When no seller-authored return policy exists, buyer UI now says:
`Продавец пока не указал условия возврата. Уточните их до оформления заказа.`

No legal guarantee or seller-verification claim is invented.

## Telegram WebView hardening
- Product info-tab scrolling respects `prefers-reduced-motion` and uses non-animated scrolling when requested.
- Delivery-copy replacement uses explicit parent `removeChild` operations rather than relying on generic ChildNode removal for text nodes.
- The runtime installs with bounded one-shot retries only; there is no recurring polling or MutationObserver.

## Safety invariants
P2.12D does **not**:
- change SQL or Supabase schema;
- change backend code;
- change `marketplace-app.js` authority/business logic;
- access Supabase directly from the browser;
- call a new API;
- expose seller Telegram IDs or resolve seller contacts;
- label an active seller as KYC/identity verified;
- claim a DZ payment guarantee;
- alter checkout/order/payment authority;
- alter Platega, Stars, subscription pricing or entitlements;
- merge/promote/deploy production during the bank-review hold.

## Files
1. `.github/workflows/stage-p2-12c-merchandising-collections.yml`
2. `.github/workflows/stage-p2-12d-buyer-trust-product-decision.yml`
3. `STAGE_P2_12D_BUYER_TRUST_PRODUCT_DECISION_REPORT.md`
4. `scripts/stage_p2_12d_buyer_trust_product_decision_regression_check.py`
5. `webapp/css/dz-buyer-trust-decision.css`
6. `webapp/js/dz-buyer-trust-decision.js`
7. `webapp/js/frontend-composition.js`

## CI composition
- Exact P2.12D scope gate: no SQL/backend/marketplace-app change.
- Browser-authority gate: no direct Supabase/API/privilege/contact authority.
- Factual-trust gate: forbids fake verified-seller/payment-guarantee claims.
- Checkout-copy consistency contract with P2.9A.
- Composition single-owner check.
- P2.12C remains exact on its native P2.12B PR and invariant-only on descendants.
- Full inherited regression chain runs P2.12C, P2.12B, P2.12A, P2.11, P2.8B, P2.10D, P2.10B, P2.7, Stage 17.6, Stage 17.7 and P2.5A.

## Verification
- Python syntax — passed.
- JavaScript syntax for the trust runtime and frontend composition — passed.
- Dedicated P2.12D exact-scope/security/factual-trust gate — passed.
- P2.12C merchandising collections regression — passed.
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
- All separate top-level workflows triggered by shared composition files completed successfully on the verified candidate tree.
- The first P2.12D workflow attempt exposed only a CI invocation error: it cleared `GITHUB_BASE_REF` before calling the descendant-aware P2.10D gate, making that gate deliberately fall back to native `main` SQL-scope mode. The workflow was corrected to preserve the real descendant base; no product/security invariant was removed.
- Vercel Preview for the verified candidate tree is `READY` with `target=null`; no production promotion occurred.
- Read-only live Supabase post-check: 5 sellers / 5 active, 16 products, 18 orders, 8 reviews / 4 verified-visible, 393 product events, 0 seller subscription orders, 0 subscription payments.
- `public.merchandising_collections`, `public.seller_trial_settings` and `public.seller_trial_grants` remain absent live, proving no held migration was applied.
- Production Vercel remains `READY` on `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6`, `target=production`, Git SHA `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`.
- No authenticated Telegram tap-by-tap success is claimed from a protected Preview; the Stage verification is static/CI/read-only-infrastructure verification under the production hold.

## Risks closed
- Buyer sees seller-level review trust where the purchase decision is made without adding a second review authority.
- Empty review state is factual rather than a fake trust badge.
- Product-detail delivery copy no longer contradicts reviewed checkout behavior.
- Missing seller-authored delivery/return terms are disclosed honestly instead of being disguised by generic copy.
- Existing secure seller-contact, checkout and catalog authorities remain untouched.
- New presentation logic cannot access privileged browser/database authority.
- Parent regression gates remain usable for the stacked candidate model.

## Remaining
- Seller-side profile completeness should later encourage delivery/return/pickup completion, because buyer fallbacks cannot replace missing seller-authored policy data.
- Dedicated DZ Custom Emoji/animated assets remain separate from this trust layer.
- Authenticated Telegram tap-by-tap smoke should be performed on the controlled release path when the production hold is lifted.

## Next Stage
After P2.12D, the next growth/trust Stage should be chosen from measured gaps rather than adding more product-detail decoration. If Platega approval arrives first, payment/release work takes priority.
