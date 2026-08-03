# Stage 13.7 — Native Superadmin Control Center

Stage 13.7 moves the NEVO superadmin interface to the final Telegram-native operational shell without changing backend contracts or database structure.

## Scope

- Replaces the floating bottom navigation with a sticky horizontal control dock below the topbar.
- Introduces one opaque light/dark design owner: `webapp/css/nevo-native-superadmin.css`.
- Removes legacy `webapp/css/superadmin.css`.
- Redesigns overview metrics, platform health, seller moderation, orders and audit journal.
- Adds local order search/status filtering and audit-event search.
- Adds a current-section refresh action with Telegram haptic feedback.
- Replaces browser `confirm()` and `prompt()` dialogs with an accessible native confirmation sheet.
- Requires exact shop-name confirmation before permanent seller deletion.
- Preserves all protected `/superadmin-data`, `/seller-action` and `/notify-seller` API flows.
- Keeps immutable audit rendering based on DOM `textContent`.
- Supports Telegram light/dark themes, safe areas, keyboard focus and reduced motion.

## Versions

- Superadmin UI: `3C.21.0-native-control-center`
- Seller Admin UI: unchanged (`3C.17.0`)
- Marketplace runtime: unchanged (`3C.30.0`)
- Backend and SQL: unchanged

## Validation

Run:

```text
node scripts/native_superadmin_regression_check.js
```

The check verifies build ownership, navigation placement, filters, native confirmation, accessibility markers, legacy CSS removal and the absence of Liquid Glass or `!important` in the new owner.
