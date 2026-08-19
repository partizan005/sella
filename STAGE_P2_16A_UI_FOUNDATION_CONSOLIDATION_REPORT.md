# Stage P2.16A — DZ UI Foundation Consolidation

## Status

Candidate-only foundation Stage on top of P2.15B.1. Production remains frozen on the bank-reviewed P2.5A baseline while Platega review is pending.

## Audit basis

The read-only CSS audit found multiple generations of shared visual values: early `tokens.css`, early and late `nevo-native-core.css`, the approved reference layer, seller/admin-specific aliases and later Stage overrides. P2.15B.1 also proved that a later component can be present in code while an older `!important` owner still wins the actual browser cascade.

## Design decision

P2.16A does not redesign screens. It establishes a stable foundation so the later Catalog, Cart, Product Detail and Control Plane stages can redesign against one contract.

Canonical foundation rules:

- canonical shared namespace: `--dz-*`;
- Telegram theme parameters are authoritative when available;
- system/SF/Segoe typography; no Manrope authority for new DZ UI;
- 4pt spacing rhythm;
- canonical radii 8 / 10 / 12 / 14 px plus pill;
- page inline 12 px;
- base row 52 px;
- reviewed interactive target baseline 44 px;
- normal cards have no shadow;
- floating sheets may use the floating shadow token;
- semantic green/red/orange are state colors, not decorative marketplace colors;
- legacy `--nv-*` remains a compatibility namespace while components migrate.

## Implementation

### `webapp/css/tokens.css`

- becomes the canonical DZ shared-token authority;
- introduces light and dark Telegram-first `--dz-*` tokens;
- maps the current `--nv-*` shared namespace to DZ tokens at the theme-owning selectors;
- keeps old brand/status/glass tokens quarantined as frozen compatibility values instead of deleting them in a big-bang migration;
- adds no new runtime stylesheet.

### `webapp/css/dz-ui-ownership.json`

Adds a machine-readable component ownership map. It records the current visual owner for Home/Search, Catalog/Product, Cart/Checkout, Theme Appearance, Seller Orders, Buyer Orders, Seller Admin, Superadmin and the approved buyer reference/profile/navigation layer.

The seller-order entry carries explicit forbidden legacy owners so the P2.15B cascade regression cannot return silently.

### Regression protection

`stage_p2_16a_ui_foundation_consolidation_regression_check.py` verifies:

- exact Stage scope;
- no SQL, backend, bot, runtime JS or HTML information-architecture changes;
- canonical DZ token values and Telegram theme fallbacks;
- DZ→`--nv-*` compatibility aliases;
- legacy palette quarantine;
- ownership-manifest validity and owner-file existence;
- seller-order single-owner protection;
- explicit boundaries for P2.16B Catalog, P2.16C Cart and P2.17 Control Plane work.

## Scope intentionally excluded

P2.16A does **not**:

- rebuild the Catalog page — that is P2.16B;
- redesign Cart/Checkout — that is P2.16C;
- replace Product Detail tabs/IA — that is P2.16D;
- expand Superadmin/Control Plane capabilities — that is P2.17;
- change seller navigation;
- change backend, Supabase, payments or Platega;
- promote or merge production.

## Verification contract

The Stage is candidate-ready only when:

- the PR diff contains only the five declared files;
- P2.16A regression is green;
- P2.15B.1 and inherited P2 regression chain remain green;
- Vercel preview for the implementation head is `READY` when the account build-rate window permits it;
- no production promotion occurs while the Platega bank-review hold remains active.

## Next

After P2.16A verification, proceed to P2.16B — Catalog / Categories Rebuild using the new DZ foundation rather than creating another independent CSS design system.
