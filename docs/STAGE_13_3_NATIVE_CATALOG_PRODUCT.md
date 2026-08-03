# Stage 13.3 — Native catalog and product

## Scope

- Enlarged home category rows, images and typography after production validation.
- Rebuilt category headers and category search surfaces in the final Telegram-native NEVO system.
- Rebuilt catalog cards with larger readable typography, cleaner media, ratings, stock states and compact cart action.
- Rebuilt product detail into native grouped sections: summary, seller contact, description, variants, details, delivery and returns.
- Replaced the fixed product action glass layer with an opaque system commerce bar.
- Removed legacy catalog stylesheet ownership instead of adding another refinement layer.

## Removed legacy owners

- `webapp/css/catalog-product-refinement.css`
- `webapp/css/catalog-card-consistency.css`
- Product/catalog ownership from `buyer-ui-reset.css`, `buyer-final-pass.css`, `final-interface.css` and `no-liquid-glass.css`

## Runtime

- Marketplace build: `3C.28.0-native-catalog-product`
- Bot WebApp runtime: `3C.28.0`
- No SQL migration required.
