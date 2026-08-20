# Stage P2.16C — Cart / Checkout Refinement

## Status

Candidate-only buyer UX Stage on top of P2.16B. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

## Read-only audit basis

The audit found that Cart / Checkout business authority is already substantially stronger than the visible interface and should not be rebuilt in this Stage.

Verified current behavior:

- checkout requires verified Telegram `initData`;
- the browser sends product id, quantity, size and color rather than trusting browser price or seller authority;
- `/send-order` reloads product records from the trusted backend database path;
- seller activity, product publication, variants and stock are revalidated server-side;
- live Supabase `nevo_create_checkout_reservation` is the atomic checkout authority;
- the live function has a fixed `search_path`, is `SECURITY DEFINER`, and execute access is restricted to trusted database roles;
- the function locks inventory, resolves canonical product price and seller, reserves exact SKU stock, creates per-seller sub-orders, and reuses an existing buyer checkout for idempotent retry;
- multi-seller checkout grouping is therefore preserved rather than reimplemented in presentation code.

No backend, SQL, schema, RLS, storage, bot, payment-provider or Platega change is required for P2.16C.

## Audit findings

The visible Cart / Checkout layer had five main UX and ownership issues:

1. savings appeared twice: once as a green per-shop `Экономия` strip and again in the final cart summary;
2. semantic green was being used as commerce decoration rather than a real success state;
3. quantity, favorite and remove controls were 38px despite the P2.16A 44px touch-target contract;
4. Cart summary prioritized item/shop counts rather than the financial decision `Товары / Скидка / Итого`;
5. `nevo-reference-final.css` still contains late high-specificity Cart theme compatibility selectors even though the ownership manifest assigns Cart / Checkout to `nevo-native-cart-checkout.css`.

Checkout also presented two large colored delivery tiles and a payment `<select>` even though P2.9A already restricts payment to `ask_seller`. That makes the payment field look selectable when it is actually an informational handoff.

## Design decision

P2.16C keeps existing business functions and rebuilds only their presentation contract.

### Cart

- preserve per-seller grouping;
- preserve exact variant, stock and quantity behavior;
- remove the rendered per-shop green savings promotion;
- expose one calm financial summary: `Товары`, optional `Скидка`, `Итого`;
- retain discount information without green decoration;
- raise quantity/favorite/remove targets to the canonical 44px minimum;
- use P2.16A `--dz-*` typography, radii, surfaces, borders and motion;
- keep the existing `Оформить заказ` entry into checkout.

### Checkout

- convert delivery method selection into Telegram-style grouped rows;
- use DZ blue for the selected state and leave green for actual positive status only;
- retain existing pickup availability and automatic delivery fallback;
- present `Согласовать с продавцом` as a static payment handoff instead of a fake interactive selector;
- keep buyer contact validation unchanged;
- keep the existing order summary and multi-seller information;
- use `Отправить заказ` as the normal submit copy because DZ is sending an order request, not collecting product payment.

## Ownership

Canonical Cart / Checkout visual geometry remains:

- CSS owner: `webapp/css/nevo-native-cart-checkout.css`;
- presentation runtime: `webapp/js/dz-buyer-checkout-handoff.js`;
- shared values: P2.16A `--dz-*` foundation tokens.

No new runtime stylesheet is added.

`webapp/css/dz-buyer-checkout-handoff.css` remains because it is already loaded by the P2.9A release composition. In P2.16C it is constrained to a narrow compatibility/cascade-quarantine role: it mirrors canonical `--dz-*` theme values at enough specificity to prevent the old late `nevo-reference-final.css` Cart integrity rules from retaking color/surface authority. It must not define independent spacing, geometry, typography or palette values.

This is intentionally different from pretending the legacy reference selectors no longer exist. They remain technical debt until the broader approved reference owner is decomposed; P2.16C quarantines them without adding another design system.

## Implementation

### Presentation runtime

`dz-buyer-checkout-handoff.js` preserves its P2.9A build and payment boundary while adding `P2.16C.0` presentation behavior.

It wraps existing Cart / Checkout presentation functions only after their canonical business behavior runs:

- `renderCart` / `openCart` refresh the financial presentation;
- per-shop savings nodes are removed from the rendered Cart;
- existing summary values are converted to merchandise total / discount / final total;
- `selectDeliveryMethod` keeps the original selection authority and refreshes the grouped-row state;
- `updateSubmitButtonState` keeps availability/disabled logic and only normalizes the normal CTA to `Отправить заказ`;
- `openOrder` retains the P2.9A delivery fallback and payment handoff.

The runtime adds no API request, Supabase client, polling loop, DOM observer or seller-identity authority.

### Canonical CSS

The P2.16C section in `nevo-native-cart-checkout.css` is scoped to:

- `#cartPage.dz-cart-refined`;
- `#orderPage.dz-checkout-refined`.

It consumes `--dz-*` directly and adds no promotional gradients or Liquid Glass. Ordinary surfaces use the canonical no-card-shadow contract.

## Descendant regression compatibility

P2.16C extends `dz-ui-ownership.json`, which is also a P2.16B path. The P2.16B workflow is therefore adjusted in this child candidate chain so that:

- PR #81 still runs exact P2.16B scope when its base is `stage-p2-16a-ui-foundation-consolidation`;
- descendant PRs run the P2.16B architectural invariants with `GITHUB_BASE_REF=` instead of falsely treating later ownership-manifest changes as P2.16B scope violations.

The verified P2.16B branch itself remains unchanged at `03f5915642d5bf546e9674d567396876a63533d3`.

## Security / production boundary

P2.16C changes:

- no SQL or DDL;
- no live Supabase schema/RLS/storage;
- no backend or bot code;
- no `/send-order` or checkout RPC authority;
- no product price or seller authority;
- no frontend composition;
- no payment provider or Platega surface;
- no production deployment or promotion.

Production remains on the bank-reviewed baseline.

## Verification contract

Candidate-ready requires:

- exact diff limited to the eight declared P2.16C files;
- JS/Python/JSON syntax checks;
- P2.16C regression success;
- P2.16B and P2.16A descendant invariants remain green;
- the inherited P2 chain through the bank-review regression remains green;
- checkout authority markers still prove browser payload does not supply price/seller authority;
- canonical owner and cascade-quarantine constraints remain enforced;
- Vercel exact-head Preview is checked when the current account build-rate limit permits it;
- no production promotion during the Platega hold.

## Known remaining work

- exact-head visual QA in Vercel / Telegram WebView remains a verification gate while Vercel build-rate limiting is active;
- legacy Cart selectors inside `nevo-reference-final.css` are quarantined but not yet physically removed because that stylesheet remains the approved profile/navigation compatibility owner;
- P2.16D remains the planned Product Detail information-architecture redesign.

## Next

After P2.16C code verification, continue to P2.16D Product Detail while candidate visual verification proceeds independently from production.
