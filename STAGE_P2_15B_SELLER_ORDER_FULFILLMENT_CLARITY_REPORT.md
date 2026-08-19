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

The gap was presentation: the Telegram-native seller order card showed buyer name, raw delivery method, status and total, but omitted phone, address and payment method. The seller therefore had to leave the order context or guess the next operational step.

## Design contract

P2.15B keeps one compact Telegram-native order card and adds only fulfillment information that already exists in the authorized response:

1. **Buyer contact**
   - buyer name;
   - phone when present.

2. **Fulfillment**
   - human-readable delivery method;
   - address / pickup point when present.

3. **Payment method, not payment status**
   - online;
   - on delivery;
   - coordinate with buyer.
   - P2.15B never labels an order as paid because the current seller payload does not provide a payment-status authority.

4. **Next-step clarity**
   - pending → start assembly;
   - assembly + pickup → prepare for pickup;
   - assembly + delivery → hand to delivery;
   - ready → hand to buyer;
   - shipped → complete only after receipt.

5. **Single mutation owner**
   - the existing `Статус` row remains the only actionable order-state control;
   - all transitions continue through the existing `/update-order-status` trusted backend path;
   - no second status workflow or direct database mutation is introduced.

## Implementation

- `webapp/js/seller-workspace-telegram.js`
  - extends the existing order-card owner instead of adding a new runtime layer;
  - normalizes delivery/payment method labels;
  - renders phone, address/pickup point, payment method and next-step guidance;
  - keeps terminal and active status behavior unchanged;
  - keeps the existing seller status mutation path unchanged.

No new CSS file is introduced. Existing Telegram-native `.sn-detail-row` / `.sn-detail-value` primitives already provide the required grouping, alignment and long-value wrapping.

## Security and regression boundaries

P2.15B does not change:

- seller authentication or seller ownership resolution;
- order mutation authority;
- Supabase schema, RLS, storage or functions;
- buyer checkout/order creation;
- payment processing or payment status;
- bot runtime;
- Platega integration;
- production deployment configuration.

The stage surfaces PII only inside the seller order response that the trusted backend already authorizes for the owning seller.

## Verification gates

The stage is considered complete only when:

- `node --check webapp/js/seller-workspace-telegram.js` passes;
- the P2.15B regression script prints `STAGE_P2_15B_SELLER_ORDER_FULFILLMENT_CLARITY_OK`;
- the exact PR scope contains only the four P2.15B files;
- the P2.15B GitHub Actions workflow is green;
- inherited P2.15A and earlier regression checks remain green;
- candidate Vercel Preview is ready;
- visual QA confirms on a real seller order that phone/address/payment-method/next-step remain readable in Telegram WebView and status actions still work as before.

## Remaining / next gate

No production deployment is part of P2.15B. After automated checks, perform candidate visual acceptance. After P2.15B is accepted, the next planned UI stage is P2.16A — DZ UI Foundation Consolidation, unless a concrete regression requires a narrower correction first.
