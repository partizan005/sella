# Stage P2.14 — Post-Order Confidence & Communication

## Status
CLOSED / VERIFIED CANDIDATE / PRODUCTION FROZEN UNTIL PLATEGA RESPONSE

## Parent
- Parent Stage: P2.13A — Home Launch Content Finalization
- Parent SHA: `2588dda9cdd0f1eaa5e9c83980cd115d94640a4e`
- Branch: `stage-p2-14-post-order-confidence-communication`
- Draft PR: #76

## Goal
Make the in-app notification center accurately reflect buyer order lifecycle changes without creating a second notification backend or changing the proven Telegram push flow.

## Read-only audit
P2.14 began with GitHub and live Supabase read-only checks.

Confirmed:
- `/my-orders` is already the authenticated buyer order authority;
- Telegram bot already sends buyer status updates and honors server-side notification preferences;
- `assembly / В сборке` is intentionally treated as an internal seller status and does not generate buyer Telegram spam;
- the Mini App notification center is derived from current `orderHistory`, not a separate notification table;
- current seen-state uses only the order ID, so a later status for an already-seen order does not become unread;
- opening the notification center renders current cache but does not itself refresh `/my-orders`;
- notification cards route to the generic Profile rather than directly to Orders;
- live notification preferences contain 2 rows and no buyer has explicitly opted out;
- live historical orders are terminal: 14 completed and 4 cancelled.

## Design decision
P2.14 remains presentation-only.

Telegram messages stay the push channel. `/my-orders` stays the source of truth for current order state. The Mini App notification center becomes a status-event view over that existing data.

No notification-events table, WebSocket, realtime subscription, browser Supabase access or second order endpoint is added.

## Implementation
### Status-aware unread identity
The runtime derives an event key from:
- stable order identity;
- normalized current order status.

This means an order already seen as `pending` can become unread again when its current status later becomes `shipped`, `ready`, `done`, `cancelled`, etc.

### Backward-compatible seen-state migration
Legacy local seen values contain only order IDs. On first candidate run, a legacy seen ID is mapped to the status currently present in local order history. This prevents every historical order from appearing unread solely because the key format changed.

When a genuinely newer status arrives from `/my-orders`, it receives a different status-event key and therefore becomes unread correctly.

### Fresh-on-open notification center
Opening the bell:
1. keeps the existing immediate cached render;
2. marks the currently displayed status events seen;
3. refreshes orders through the existing `loadOrdersFromSupabase()` owner;
4. rerenders if the notification overlay is still open;
5. marks the freshly rendered status events seen.

This avoids a blank loading state while ensuring the open notification center converges to backend state.

### Direct order navigation
Notification-card click is intercepted in capture phase and routed to the existing `openOrders()` flow rather than the generic profile page.

No new navigation route or mutation is created.

## Safety invariants
P2.14 does **not**:
- add or apply SQL;
- change backend or bot code;
- change Telegram notification preferences;
- create another notification persistence table;
- call Supabase/RPC from the browser;
- add service-role/secret credentials;
- add WebSocket/realtime ownership;
- use MutationObserver or recurring polling;
- mutate production or live Supabase;
- merge/promote while Platega review is pending.

## Files
1. `webapp/js/dz-post-order-confidence.js`
2. `webapp/js/frontend-composition.js`
3. `scripts/stage_p2_14_post_order_confidence_regression_check.py`
4. `.github/workflows/stage-p2-14-post-order-confidence-communication.yml`
5. `STAGE_P2_14_POST_ORDER_CONFIDENCE_COMMUNICATION_REPORT.md`

## Verification results
Verified on the complete pre-squash candidate tree:

- exact scope: 5 files / 0 SQL / 0 backend;
- JavaScript syntax: passed for P2.14 runtime and frontend composition;
- Python syntax: passed for P2.14 regression script;
- P2.14 static invariants: passed;
- P2.14 Node runtime behavior harness: passed;
- legacy seen order ID did not create a false unread after migration;
- same order changing `pending -> shipped` produced a new unread event;
- marking current status event seen cleared the badge;
- opening notification center refreshed through existing `loadOrdersFromSupabase()` and rerendered;
- notification card capture navigation opened Orders and did not execute the old generic Profile action;
- P2.13A and P2.13: passed;
- P2.12E, P2.12D, P2.12C, P2.12B, P2.12A: passed;
- P2.11 and P2.8B: passed;
- P2.10D, P2.10B and P2.7: passed;
- Stage17.6 frontend composition: passed;
- Stage17.7 Supabase hardening: passed;
- P2.5A bank-review regression: passed;
- every parallel top-level workflow triggered on the verified candidate completed successfully.

### Vercel Preview proof
Vercel Git integration produced READY `target=null` P2.14 previews for the runtime-bearing candidate tree. The latest runtime-bearing deployment used for asset proof was:
- deployment `dpl_Cdt4QbfashCoNmx8mWG1jhuDudFv`;
- Git SHA `727abc8704d1bdd6a181898f704f56e2c788da3e`;
- URL `sella-cyiaviduj-partizan005s-projects.vercel.app`;
- state `READY`;
- `target=null`.

Protected Preview asset `/js/dz-post-order-confidence.js?v=P2.14.0` returned HTTP 200 and contained the reviewed status-event runtime. Later candidate commits added only workflow/report files; no runtime/business code changed after this proof.

### Live Supabase post-check
Read-only post-check after implementation remained:
- 5 sellers / 5 active;
- 16 products;
- 18 orders;
- 8 reviews / 4 verified-visible;
- 393 product events;
- 0 subscription orders;
- 0 subscription payments;
- 2 notification-preference rows / 0 opt-outs;
- orders still 14 completed / 4 cancelled;
- `merchandising_collections` absent live;
- trial settings/grants tables absent live;
- live Home still `Nevo · Одежда`, `Nevo · Косметика`, `Nevo · Парфюм` with targets `clothes`, `beauty`, `perfume`.

This proves P2.14 did not mutate live data or schema.

### Production boundary
Production Vercel remains unchanged:
- deployment `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6`;
- Git SHA `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`;
- `READY`;
- `target=production`;
- alias `sella-chi.vercel.app`.

## Risks closed
- order status changes can no longer disappear behind an already-seen order ID in the candidate notification center;
- notification center can converge to current backend state when the buyer opens it;
- notification cards reduce post-order navigation friction by going directly to Orders;
- Telegram push and `/my-orders` authority remain unchanged.

## Remaining
- full authenticated Telegram E2E of a genuinely non-terminal order lifecycle will be performed in the controlled production release/smoke stage after Platega replies;
- production remains intentionally frozen.

## Next
Continue candidate-only product improvement while production remains frozen until Platega replies.
