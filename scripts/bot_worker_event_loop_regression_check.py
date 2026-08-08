from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot" / "bot.py"

TARGETS = {
    "check_new_products": 86400,
    "check_price_drops": 3600,
    "check_subscriptions": 3600,
}


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = call_name(node.value)
        return f"{left}.{node.attr}" if left else node.attr
    return ""


def parent_map(node):
    result = {}
    for parent in ast.walk(node):
        for child in ast.iter_child_nodes(parent):
            result[child] = parent
    return result


def has_to_thread_ancestor(node, parents, stop_node):
    current = parents.get(node)
    while current is not None and current is not stop_node:
        if isinstance(current, ast.Call) and call_name(current.func) in ("asyncio.to_thread", "to_thread"):
            return True
        current = parents.get(current)
    return False


source = BOT.read_text(encoding="utf-8")
tree = ast.parse(source, filename=str(BOT))

functions = {
    node.name: node
    for node in ast.walk(tree)
    if isinstance(node, ast.AsyncFunctionDef)
}

missing = sorted(set(TARGETS) - set(functions))
if missing:
    raise SystemExit(f"FAIL missing worker functions: {missing}")

for name, sleep_seconds in TARGETS.items():
    fn = functions[name]
    parents = parent_map(fn)

    execute_calls = [
        node
        for node in ast.walk(fn)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "execute"
    ]

    if not execute_calls:
        raise SystemExit(f"FAIL {name}: no Supabase .execute() calls found")

    unwrapped = [
        node.lineno
        for node in execute_calls
        if not has_to_thread_ancestor(node, parents, fn)
    ]

    if unwrapped:
        raise SystemExit(
            f"FAIL {name}: blocking .execute() remains on event loop at lines {unwrapped}"
        )

    sleep_values = []
    for node in ast.walk(fn):
        if (
            isinstance(node, ast.Call)
            and call_name(node.func) in ("asyncio.sleep", "sleep")
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, (int, float))
        ):
            sleep_values.append(node.args[0].value)

    if sleep_seconds not in sleep_values:
        raise SystemExit(
            f"FAIL {name}: expected asyncio.sleep({sleep_seconds}) unchanged; "
            f"found {sleep_values}"
        )

run_owned = functions.get("run_lease_owned_bot")
if run_owned is None:
    raise SystemExit("FAIL run_lease_owned_bot missing")

scheduled = set()
polling_seen = False

for node in ast.walk(run_owned):
    if not isinstance(node, ast.Call):
        continue

    if call_name(node.func) in ("asyncio.create_task", "create_task") and node.args:
        inner = node.args[0]
        if isinstance(inner, ast.Call):
            scheduled.add(call_name(inner.func).split(".")[-1])

    if call_name(node.func).endswith("start_polling"):
        polling_seen = True

missing_scheduled = sorted(set(TARGETS) - scheduled)
if missing_scheduled:
    raise SystemExit(
        f"FAIL worker scheduling changed; missing create_task for {missing_scheduled}"
    )

if not polling_seen:
    raise SystemExit("FAIL Telegram polling no longer present in lease-owned runtime")

print("BOT_WORKER_EVENT_LOOP_REGRESSION=PASS")
for name in TARGETS:
    fn = functions[name]
    parents = parent_map(fn)
    execute_calls = [
        node
        for node in ast.walk(fn)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "execute"
    ]
    print(
        f"{name}: execute_calls={len(execute_calls)} "
        f"all_offloaded=YES interval={TARGETS[name]}"
    )

print("WORKER_SCHEDULING_UNCHANGED=YES")
print("POLLING_REMAINS_LEASE_OWNED=YES")
