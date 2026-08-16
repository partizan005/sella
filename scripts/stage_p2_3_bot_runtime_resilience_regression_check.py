import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"
SERVICE_PATH = ROOT / "bot/bot_service.py"

seller = SELLER_PATH.read_text(encoding="utf-8")
service = SERVICE_PATH.read_text(encoding="utf-8")
seller_tree = ast.parse(seller, filename=str(SELLER_PATH))
service_tree = ast.parse(service, filename=str(SERVICE_PATH))
violations = []


def need(value, message):
    if not value:
        violations.append(message)


def find_async(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


# P2.2 compliance must stay intact while P2.3 changes only runtime safety.
need('SELLER_BOT_BUILD = "P2.2"' in seller, "P2.2 compliance build marker changed")
need('SELLER_RUNTIME_BUILD = "P2.3"' in seller, "P2.3 runtime marker missing")
need('BANK_REVIEW_CODE = "Plaтега"' in seller, "bank review code changed")
need('Business · 9 990 ₽ · 30 дней' in seller, "Business tariff changed")
need('Pro · 19 990 ₽ · 30 дней' in seller, "Pro tariff changed")
need('Сейчас списание не выполняется' in seller, "provider checkout is no longer fail-closed")
need('send_invoice' not in seller and 'XTR' not in seller and 'Stars' not in seller, "legacy payment flow leaked into DZ Seller")

for required in (
    'SELLER_RUNTIME_LEASE_NAME = "telegram-polling-dz-seller"',
    "SELLER_RUNTIME_LEASE_TTL_SECONDS = 60",
    "SELLER_RUNTIME_LEASE_HEARTBEAT_SECONDS = 10",
    "SELLER_RUNTIME_LEASE_SAFE_WINDOW_SECONDS = 45",
    "SellerRuntimeLeaseLost",
    "SAFE_WINDOW_EXPIRED; polling must stop",
    "STOPPING_POLLING_BEFORE_LEASE_EXPIRY",
    "HEARTBEAT_RECOVERED",
):
    need(required in seller, f"seller runtime missing {required!r}")


ttl = re.search(r"SELLER_RUNTIME_LEASE_TTL_SECONDS\s*=\s*(\d+)", seller)
heartbeat = re.search(r"SELLER_RUNTIME_LEASE_HEARTBEAT_SECONDS\s*=\s*(\d+)", seller)
safe = re.search(r"SELLER_RUNTIME_LEASE_SAFE_WINDOW_SECONDS\s*=\s*(\d+)", seller)
if not (ttl and heartbeat and safe):
    violations.append("cannot parse seller lease timing constants")
else:
    ttl_value = int(ttl.group(1))
    heartbeat_value = int(heartbeat.group(1))
    safe_value = int(safe.group(1))
    need(
        heartbeat_value < safe_value < ttl_value,
        "seller lease timing must satisfy heartbeat < safe window < TTL",
    )
    need(
        safe_value + heartbeat_value < ttl_value,
        "seller safe-window detection must still stop before lease TTL",
    )

renew_fn = find_async(seller_tree, "renew_lease")
need(renew_fn is not None, "renew_lease() not found exactly once")
if renew_fn is not None:
    renew_source = ast.get_source_segment(seller, renew_fn) or ""
    need("time.monotonic()" in renew_source, "renew_lease() has no monotonic safe deadline")
    need("lease_lost.set()" in renew_source, "renew_lease() cannot stop polling on unsafe ownership")

run_fn = find_async(seller_tree, "run_lease_owned_seller")
need(run_fn is not None, "run_lease_owned_seller() not found exactly once")
if run_fn is not None:
    has_polling = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "start_polling"
        for node in ast.walk(run_fn)
    )
    need(has_polling, "lease-owned seller runtime has no Telegram polling")
    run_source = ast.get_source_segment(seller, run_fn) or ""
    need("polling_task.cancel()" in run_source, "unsafe seller polling is not cancelled")

main_fn = find_async(seller_tree, "main")
need(main_fn is not None, "seller main() not found exactly once")
if main_fn is not None:
    main_source = ast.get_source_segment(seller, main_fn) or ""
    need("await acquire_lease()" in main_source, "seller main does not reacquire distributed lease")
    need("await release_lease()" in main_source, "seller main does not release lease between retries")
    need("TelegramConflictError" in main_source, "Telegram conflict backoff missing")
    need("TelegramNetworkError" in main_source, "Telegram network backoff missing")
    need("random.uniform" in main_source, "seller retry jitter missing")

for required in (
    "RESTART_BACKOFF_SECONDS = (3, 6, 12, 24, 30)",
    "CHILD_STABLE_RESET_SECONDS = 120",
    '"failure_streaks"',
    'app.router.add_get("/health/live", health_live)',
    'app.router.add_get("/health/ready", health_ready)',
    "status=200 if payload[\"ready\"] else 503",
    "await asyncio.sleep(delay)",
):
    need(required in service, f"bot supervisor missing {required!r}")

need("await asyncio.sleep(3)" not in service, "fixed 3-second restart storm is still present")

ready_fn = find_async(service_tree, "health_ready")
need(ready_fn is not None, "health_ready() not found exactly once")

if violations:
    print("STAGE_P2_3_BOT_RUNTIME_RESILIENCE: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_3_BOT_RUNTIME_RESILIENCE_OK: seller polling fails closed before "
    "lease expiry, conflict/network retries are bounded, supervisor restarts "
    "use capped backoff, readiness is separate from liveness, and P2.2 "
    "bank-review compliance remains intact."
)
