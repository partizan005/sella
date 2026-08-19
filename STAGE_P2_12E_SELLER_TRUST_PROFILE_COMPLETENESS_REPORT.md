# Stage P2.12E — Seller Trust Profile Completeness

## Status
CLOSED / VERIFIED CANDIDATE / PRODUCTION HOLD

## Parent
- Parent Stage: P2.12D — Buyer Trust & Product Decision Layer
- Parent SHA: `c4a4b83be20d3f79e634f29d94b2d011d3fef37e`
- Branch: `stage-p2-12e-seller-trust-profile-completeness`
- Draft PR: `#73`

## Read-only audit
P2.12E started from the verified P2.12D candidate plus live Supabase. No writes were made during the audit.

### Already implemented — not duplicated
- In-app Seller Workspace already owns shop profile editing.
- Seller identity is resolved from Telegram initData by the trusted backend; browser-supplied seller identity is not authority.
- Existing `/update-shop` remains the only shop-text/settings mutation path.
- Existing `/media/upload` + `/update-logo` remain the shop-logo mutation path.
- Existing Seller Workspace already exposes shop name, Instagram, description, delivery information, return policy, pickup city/address and logo management.
- P2.8A already owns the zero-product onboarding/first-product flow in the legacy seller admin and links sellers to the shop profile. P2.12E does not recreate it.
- P2.12D already owns buyer-side product trust presentation and honest fallback copy. P2.12E fixes the seller-side cause instead of adding another buyer fallback.

### Live seller-profile snapshot
There are 5 active sellers.

- 5/5 have a logo.
- 5/5 contain a non-empty description, but current description lengths range from 4 to 44 characters.
- 1/5 has seller-authored delivery information.
- 1/5 has a seller-authored return policy.
- 1/5 has both pickup city and pickup address.
- The only currently non-empty delivery string is just 3 characters long, proving that non-empty alone is not a useful readiness signal.

### Contract mismatch found
Existing Seller Workspace form limits were looser than the current trusted backend contracts:

- description: frontend 500 / backend 500;
- Instagram: frontend 100 / backend 200;
- delivery: frontend 1000 / backend 300;
- returns: frontend 1000 / backend 300;
- pickup city: frontend 120 / backend 50;
- pickup address: frontend 240 / backend 200.

The backend also requires pickup city and address to be either both present or both absent. Before P2.12E, the seller typically learned that only after a server 400 response.

## Design decision
P2.12E is frontend-only and deliberately does not fork the canonical Seller Workspace write functions.

A small presentation layer enhances the existing profile DOM after `NEVO_SELLER_PROFILE` is ready. It never performs a network request itself.

### Readiness model
`Готовность витрины` contains four core buyer-facing items, each worth 25%:

1. Logo — a safe HTTPS logo is present.
2. Description — at least 20 meaningful characters.
3. Delivery — at least 20 meaningful characters.
4. Returns/exchange — at least 20 meaningful characters.

The 20-character threshold is a UI quality/readiness heuristic only. It is not a new backend validation or publication authority.

### Pickup remains optional
Pickup is shown separately and does not affect the readiness percentage because a seller may legitimately operate without pickup.

States:
- city + address -> `Самовывоз настроен`;
- neither -> `Самовывоз не настроен` / explicitly optional;
- only one -> warning that both fields must be filled together.

### Seller interaction
- Readiness updates immediately while the seller types; there is no autosave.
- Missing checklist rows focus the existing canonical input.
- Missing logo reuses the existing logo-upload action.
- `Заполнить недостающее` jumps to the first incomplete core item.
- Before the existing save handler receives a click, P2.12E blocks only an invalid half-filled pickup pair and explains the correction. The existing backend remains the final authority.
- Existing field `maxLength` values are tightened in the DOM to mirror the current server limits and avoid silent truncation surprises.

## Safety invariants
P2.12E does **not**:
- add or apply SQL;
- modify backend code;
- modify `seller-workspace-profile.js` persistence logic;
- modify `marketplace-app.js` business authority;
- access Supabase directly from the browser;
- call `apiJson`, `apiFetch`, `fetch`, RPC or any new API;
- store readiness in local/session storage;
- trust seller/admin/Telegram identity from the browser;
- create a new seller-contact or order/payment path;
- call a seller `verified`, KYC-checked or guaranteed by DZ;
- make pickup mandatory;
- auto-save seller edits;
- use MutationObserver or recurring polling;
- merge/promote/deploy production during the Platega hold.

## Files
1. `.github/workflows/stage-p2-12d-buyer-trust-product-decision.yml`
2. `.github/workflows/stage-p2-12e-seller-trust-profile-completeness.yml`
3. `STAGE_P2_12E_SELLER_TRUST_PROFILE_COMPLETENESS_REPORT.md`
4. `scripts/stage_p2_12e_seller_trust_profile_completeness_regression_check.py`
5. `webapp/css/dz-seller-trust-profile-completeness.css`
6. `webapp/js/dz-seller-trust-profile-completeness.js`
7. `webapp/js/frontend-composition.js`

## CI composition
- Exact P2.12E scope: exactly seven reviewed files.
- No SQL/backend/canonical Seller Workspace persistence changes.
- No browser data/write authority in the P2.12E runtime.
- Existing Seller Workspace update/media routes are asserted to remain present in the canonical profile module.
- Readiness denominator is limited to the four core fields; pickup is explicitly excluded.
- Server-aligned field limits are asserted in the presentation runtime.
- No fake verified-seller/payment-guarantee claims.
- No raw decorative Unicode emoji.
- Telegram-native/dark/reduced-motion style contracts.
- P2.12D workflow is strict on its native P2.12C base and invariant-only on descendants.
- Full inherited regression chain: P2.12D, P2.12C, P2.12B, P2.12A, P2.11, P2.8B, P2.10D, P2.10B, P2.7, Stage 17.6, Stage 17.7 and P2.5A.

## Verification
- Python syntax for the P2.12E regression script — passed.
- JavaScript syntax for the P2.12E runtime and frontend composition — passed.
- Dedicated P2.12E exact-scope/security/presentation gate — passed.
- P2.12D buyer trust/product-decision regression — passed.
- P2.12C merchandising-collections regression — passed.
- P2.12B category/search regression — passed.
- P2.12A buyer merchandising regression — passed.
- P2.11 entitlement-origin regression — passed.
- P2.8B seller-approval handoff regression — passed.
- P2.10D release-composition regression — passed.
- P2.10B subscription-authority regression — passed.
- P2.7 seller-subscription lifecycle regression — passed.
- Stage 17.6 frontend-composition regression — passed.
- Stage 17.7 Supabase-hardening regression — passed.
- P2.5A bank-review regression — passed.
- All separate top-level workflows triggered by shared composition/workflow files completed successfully on the verified candidate tree.
- Read-only live Supabase post-check remained unchanged: 5 sellers / 5 active, 16 products, 18 orders, 8 reviews / 4 verified-visible, 393 product events, 0 seller subscription orders and 0 subscription payments.
- `public.merchandising_collections`, `public.seller_trial_settings` and `public.seller_trial_grants` remain absent live, proving no held migration was applied.
- Production Vercel remains `READY` on deployment `dpl_ARzbv1yy8FzWZLqfAZ39UoYrTgs6`, `target=production`, Git SHA `c0c669b589cfa303d2d5b47ed8b81d47e8f99572`.
- Vercel Git integration did not produce a P2.12E Preview deployment during verification. No manual deployment was forced during the production hold.
- No authenticated Telegram tap-by-tap E2E success is claimed; verification is static/CI/read-only-infrastructure verification under the production hold.

## Risks closed
- Sellers now see whether buyer-facing shop information is meaningfully complete instead of receiving no guidance.
- A 3-character policy no longer counts as a useful completed readiness item.
- Optional pickup is not incorrectly treated as a requirement.
- Half-filled pickup data is caught before a predictable server 400, while the server remains authoritative.
- Seller form length limits now mirror current backend contracts in the UI, reducing silent truncation surprises.
- Existing trusted profile/logo mutation paths remain the only persistence authority.
- P2.8A onboarding and P2.12D buyer trust responsibilities remain separate and are not duplicated.
- New runtime adds no browser database/network authority, no persistent local state and no recurring DOM polling.

## Remaining
- Seller profile completeness is guidance, not a substitute for moderation or identity verification.
- If measured seller behavior shows that sellers still leave policy text weak, future work may add templates/examples or structured policy fields through the existing trusted backend — only after a new audit.
- Dedicated DZ Custom Emoji/animation remains a separate visual-system task.
- Authenticated Telegram tap-by-tap smoke should be performed on the controlled release path when the production hold is lifted.

## Next Stage
After P2.12E, choose the next Stage from measured seller/buyer friction. If Platega approval arrives first, release/payment work takes priority.
