import ast
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
bot_path = root / "bot" / "bot.py"
service_path = root / "bot" / "bot_service.py"
entrypoint_path = root / "bot" / "runtime_entrypoint.py"
sql_path = root / "sql" / "20260808_stage14_3_bot_runtime_lease.sql"

bot = bot_path.read_text(encoding="utf-8")
service = service_path.read_text(encoding="utf-8")
entrypoint = entrypoint_path.read_text(encoding="utf-8")
sql = sql_path.read_text(encoding="utf-8").lower()

bot_tree = ast.parse(bot, filename=str(bot_path))
service_tree = ast.parse(service, filename=str(service_path))
violations = []


def find_async(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


for required in (
    'BOT_RUNTIME_LEASE_NAME = "telegram-polling"',
    "BOT_RUNTIME_LEASE_TTL_SECONDS = 60",
    "BOT_RUNTIME_LEASE_HEARTBEAT_SECONDS = 10",
    "BOT_RUNTIME_LEASE_SAFE_WINDOW_SECONDS = 45",
    "nevo_claim_runtime_lease",
    "nevo_renew_runtime_lease",
    "nevo_release_runtime_lease",
    "asyncio.to_thread(",
    "STOPPING_POLLING_BEFORE_LEASE_EXPIRY",
):
    if required not in bot:
        violations.append(f"bot missing {required!r}")


ttl = re.search(r"BOT_RUNTIME_LEASE_TTL_SECONDS\s*=\s*(\d+)", bot)
heartbeat = re.search(
    r"BOT_RUNTIME_LEASE_HEARTBEAT_SECONDS\s*=\s*(\d+)",
    bot,
)
safe = re.search(
    r"BOT_RUNTIME_LEASE_SAFE_WINDOW_SECONDS\s*=\s*(\d+)",
    bot,
)

if not (ttl and heartbeat and safe):
    violations.append("cannot parse lease timing constants")
else:
    ttl_value = int(ttl.group(1))
    heartbeat_value = int(heartbeat.group(1))
    safe_value = int(safe.group(1))
    if not (heartbeat_value < safe_value < ttl_value):
        violations.append(
            "lease timing must satisfy heartbeat < safe window < TTL"
        )

main_fn = find_async(bot_tree, "main")
if main_fn is None:
    violations.append("bot main() not found exactly once")
else:
    waits = []
    runs = []

    for node in ast.walk(main_fn):
        if not isinstance(node, ast.Await):
            continue
        call = node.value
        if not isinstance(call, ast.Call):
            continue
        if not isinstance(call.func, ast.Name):
            continue

        if call.func.id == "wait_for_bot_runtime_lease":
            waits.append(node.lineno)
        elif call.func.id == "run_lease_owned_bot":
            runs.append(node.lineno)

    if len(waits) != 1:
        violations.append("main() must await lease acquisition exactly once")
    if len(runs) != 1:
        violations.append("main() must start lease-owned runtime exactly once")
    if len(waits) == 1 and len(runs) == 1 and waits[0] >= runs[0]:
        violations.append("main() starts bot runtime before lease acquisition")

run_fn = find_async(bot_tree, "run_lease_owned_bot")
if run_fn is None:
    violations.append("run_lease_owned_bot() not found exactly once")
else:
    has_polling = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "start_polling"
        for node in ast.walk(run_fn)
    )
    if not has_polling:
        violations.append("lease-owned runtime contains no polling")

has_health = False
has_child = False

for node in ast.walk(service_tree):
    if not isinstance(node, ast.Call):
        continue

    func = node.func

    if (
        isinstance(func, ast.Attribute)
        and func.attr == "add_get"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "/health/live"
    ):
        has_health = True

    if (
        isinstance(func, ast.Attribute)
        and func.attr == "create_subprocess_exec"
    ):
        has_child = True

if not has_health:
    violations.append("bot supervisor liveness endpoint missing")

if not has_child:
    violations.append("bot supervisor does not run child process")

if '"bot": BASE_DIR / "bot_service.py"' not in entrypoint:
    violations.append("runtime role=bot does not target bot_service.py")

for required in (
    "create table if not exists public.nevo_runtime_leases",
    "enable row level security",
    "security definer",
    "set row_security = off",
    "public.nevo_claim_runtime_lease",
    "public.nevo_renew_runtime_lease",
    "public.nevo_release_runtime_lease",
    "lease.lease_until <= v_now",
    "and owner_id = p_owner_id",
    "to service_role",
):
    if required not in sql:
        violations.append(f"SQL lease migration missing {required!r}")

if re.search(
    r"grant\s+.+?\s+to\s+(?:anon|authenticated)",
    sql,
    flags=re.DOTALL,
):
    violations.append("runtime lease grants client access")

if violations:
    print("BOT SINGLETON LEASE REGRESSION DETECTED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "Bot singleton lease check passed: AST confirms lease acquisition "
    "before bot runtime, polling is lease-owned, supervisor liveness exists, "
    "and SQL ownership is service-role-only."
)
