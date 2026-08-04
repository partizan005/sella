# NEVO Stage 13.10 — Buyer Polishing

## Scope

This stage polishes the existing buyer interface without changing checkout, inventory, authentication, seller-admin, or superadmin architecture.

## Changes

- Removed the legacy double horizontal inset that made the Mini App look narrow on phones.
- Enlarged home category rows, media, titles, descriptions, and counts.
- Rebuilt catalog cards around a 3:4 product-photo-first hierarchy.
- Removed direct add-to-cart from catalog previews because variants must be chosen on the product page.
- Kept favorite actions directly on product photos.
- Added shared photo rendering for catalog cards and new arrivals: a full uncropped foreground image with a low-opacity cover layer behind it, without blur or image padding.
- Removed image padding from product detail media.
- Added product-origin state and scroll restoration through history.state so Back returns to the previous catalog position.
- Fixed the product price row by removing the legacy dark banner owner.
- Replaced the share glyph with an iOS-style export icon.
- Added semantic Telegram-style colored icons to the buyer profile.
- Renamed the automatic theme mode to “Авто”; first-time users now follow Telegram or device appearance, while Light and Dark remain selectable.
- Increased product-page bottom reserve so the fixed commerce bar does not cover the last option.
- Included the live release smoke checker in the package so Stage 13.10 remains self-contained when Stage 13.9 was not installed separately.

## Safety boundaries

No changes were made to:

- order API payloads;
- atomic inventory reservations;
- checkout idempotency;
- review eligibility or review writes;
- Telegram server authentication;
- seller-admin or superadmin behavior.

## Version

- Buyer UI: 3C.32.0-buyer-polish
- Bot WebApp runtime: 3C.32.0

No SQL migration is required.
