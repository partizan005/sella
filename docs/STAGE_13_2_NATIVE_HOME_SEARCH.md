# NEVO Stage 13.2 — Native Home and Search

## Purpose

Stage 13.2 moves the buyer home page and catalog search into the final NEVO visual system: Telegram-native information hierarchy, compact system surfaces and NEVO violet brand accents.

This stage does not duplicate the marketplace business logic. Existing catalog loading, categories, product details, favorites, shop referral pages and verified Telegram authorization continue to use the same runtime.

## Home page changes

- compact native application bar with the NEVO wordmark and notifications;
- flat Telegram-style search field without Liquid Glass;
- restrained branded hero slider;
- categories grouped into one native list instead of separate floating cards;
- two-column compact subcategory actions inside an expanded category;
- compact horizontal new-arrivals cards;
- unified light and dark themes from the shared `nv-*` tokens;
- safe-area spacing preserved above the Stage 13.1 bottom navigation.

## Search changes

- dedicated sticky search header with back and clear actions;
- immediate search by product name, brand, article and broad category query;
- native vertical result list with product image, category, brand, price and favorite action;
- helpful empty state and quick category suggestions;
- Enter in the home search opens the full search screen with the current query;
- Escape closes search on keyboard-capable devices;
- light Telegram haptic feedback for search and category interactions;
- existing escaping and HTTPS URL validation remain mandatory for dynamic result markup.

## CSS ownership cleanup

The buyer page no longer loads:

- `home-refinement.css`;
- `home-categories-accordion.css`.

The new owner is:

- `webapp/css/nevo-native-home-search.css`.

The new stylesheet contains no `!important` and no Liquid Glass blur. Legacy high-priority home-card declarations were removed from `buyer-final-pass.css`, and old light-theme ownership of home/search surfaces was removed from `buyer-ui-reset.css`.

The number of active buyer stylesheet links is reduced by one even after adding the new final owner.

## Versions

- Marketplace build: `3C.27.0-native-home-search`
- Bot WebApp runtime: `3C.27.0`

## Regression coverage

- Python deployment compile;
- dependency lock integrity;
- complete security regression;
- Telegram write-access regression;
- storage migration regression;
- seller profile regression;
- compact profile regression;
- native profile settings regression;
- native design foundation regression;
- animated navigation regression;
- native home and search regression;
- JavaScript syntax;
- Git whitespace validation.

No SQL migration is required.
