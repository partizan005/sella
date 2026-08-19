# Stage P2.15B — Seller Order Fulfillment Clarity

**Date:** 2026-08-19  
**Branch:** `stage-p2-15b-seller-order-fulfillment-clarity`  
**Parent stage:** `stage-p2-15a-buyer-product-media-grid-consistency` @ `ae66e145af77f6b27961ed914aa4528931d539f0`  
**Scope:** candidate-only seller order UX. No production promotion, SQL, Supabase schema/RLS, backend/bot, payment-provider or Platega changes.

## Audit

The trusted seller order endpoint already returns the fulfillment data needed to act on an order:

- buyer name and phone;
- buyer address / pickup point;
- delivery method;
- payment method;
- current order status and item details.

Seller ownership is already authoritative on the backend: Telegram initData is verified, the seller is resolved server-side, and `/seller-orders` is filtered by the resolved seller id. The browser-provided `seller_id` remains only a routing hint.

The gap was presentation. The existing Telegram-native seller order card had the correct trusted data path but did not expose enough operational context, and the initial P2.15B pass still used generic settings-style detail rows rather than a dedicated order command surface.

The approved visual direction is a compact Telegram-native operational card: product snapshot first, then buyer/fulfillment context, one clear next-step hint, and the existing authoritative status action.

## Design contract

P2.15B keeps one seller order owner and uses the already-authorized response only.

1. **Fast local status filtering**
   - All;
   - New;
   - In assembly;
   - Ready for pickup;
   - Shipped;
   - Completed;
   - Cancelled.
   - Counts and filtering are computed from the already fetched seller order list; no extra route or server-side business logic is introduced.

2. **Buyer contact**
   - buyer name;
   - phone when present;
   - phone is rendered as a `tel:` link for a native mobile handoff.

3. **Fulfillment**
   - human-readable delivery method;
   - address / pickup point when present;
   - compact Telegram-style icon/value rows instead of repeated web-form labels.

4. **Payment method, not payment status**
   - online;
   - on delivery;
   - coordinate with buyer.
   - P2.15B never labels an order as paid because the current seller payload does not provide a payment-status authority.

5. **Next-step clarity**
   - pending → start assembly;
   - assembly + pickup → prepare for pickup;
   - assembly + delivery → hand to delivery;
   - ready → hand to buyer;
   - shipped → complete only after receipt.
   - the next-step surface is explanatory only and is deliberately not a button.

6. **Single mutation owner**
   - the existing `Статус` row remains the only actionable order-state control;
   - all transitions continue through the existing `/update-order-status` trusted backend path;
   - no second status workflow or direct database mutation is introduced.

7. **Telegram-native visual rules**
   - existing DZ/Telegram system tokens remain authoritative;
   - Telegram/system blue is the active accent;
   - status colors are soft semantic tints, not promotional decoration;
   - no gradients or backdrop blur are introduced into the P2.15B order surface;
   - no new CSS presentation file or frontend loader is introduced.

## Implementation

### `webapp/js/seller-workspace-telegram.js`

- keeps the existing seller workspace runtime owner and its inherited compatibility build `16.2F.1`;
- adds a dedicated P2.15B stage marker `P2.15B.0` for the updated CSS cache key and diagnostics, without rewriting the established frontend-composition contract;
- adds local status filter definitions and counts;
- adds native user/phone/location/payment icon primitives;
- renders date + time for operational clarity;
- renders buyer phone, delivery method, address/pickup point and payment method as a compact fulfillment block;
- renders a non-actionable next-step surface;
- keeps the existing `/update-order-status` mutation path unchanged.

### `webapp/css/seller-workspace-telegram.css`

- remains the single seller workspace visual owner;
- adds the P2.15B order command-surface section inside the existing file;
- adds horizontal Telegram-style status chips with counts;
- refines order-card header/status badge hierarchy;
- enlarges product media slightly while preserving dense mobile rhythm;
- adds compact fulfillment icon rows;
- adds a quiet blue next-step surface;
- keeps status and total in the existing grouped-row pattern;
- includes <=390px responsive handling without introducing another CSS file.

## Security and regression boundaries

P2.15B does not change:

- seller authentication or seller ownership resolution;
- order mutation authority;
- Supabase schema, RLS, storage or functions;
- buyer checkout/order creation;
- payment processing or payment status;
- bot runtime;
- Platega integration;
- production deployment configuration;
- global buyer navigation or seller-wide navigation architecture;
- the established `frontend-composition.js` seller runtime loader version.

The stage surfaces PII only inside the seller order response that the trusted backend already authorizes for the owning seller.

## Regression finding and correction

During visual convergence, an intermediate candidate changed the legacy seller runtime marker to `16.2F.2`. P2.15B itself passed, but the inherited P2.13 cancellation guard correctly flagged that the established base runtime/composition contract had moved.

The correction keeps `16.2F.1` as the inherited base-runtime compatibility marker and gives P2.15B its own `P2.15B.0` stage marker. The new marker owns the seller CSS cache key and diagnostics. This keeps the child Stage narrow instead of rewriting P2.13/Stage17.6 history merely to accommodate a presentation change.

## Verification gates

The stage is considered candidate-ready only when:

- `node --check webapp/js/seller-workspace-telegram.js` passes;
- the P2.15B regression script prints `STAGE_P2_15B_SELLER_ORDER_FULFILLMENT_CLARITY_OK`;
- the exact PR scope contains only the five P2.15B files, including the existing seller CSS owner;
- the P2.15B GitHub Actions workflow is green;
- inherited P2.15A and earlier regression checks remain green;
- candidate Vercel Preview is ready and serves the P2.15B runtime plus CSS keyed by `P2.15B.0`;
- no production promotion occurs while the Platega bank-review hold remains active.

## Visual QA constraint

The candidate Vercel URL opened directly in Safari does not receive Telegram Mini App `initData`; the application therefore correctly shows the protected Telegram-session gate instead of seller data. We must not add an authentication bypass just to preview the UI.

The approved reference has been implemented in code. Final real-data Telegram WebView visual acceptance remains a release gate when the candidate can be exercised through an authorized Telegram Mini App URL without violating the current Platega review freeze.

This limitation does **not** justify changing the bank-review bot link, weakening initData verification, adding a preview bypass, or promoting the candidate to production.

## Remaining / next gate

No production deployment is part of P2.15B. After automated verification, keep the PR draft/candidate. The next planned UI stage is P2.16A — DZ UI Foundation Consolidation, unless a concrete P2.15B regression is found first.
