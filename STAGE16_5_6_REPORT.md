# Stage 16.5.6 — Seller Editor Clarity + Error UX Repair

## Changed
- Completed/cancelled orders no longer permanently lock current product size/color matrices; real non-terminal reservations remain protected.
- Historical completed orders accidentally left as `reserved` are normalized to `confirmed` without stock movement.
- Seller AI uses a minimal Gemini generation config and rejects stale unsupported model environment values.
- Gemini provider errors are mapped to stable client codes without exposing raw provider messages.
- AI errors/status are shown inside the Photo & Video section.
- Active-reservation feedback is shown inside Sizes, Colors & Stock instead of as a global top error.
- Seller grouped rows receive slightly stronger dividers and typography.

## Verified / risks
- Production Supabase migration `stage16_5_6_terminal_order_variant_guard_repair` applied successfully.
- Stale completed orders `NV-11D6DF4DD2` and `NV-BF6F61DCA1` now use `inventory_state=confirmed`; the cleanup did not move stock.
- Both reservation guard functions exclude only terminal `done/cancelled` orders and remain fail-closed for non-terminal orders.
- Clean branch Regression Gate passes through Stage 16.5.6 on final runtime/test changes.
- Vercel preview is READY and serves the contextual seller-editor runtime.
- No new tables or columns.
- No Platega/payment changes.

## Remaining live check
- Real Telegram AI generation must be retried after Timeweb deploy because provider success requires the user's authenticated seller session.
