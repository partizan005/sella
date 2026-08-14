# Stage 16.5.3 — Seller Editor Dark Visual Repair

## Changed
- Fixed the canonical Seller Product Editor fill token: `--surface2` was invalid in the final DZ theme and is now resolved through `--nevo-system-surface-2` / `--surface-2`.
- Restored readable contrast for unselected size and color choices in dark theme.
- Added an explicit Telegram/iOS publication switch state cascade: OFF is gray and ON is the canonical system green in both light and dark themes.
- Forced `Удалить товар` to a compact neutral grouped row with red text only; the red-tinted CTA background is removed and `Сохранить` remains the single large primary action.
- Bumped the Stage 16.5 runtime cache build to `16.5.3` and preload the existing canonical editor stylesheet with that cache key so Telegram WebView cannot keep the stale `16.5.2` visual asset.
- Extended existing Stage 16.5 regression coverage for theme-token spelling, dark switch ON/OFF states, delete-row cascade safety, and canonical CSS preload.

## Verified
- Branch Regression Gate is SUCCESS.
- Python and JavaScript syntax checks are green.
- All existing Stage 16.1–16.5.2 regressions remain green.
- Stage 16.5.2/16.5.3 canonical editor regression is green.
- Vercel Preview is READY for the exact branch HEAD and serves runtime build `16.5.3` with the canonical CSS preload.
- No backend, Supabase schema/data/policy/function, inventory business logic, or payment code changed.

## Risks closed
- Dark-theme size/color choices can no longer fall back to a light surface because of the invalid `--surface2` token.
- The generic dark switch rule can no longer visually override the checked state.
- Old red-tinted delete-button styles cannot win the cascade inside the canonical Seller Product Editor.
- Telegram WebView receives a new cache key for the repaired canonical stylesheet.

## Remaining
- One real Telegram-side visual check after production merge is still required because iOS Telegram WebView rendering cannot be reproduced exactly by static CI.

## Next Stage
- If production screenshots confirm readable size/color choices, green ON switch, gray OFF switch, and neutral destructive delete row, close Stage 16.5.3 and continue the main roadmap rather than doing further editor styling without a demonstrated regression.
