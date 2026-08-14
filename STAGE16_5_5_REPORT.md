# Stage 16.5.5 — AI + Buyer Variant UX Repair

## Changed
- Safe migration of legacy Supabase product covers through the current trusted media pipeline before AI generation.
- Gemini REST authentication moved to the documented `x-goog-api-key` header; model remains `gemini-3.6-flash`.
- Seller add-product action has one glyph owner only.
- Buyer size guide gains known-scheme fit mapping against the full standard scale: usual size → actually available size for this model.
- Buyer size/color touch targets and color swatches are larger and more legible.

## Security / architecture
- No SQL/schema changes.
- Existing strict server media ownership/integrity validation remains intact.
- Legacy cover migration accepts only the configured Supabase public products bucket and re-uploads via trusted `/media/upload`.
- Custom/seller size charts are never shifted automatically; recommendations are limited to known DZ standard schemes.
- No payment or Control Plane changes.

## Verification
- Python/JavaScript syntax.
- Existing Stage 16.5 regression suite.
- Dedicated Stage 16.5.5 AI/buyer/plus regression.
