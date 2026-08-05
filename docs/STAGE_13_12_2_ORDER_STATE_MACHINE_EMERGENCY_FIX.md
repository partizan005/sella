# NEVO Stage 13.12.2 — Order State Machine Emergency Fix

## Purpose

Persist the verified production fix for cancelled-order inventory restoration and terminal order statuses.

## Root cause

The historical `nevo_status_is_cancelled(text)` migration stored the Russian cancellation fragment as mojibake. As a result, `❌ Отменён` was interpreted as a reservation-confirming status:

- cancelled orders were moved to `inventory_state = confirmed`;
- no `release` inventory movement was created;
- stock decreased once per cancelled test order.

## Production evidence

The issue was reproduced with the same seller account on Telegram Desktop and a phone.

The production database showed:

- `NV-23ECA67306`: one reserve, zero releases, cancelled, net inventory delta `-1`;
- `NV-04607087F2`: one reserve, zero releases, cancelled, net inventory delta `-1`;
- `NV-FFC506B3A4`: completed order, one legitimate reserve, net inventory delta `-1`.

The hotfix restored exactly two units for the two cancelled orders. The completed order remained consumed.

## Migration

`sql/20260806_stage13_12_2_order_state_machine_emergency_fix.sql`

The migration:

1. normalizes order statuses through `nevo_order_status_code(text)`;
2. detects Russian statuses with PostgreSQL Unicode escapes;
3. marks `cancelled` and `done` as terminal;
4. permits only the defined forward transition matrix;
5. installs a `BEFORE UPDATE OF status` database trigger;
6. restricts helper execution to `service_role`;
7. conditionally and idempotently repairs the two historical cancelled orders;
8. remains replay-safe when historical rows are absent in a fresh environment.

## Verified behavior

The live test passed:

- cancellation restores inventory exactly once;
- repeated cancellation does not add stock again;
- a cancelled order cannot return to assembly, shipped, or completed;
- a completed order cannot be changed;
- actions from a stale second device are rejected;
- Telegram notifications continue to work;
- no new `TelegramConflictError` appears after bot-token rotation.

## Regression check

Run:

```powershell
python scripts/order_state_machine_regression_check.py
```

Expected:

```text
Stage 13.12.2 order state machine: PASSED
```

## Payment scope

Telegram Stars payment smoke testing is deferred because a practical test payment is currently unavailable. This does not block a closed pilot where subscription charging is disabled or plans are activated manually.
