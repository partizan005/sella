# Stage P3.5D.1 — Payment Contract Regression Repair

Date: 2026-08-26

## Incident

P3.5D was merged with two commercial-contract regressions that contradicted the final provider clarification and the approved DZ pricing decision:

1. Business was changed from the approved **9,900 RUB** to **10,000 RUB**.
2. Pro crypto was disabled by incorrectly applying Platega's **20,000 RUB final-charge limit** to cryptocurrency payments.

The provider had explicitly confirmed that the 20,000 RUB final-charge limit applies to fiat payment methods and that **crypto payments have no payment limit**.

The backend had not yet been redeployed to the merged P3.5D main commit when the regression was detected. Vercel had already published the incorrect public Business price, so the frontend/legal copy required immediate correction before the backend release.

## Approved commercial source of truth

### Public DZ prices

- Business: **9,900 RUB / 30 days**
- Pro: **19,990 RUB / 30 days**

### Platega payment contract

| Plan | Method | Platega method | Provider amount | Provider fee | Customer total |
| --- | --- | ---: | ---: | ---: | ---: |
| Business | SBP | 2 | 9,124.42 RUB | 8.5% | 9,900.00 RUB |
| Business | Card | 11 | 9,041.10 RUB | 9.5% | 9,900.00 RUB |
| Business | Crypto | 13 | 9,900.00 RUB | 5% payer-side | 10,395.00 RUB |
| Pro | SBP | 2 | 18,423.96 RUB | 8.5% | 19,990.00 RUB |
| Pro | Card | 11 | 18,255.71 RUB | 9.5% | 19,990.00 RUB |
| Pro | Crypto | 13 | 19,990.00 RUB | 5% payer-side | 20,989.50 RUB |

Platega confirmed:
- `paymentMethod=2` for SBP;
- `paymentMethod=11` for card acquiring;
- `paymentMethod=13` for crypto;
- 20,000 RUB final customer-charge limit for fiat flow;
- no payment limit for crypto;
- reduced provider `amount` is the correct mechanism for keeping SBP/card customer totals fixed.

## Repair

- Restored Business public/backend authority to **9,900 RUB**.
- Restored Pro crypto with **20,989.50 RUB** final customer total.
- Renamed the provider cap in code to make its fiat-only scope explicit.
- Enforced the 20,000 RUB cap only for SBP/card quotes.
- Updated public Mini App pricing and provider-neutral legal terms.
- Bumped seller tariff asset version to avoid stale Telegram/WebView cache.
- Updated the P3.5D regression gate so a future change back to 10,000 RUB or suppression of Pro crypto fails static verification.
- Advanced subscription terms snapshot to `2026-08-26-v4`.

## Database audit and verification

The live P3.5D ledger schema already supports this correct model without new DDL:
- product price is stored on `seller_subscription_orders.price_amount`;
- provider base amount is stored on `seller_payment_transactions.amount`;
- customer total is stored separately in `customer_charge_amount`;
- payment method, provider method code and fee snapshot are stored separately;
- crypto entitlement requires provider amount to equal the DZ product price and allows customer total above product price.

No 20,000 RUB limit exists in the database functions, so no schema change is required for Pro crypto.

A rollback integration verification was executed against the live schema after the repair design:
- Business 9,900 RUB + SBP provider amount 9,124.42 RUB attached and finalized through the current ledger/entitlement functions;
- Pro 19,990 RUB + crypto customer total 20,989.50 RUB attached and finalized through the current ledger/entitlement functions;
- the transaction was rolled back;
- follow-up verification found **0 persisted P3.5D.1 test transactions**.

A legacy 5-argument overload of `dz_attach_platega_transaction` still exists in live Supabase, but its EXECUTE privilege is limited to `postgres` and `service_role`. It is not used by the P3.5D application path. Removing it is a separate cleanup DDL and must be explicitly approved before execution.

## Preview verification

Vercel preview for the repair branch is READY. The preview serves:
- Business **9,900 RUB**;
- Pro **19,990 RUB**;
- tariff asset build `16.EL.6`.

## Release rule

Do not redeploy Docker DZ from main until P3.5D.1 is merged and production frontend verification shows Business 9,900 RUB. After merge, redeploy only Docker DZ / API runtime; do not redeploy the separate DZ MARKETPLACE polling runtime.

GitHub Actions remain quota-blocked and are not considered green until runners resume.
