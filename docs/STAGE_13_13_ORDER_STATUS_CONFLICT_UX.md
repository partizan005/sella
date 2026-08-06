# NEVO Stage 13.13 — Order Status Conflict UX

## Purpose

Stage 13.12.2 protects the order and inventory state machine at the database boundary. A stale phone, desktop session, or old Telegram inline button can no longer reopen a cancelled or completed order.

Stage 13.13 converts that safe database rejection into normal seller-facing behavior instead of a generic technical failure.

## Changes

### API

- Maps terminal, invalid-transition, and unknown-status database rejections to HTTP `409` with code `ORDER_STATUS_CONFLICT`.
- Reloads the current order status after the rejected attempt.
- Returns `current_status`, `inventory_state`, and `reload: true` to the seller UI.
- Writes a failed audit outcome tied to the original audit request.
- Logs only a sanitized line:

  `rejected safely: order=... current_status=... requested_status=...`

- Does not expose raw PostgreSQL error text.

### Seller admin

- Shows: `Заказ уже изменён на другом устройстве`.
- Reloads the orders list immediately.
- Re-renders the actual status and valid buttons from the server.
- Does not show a false success message.

### Telegram bot buttons

- Detects the same database state-machine conflicts.
- Fetches the actual order status.
- Rebuilds the inline keyboard according to the current status.
- Shows: `Заказ уже изменён на другом устройстве. Статус обновлён.`
- Returns before buyer notification logic, so a rejected action cannot send a status message.

## Versions

- API: `3C.20.1`
- Bot: `3C.10.1`

## Production check

1. Open one order on phone and desktop.
2. Cancel it on one device.
3. Press an old status button on the other device.
4. Expected result:
   - seller sees the conflict message;
   - the order refreshes to `Отменён`;
   - only valid buttons remain;
   - stock does not change;
   - the buyer receives no second status notification.
