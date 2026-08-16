import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE_PATH = ROOT / "bot/bot_service.py"
MARKETPLACE_PATH = ROOT / "bot/bot.py"
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"

service = SERVICE_PATH.read_text(encoding="utf-8")
marketplace = MARKETPLACE_PATH.read_text(encoding="utf-8")
seller = SELLER_PATH.read_text(encoding="utf-8")
service_tree = ast.parse(service, filename=str(SERVICE_PATH))
marketplace_tree = ast.parse(marketplace, filename=str(MARKETPLACE_PATH))
seller_tree = ast.parse(seller, filename=str(SELLER_PATH))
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


def find_sync(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


# One Timeweb runtime must select exactly one Telegram bot target.
need('BOT_TARGET_ENV = "NEVO_BOT_TARGET"' in service, "explicit bot target environment variable is missing")
need('"marketplace": BASE_DIR / "dz_bot_entrypoint.py"' in service, "marketplace target missing")
need('"seller": BASE_DIR / "dz_seller_bot.py"' in service, "seller target missing")
need('"marketplace": "BOT_TOKEN"' in service, "marketplace token requirement missing")
need('"seller": "DZ_SELLER_BOT_TOKEN"' in service, "seller token requirement missing")
need('multi-bot runtime is disabled' in service, "missing fail-closed multi-bot configuration error")
need('seller_bot_enabled' not in service, "seller token must not implicitly enable a second child")
need('"both"' not in service, "combined marketplace+seller target must not exist")

resolve_fn = find_sync(service_tree, "resolve_bot_target")
need(resolve_fn is not None, "resolve_bot_target() not found exactly once")
if resolve_fn is not None:
    source = ast.get_source_segment(service, resolve_fn) or ""
    need('os.getenv(BOT_TARGET_ENV, "")' in source, "bot target must not have a permissive default")
    need('target not in BOT_TARGETS' in source, "invalid/missing bot target must fail closed")

validate_fn = find_sync(service_tree, "validate_target_environment")
need(validate_fn is not None, "validate_target_environment() not found exactly once")
if validate_fn is not None:
    source = ast.get_source_segment(service, validate_fn) or ""
    need("TARGET_TOKEN_ENVS[target]" in source, "selected target token contract is not enforced")
    need("raise RuntimeError" in source, "missing target token must fail closed")

supervisor_fn = find_async(service_tree, "supervisor_context")
need(supervisor_fn is not None, "supervisor_context() not found exactly once")
if supervisor_fn is not None:
    source = ast.get_source_segment(service, supervisor_fn) or ""
    create_task_calls = [
        node
        for node in ast.walk(supervisor_fn)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "create_task"
    ]
    need(len(create_task_calls) == 1, "supervisor must create exactly one child supervision task")
    need('target = app["bot_target"]' in source, "supervisor must use the app-selected target")
    need('supervise_bot(target, BOT_TARGETS[target])' in source, "supervisor must launch only the selected target")
    need('for name' not in source and 'for target' not in source, "supervisor must not iterate over multiple bot targets")

create_app_fn = find_sync(service_tree, "create_app")
need(create_app_fn is not None, "create_app() not found exactly once")
if create_app_fn is not None:
    source = ast.get_source_segment(service, create_app_fn) or ""
    need("target = resolve_bot_target()" in source, "app must resolve an explicit target before startup")
    need("validate_target_environment(target)" in source, "app must validate target secrets before startup")
    need('app["bot_target"] = target' in source, "health/supervisor must share one immutable selected target")

health_fn = find_sync(service_tree, "_health_payload")
need(health_fn is not None, "_health_payload() not found exactly once")
if health_fn is not None:
    source = ast.get_source_segment(service, health_fn) or ""
    need('"target": target' in source, "health payload must identify selected runtime target")
    need('"ready": target_alive' in source, "readiness must depend only on the selected child")

# Existing P2.3 supervisor safety stays intact.
for required in (
    "RESTART_BACKOFF_SECONDS = (3, 6, 12, 24, 30)",
    "CHILD_STABLE_RESET_SECONDS = 120",
    'app.router.add_get("/health/live", health_live)',
    'app.router.add_get("/health/ready", health_ready)',
    'status=200 if payload["ready"] else 503',
    "await asyncio.sleep(delay)",
):
    need(required in service, f"P2.3 supervisor safety regressed: {required!r}")

# Marketplace must acquire its distributed lease before polling.
marketplace_main = find_async(marketplace_tree, "main")
need(marketplace_main is not None, "marketplace main() not found exactly once")
if marketplace_main is not None:
    source = ast.get_source_segment(marketplace, marketplace_main) or ""
    need("await wait_for_bot_runtime_lease()" in source, "marketplace does not wait for its runtime lease")
    need("await run_lease_owned_bot()" in source, "marketplace lease-owned runtime missing")
    need(
        source.index("await wait_for_bot_runtime_lease()") < source.index("await run_lease_owned_bot()"),
        "marketplace can enter polling runtime before lease acquisition",
    )

marketplace_run = find_async(marketplace_tree, "run_lease_owned_bot")
need(marketplace_run is not None, "marketplace run_lease_owned_bot() not found exactly once")
if marketplace_run is not None:
    source = ast.get_source_segment(marketplace, marketplace_run) or ""
    need("dp.start_polling" in source, "marketplace polling call missing")
    need("STOPPING_POLLING_BEFORE_LEASE_EXPIRY" in source, "marketplace fail-closed lease stop regressed")

# Seller must acquire its independent distributed lease before polling.
seller_main = find_async(seller_tree, "main")
need(seller_main is not None, "seller main() not found exactly once")
if seller_main is not None:
    source = ast.get_source_segment(seller, seller_main) or ""
    need("await acquire_lease()" in source, "seller does not wait for its runtime lease")
    need("await run_lease_owned_seller()" in source, "seller lease-owned runtime missing")
    need(
        source.index("await acquire_lease()") < source.index("await run_lease_owned_seller()"),
        "seller can enter polling runtime before lease acquisition",
    )

seller_run = find_async(seller_tree, "run_lease_owned_seller")
need(seller_run is not None, "seller run_lease_owned_seller() not found exactly once")
if seller_run is not None:
    source = ast.get_source_segment(seller, seller_run) or ""
    need("dp.start_polling" in source, "seller polling call missing")
    need("STOPPING_POLLING_BEFORE_LEASE_EXPIRY" in source, "seller fail-closed lease stop regressed")

need('BOT_RUNTIME_LEASE_NAME = "telegram-polling"' in marketplace, "marketplace lease name changed")
need('SELLER_RUNTIME_LEASE_NAME = "telegram-polling-dz-seller"' in seller, "seller lease name changed")

# Guard against accidental future reintroduction of token-driven dual startup.
need(
    len(re.findall(r"supervise_bot\(", service)) == 2,
    "unexpected supervise_bot call count; review for multi-child startup",
)

if violations:
    print("STAGE_P2_3_1_RUNTIME_ISOLATION: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_3_1_RUNTIME_ISOLATION_OK: NEVO_BOT_TARGET is mandatory, one "
    "supervisor launches exactly one marketplace or seller child, target-specific "
    "tokens fail closed, readiness follows only that child, and both Telegram "
    "pollers retain independent lease-before-polling safety."
)
