#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "sql" / "20260806_stage13_12_2_order_state_machine_emergency_fix.sql"

failures: list[str] = []


def require(source: str, token: str, message: str) -> None:
    if token not in source:
        failures.append(message)


def forbid(source: str, token: str, message: str) -> None:
    if token in source:
        failures.append(message)


if not MIGRATION.exists():
    print(f"Stage 13.12.2 order state machine: FAILED\n- missing {MIGRATION.relative_to(ROOT)}")
    raise SystemExit(1)

try:
    sql = MIGRATION.read_text(encoding="utf-8")
except UnicodeDecodeError as error:
    print(f"Stage 13.12.2 order state machine: FAILED\n- migration is not valid UTF-8: {error}")
    raise SystemExit(1)

normalized = sql.lower()

require(normalized, "begin;", "transaction start is missing")
require(normalized, "commit;", "transaction commit is missing")

require(
    normalized,
    "create or replace function public.nevo_order_status_code(status_value text)",
    "canonical status-code function is missing",
)
require(
    sql,
    r"U&'\043E\0442\043C\0435\043D'",
    "encoding-independent Russian cancellation detector is missing",
)
require(
    normalized,
    "public.nevo_order_status_code(status_value) = 'cancelled'",
    "cancellation helper does not use canonical cancelled status",
)
require(
    normalized,
    "in ('assembly', 'ready', 'shipped', 'done')",
    "reservation confirmation statuses are not explicit",
)

require(
    normalized,
    "create or replace function public.nevo_enforce_order_status_transition()",
    "database transition guard function is missing",
)
require(
    normalized,
    "if old_code in ('done', 'cancelled') then",
    "terminal order statuses are not protected",
)
require(
    normalized,
    "when 'pending' then new_code in ('assembly', 'cancelled')",
    "pending transition matrix is missing",
)
require(
    normalized,
    "when 'assembly' then new_code in ('ready', 'shipped', 'cancelled')",
    "assembly transition matrix is missing",
)
require(
    normalized,
    "when 'ready' then new_code in ('done', 'cancelled')",
    "ready transition matrix is missing",
)
require(
    normalized,
    "when 'shipped' then new_code in ('done', 'cancelled')",
    "shipped transition matrix is missing",
)
require(
    normalized,
    "before update of status on public.orders",
    "orders status trigger is missing",
)
require(
    normalized,
    "execute function public.nevo_enforce_order_status_transition();",
    "orders status trigger is not bound to the guard",
)

require(
    normalized,
    "revoke all on function public.nevo_enforce_order_status_transition()",
    "transition guard privileges are not restricted",
)
require(
    normalized,
    "grant execute on function public.nevo_status_is_cancelled(text) to service_role;",
    "service-role cancellation helper grant is missing",
)

for order_id in ("NV-23ECA67306", "NV-04607087F2"):
    require(sql, order_id, f"historical repair target is missing: {order_id}")

require(
    normalized,
    "on conflict (movement_key) do nothing",
    "historical stock repair is not idempotent",
)
require(
    normalized,
    "if movement_id is not null then",
    "stock is not guarded by a successful movement insert",
)
require(
    normalized,
    "inventory_state = 'released'",
    "repaired cancelled orders are not marked released",
)
require(
    normalized,
    "continue;",
    "fresh-environment replay guard is missing",
)

for mojibake in (
    "РѕС‚РјРµРЅ",
    "РћС‚РјРµРЅ",
    "\ufffd",
):
    forbid(sql, mojibake, f"mojibake remains in migration: {mojibake!r}")

if failures:
    print("Stage 13.12.2 order state machine: FAILED")
    for failure in failures:
        print(f"- {failure}")
    raise SystemExit(1)

print("Stage 13.12.2 order state machine: PASSED")
