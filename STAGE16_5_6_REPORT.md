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
- No new tables or columns.
- Existing active-order inventory protection remains fail-closed.
- Terminal order snapshots stay in `orders.items`; only the current catalog matrix is unlocked.
- No Platega/payment changes.
