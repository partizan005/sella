# Stage 16.5.4 — Category-Aware Sizing

## Changed
- Category/audience-aware seller size presets and explicit size schemes.
- Server-side scheme/category validation for authenticated full product mutations.
- Automatic size-chart routing for international clothing, RU clothing (men/women), and EU shoes.
- Compact buyer fit affordance opening the existing size guide.
- Single plus renderer, corrected variant spacing, Telegram-native delete confirmation.

## Security / architecture
- No SQL or schema changes. `size_scheme` is stored in existing `extra_fields`.
- Seller authority remains in existing authenticated backend handlers.
- Validator preserves legacy clients when `size_scheme` is absent, while current DZ editor sends it explicitly.
- No Supabase/service-role logic was added to frontend.

## Verification
- Python and JavaScript syntax via existing Regression Gate.
- Static regression for category separation, buyer fit compaction, delete confirmation, runtime cache and backend middleware.

## Regression risks
- Existing legacy inventory migration flow remains unchanged.
- Quick metadata updates that omit `variants` are not blocked by sizing validation.
- Custom brand sizes remain possible through the explicit custom scheme.
