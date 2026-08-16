# Stage P2.2 — DZ Seller Bank Review Compliance

## Goal
Prepare the standalone `@dz_seller_bot` for Platega/bank moderation by restoring the previously approved legal-document discoverability and temporary review code without enabling provider payments or changing the existing XTR/Telegram Stars legal contour.

## Changed
- `bot/dz_seller_bot.py`
  - build marker moved to `P2.2`;
  - main menu entry renamed from `Условия доступа` to `Документы`;
  - added permanent links to the existing published User Agreement and Privacy Policy;
  - retained self-contained Business/Pro access terms inside the bot;
  - added bank review code `Plaтега` to Documents and Support screens;
  - `/documents` now exposes documents and the review code;
  - existing Business `9 990 ₽ / 30 дней` and Pro `19 990 ₽ / 30 дней` pricing is unchanged;
  - provider checkout remains fail-closed and performs no charge.
- `scripts/stage_p2_1_dz_seller_moderation_regression_check.py`
  - evolved only for the current P2.2 build marker while preserving prior P2.1 safety contracts.
- `scripts/stage_p2_2_bank_review_compliance_regression_check.py`
  - added permanent guards for bank-review code, legal links, tariff prices, digital-only disclosure, published legal pages, and fail-closed provider behavior.
- `.github/workflows/nevo-regression.yml`
  - P2.2 regression added to syntax and execution gates.

## Explicitly unchanged
- No SQL / DDL / RLS / Supabase schema changes.
- No Platega credentials or provider API integration.
- No activation of real payment checkout.
- No removal or rewrite of the existing XTR / Telegram Stars language in the public legal documents.
- No change to marketplace bot token, seller bot token isolation, runtime leases, Payment Core, or seller identity boundary.

## Verification
- Branch based exactly on main `c7c239c78be340210b12573588be88012b71342b`.
- Expected diff after implementation: only bot compliance UI, regression coverage, CI and this report.
- GitHub branch Regression Gate run `31941809450`: SUCCESS.
- Vercel preview status for branch head: SUCCESS.
- Existing production legal pages were audited before implementation and confirmed published with HTTP 200; the documents hub, User Agreement and Support already contain review code `Plaтега`.

## Risks closed
- Bank reviewer no longer needs to discover legal documents through the physical-goods marketplace flow.
- Review code is visible directly inside the isolated subscription bot.
- Legal-document and review-code presence is now protected by regression tests.
- Digital-subscription wording and no-charge pre-provider boundary remain enforced.

## Remaining
- Merge P2.2 to main and verify production deployment / fresh `telegram-polling-dz-seller` lease owner.
- After live bot verification, send `@dz_seller_bot` back to Platega for bank review.
- Real Platega provider integration remains a later Stage after merchant credentials are issued.
