# NEVO Stage 13.12 — Release Security Gate

## Purpose

Close the two source-level public-release blockers and remove buyer PII from persistent browser storage before the closed seller pilot.

## Changes

1. Bot order-status changes now use `nevo_transition_order_status` for one atomic order/status/inventory transaction. Manual product stock restoration was removed.
2. Telegram Stars payment persistence and seller-plan activation now use `nevo_apply_subscription_payment` in one PostgreSQL transaction with row locks and idempotent `payment_key` reuse.
3. Buyer order-history cache no longer persists buyer name, phone, or address.
4. Pending checkout recovery stores only a signature hash, never the raw checkout signature containing buyer data.
5. Legacy sensitive localStorage backups are removed and sensitive parse failures are not backed up.
6. API startup fails closed when `BOT_TOKEN` is missing.
7. Malformed Telegram initData and internal notification errors no longer expose raw exception text.
8. Strict release regression reports zero known source-level public-release blockers.

## Required deployment order

1. Apply `sql/20260805_stage13_12_release_security_gate.sql` in Supabase SQL Editor.
2. Confirm that the final verification query returns both RPC names.
3. Deploy the code package.
4. Run one cancellation concurrency smoke test and one 1-Star owner payment smoke test.
5. Begin the closed pilot only after both live checks pass.

## Security boundaries

- Browser-provided `seller_id` is never authoritative.
- Seller ownership remains checked by verified Telegram identity on the backend.
- Superadmin remains a separate protected interface.
- The SQL RPC is executable only by `service_role`.

## Rollback

The installer creates a file backup before replacing project files. The SQL migration is additive. If code rollback is needed, restore the backed-up files; the unused RPC can remain safely installed.
