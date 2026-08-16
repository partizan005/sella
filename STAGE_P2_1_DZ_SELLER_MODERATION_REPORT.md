# Stage P2.1 — DZ Seller Moderation Polish

## Audit
- DZ Seller already ran as an isolated Telegram bot on the shared bot service.
- Payment Core, seller identity, polling lease and fail-closed pre-provider boundary were already correct and were not redesigned.
- The main moderation risk was presentation: callback navigation accumulated messages, public feature wording could look like physical-goods sales, and the Documents action linked reviewers into the general marketplace document surface.
- No SQL/DDL, new Vercel project, new Timeweb service or new Supabase project was required.

## Changed
- Added polished Telegram bot profile descriptions that clearly identify DZ Seller as digital seller-software access.
- Changed tariff buttons to show plan, price and 30-day period directly.
- Reframed Business/Pro capabilities as software tools and settings rather than a physical-goods checkout surface.
- Renamed the primary CTA to `Оформить доступ`.
- Added self-contained `Условия доступа DZ Seller` inside the bot and removed the general marketplace documents link from the moderation path.
- Added an in-bot Support screen while retaining the existing DZ support destination.
- Converted callback navigation to a single-card edit flow instead of creating a new message for every tap.
- Added HTML escaping for seller-controlled shop/name data before rendering it in Telegram HTML messages.
- Kept Platega integration fail-closed: no charge is created before provider credentials/integration exist.

## Verified
- Python syntax: SUCCESS.
- Existing Stage P2 DZ Seller foundation regression: SUCCESS.
- New Stage P2.1 moderation regression: SUCCESS.
- Full NEVO/DZ Regression Gate run `31936704638`: SUCCESS, including all prior Stage 16 checks.

## Risks closed
- Reduced moderation ambiguity between digital subscription access and physical marketplace goods.
- Removed the general marketplace documents detour from the reviewer flow.
- Prevented seller-controlled HTML markup from affecting the subscription-status message.
- Reduced chat clutter and accidental duplicate navigation messages.

## Remaining
- Real Platega checkout/callback remains intentionally unimplemented until Platega approves the project and issues integration credentials.
- Final live verification after Timeweb autodeploy: seller-bot lease heartbeat, `/start`, Business/Pro, `Оформить доступ`, `Условия доступа`, profile description and single-card navigation.

## Next Stage
- Send `@dz_seller_bot` to Platega once the live moderation flow is visually verified.
- After merchant credentials are issued: Stage P3 — trusted server-side Platega checkout + callback + Payment Core activation.
