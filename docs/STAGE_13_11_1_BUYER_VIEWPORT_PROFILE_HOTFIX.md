# NEVO Stage 13.11.1 — Buyer viewport and profile hotfix

## Scope

- Lock the buyer catalog to the Telegram viewport without hiding a wider broken layout.
- Preserve horizontal scrolling only for intentional rails such as filters and carousels.
- Reset horizontal scroll when pages change and when returning from product detail.
- Make favorite state consistently red in catalog, home, search, cart, and product detail.
- Add semantic color icons to the seller workspace inside the buyer profile.
- Center the buyer identity block deterministically and reserve space above bottom navigation.
- Keep independent scroll positions for Personal and Shop profile tabs.
- Use a deterministic inline SVG for editing the shop profile.
- Lighten the full-photo unavailable state and format ruble prices consistently.

## Non-goals

No changes to checkout, inventory reservation, reviews, seller authorization, admin backend, or Supabase schema.

## Version

- Buyer UI: 3C.33.1-buyer-hotfix
- Bot WebApp runtime: 3C.33.1
