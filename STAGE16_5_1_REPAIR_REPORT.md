# Stage 16.5.1 — Product Editor Regression Repair

## Changed
- Reworked Seller Product Editor surfaces toward the canonical Telegram-native hierarchy.
- Increased form control and description editor height.
- Added common color chips plus custom color name/color picker support.
- Replaced seller-entered size measurements with automatic DZ standard size guides for common clothing/shoe sizes.
- Kept `size_behavior` separate from garment `fit`.
- Fixed stale legacy inventory context leaking into Add Product.
- Legacy inventory now explains old per-size counts and requires explicit `Распределить по цветам` before exact-SKU rebuilding.
- Legacy color changes no longer emit the canonical rebuild event before explicit migration preparation.
- Per-size legacy totals fail closed instead of allowing confirmation of a mismatched allocation.
- Seller order notification buttons deep-link to the canonical Seller Workspace orders view.
- Gemini description generation uses configurable `GEMINI_MODEL` with a current default and safe provider diagnostics instead of opaque `AI service error`.
- Stage 16.5 assets are cache-busted to 16.5.1.

## Verified
- Full GitHub Regression Gate, including Stage 16.5 and focused Stage 16.5.1 checks.
- Vercel Preview READY for final branch state.
- No Supabase/DDL/data writes performed during this repair.

## Risks closed
- Add Product cannot inherit a previous product's legacy stock warning.
- Legacy inventory cannot be silently rebuilt merely by changing colors.
- Unknown legacy stock is never auto-distributed across colors.
- Seller order CTA no longer intentionally targets legacy `admin.html?tab=orders`.
- AI provider failures now retain safe diagnostics for backend investigation.

## Remaining
- Product 43 exact stock was already altered by the prior faulty migration flow. Historical color allocation cannot be reconstructed safely from current data, so it must not be guessed by SQL.
- Product 46 remains legacy `needs_setup` and can be migrated after the repaired UI is live using real seller stock counts.
- Live Timeweb AI and bot deep-link behavior must be verified after backend deployment.
