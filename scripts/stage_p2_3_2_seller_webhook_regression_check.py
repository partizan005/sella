import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBHOOK_PATH = ROOT / "bot/dz_seller_webhook.py"
WEBHOOK_CORE_PATH = ROOT / "bot/dz_seller_webhook_core.py"
FASTAPI_WEBHOOK_PATH = ROOT / "bot/fastapi_dz_seller_webhook.py"
FASTAPI_SERVER_PATH = ROOT / "bot/fastapi_server.py"
API_SERVER_PATH = ROOT / "bot/api_server.py"
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"

webhook = WEBHOOK_PATH.read_text(encoding="utf-8")
webhook_core = WEBHOOK_CORE_PATH.read_text(encoding="utf-8")
fastapi_webhook = FASTAPI_WEBHOOK_PATH.read_text(encoding="utf-8")
fastapi_server = FASTAPI_SERVER_PATH.read_text(encoding="utf-8")
api_server = API_SERVER_PATH.read_text(encoding="utf-8")
seller = SELLER_PATH.read_text(encoding="utf-8")

webhook_tree = ast.parse(webhook, filename=str(WEBHOOK_PATH))
webhook_core_tree = ast.parse(webhook_core, filename=str(WEBHOOK_CORE_PATH))
fastapi_webhook_tree = ast.parse(fastapi_webhook, filename=str(FASTAPI_WEBHOOK_PATH))
ast.parse(fastapi_server, filename=str(FASTAPI_SERVER_PATH))
ast.parse(api_server, filename=str(API_SERVER_PATH))
ast.parse(seller, filename=str(SELLER_PATH))

violations = []


def need(value, message):
    if not value:
        violations.append(message)


def find_sync(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


def find_async(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


# ------------------------------------------------------------
# Shared core owns one framework-neutral Seller webhook authority.
# ------------------------------------------------------------

for required in (
    'WEBHOOK_PATH = "/telegram/dz-seller/webhook"',
    'WEBHOOK_ENABLED_ENV = "DZ_SELLER_WEBHOOK_ENABLED"',
    'WEBHOOK_BASE_URL_ENV = "DZ_SELLER_WEBHOOK_BASE_URL"',
    'WEBHOOK_SECRET_ENV = "DZ_SELLER_WEBHOOK_SECRET"',
    'SELLER_TOKEN_ENV = "DZ_SELLER_BOT_TOKEN"',
    "_SECRET_PATTERN",
):
    need(
        required in webhook_core,
        f"shared seller webhook security/config contract regressed: {required!r}",
    )

need(
    'parsed.scheme != "https"' in webhook_core,
    "shared webhook base URL must fail closed without HTTPS",
)

resolve_config = find_sync(webhook_core_tree, "resolve_webhook_config")
need(
    resolve_config is not None,
    "shared resolve_webhook_config() not found exactly once",
)
if resolve_config is not None:
    source = ast.get_source_segment(webhook_core, resolve_config) or ""
    need(
        '_SECRET_PATTERN.fullmatch(secret)' in source,
        "shared webhook secret validation missing",
    )
    need(
        'return f"{base_url}{WEBHOOK_PATH}", secret' in source,
        "shared webhook URL must use the fixed canonical path",
    )
    need(
        "SELLER_TOKEN_ENV" not in source and "seller_token" not in source,
        "bot token must not participate in webhook URL construction",
    )

install_runtime = find_sync(webhook_core_tree, "install_seller_runtime")
need(
    install_runtime is not None,
    "shared install_seller_runtime() not found exactly once",
)
if install_runtime is not None:
    source = ast.get_source_segment(webhook_core, install_runtime) or ""
    for required in (
        "install_payment_checkout(seller_runtime=seller_runtime)",
        "install_payment_selector(",
        "install_stars_checkout(seller_runtime=seller_runtime)",
    ):
        need(required in source, f"shared payment installation contract missing: {required!r}")

    try:
        platega_pos = source.index("install_payment_checkout(")
        selector_pos = source.index("install_payment_selector(")
        stars_pos = source.index("install_stars_checkout(")
        need(
            platega_pos < selector_pos < stars_pos,
            "shared provider middleware installation order regressed",
        )
    except ValueError:
        violations.append("cannot verify shared provider middleware order")

for required in (
    'event="dz_seller.platega.checkout_install_failed"',
    'event="dz_seller.payment.selector_install_failed"',
    'event="dz_seller.stars.checkout_install_failed"',
):
    need(
        required in webhook_core,
        f"shared payment webhook failure capture missing: {required!r}",
    )

need(
    'platega_status = "selector_error"' in webhook_core,
    "provider selector failure must fail closed for Platega readiness",
)


# ------------------------------------------------------------
# aiohttp transport consumes the shared authority without duplicating it.
# ------------------------------------------------------------

need(
    "from dz_seller_webhook_core import" in webhook,
    "aiohttp Seller webhook does not consume the shared webhook core",
)
need(
    "SimpleRequestHandler" in webhook,
    "aiohttp secret-verified SimpleRequestHandler is missing",
)
need(
    "TokenBasedRequestHandler" not in webhook,
    "token-based webhook URL handler is forbidden",
)
need(
    "secret_token=webhook_secret" in webhook,
    "aiohttp webhook handler secret verification missing",
)
need(
    "handler.register(app, path=WEBHOOK_PATH)" in webhook,
    "aiohttp webhook must mount the shared canonical path",
)
need(
    "install_seller_runtime()" in webhook,
    "aiohttp webhook no longer consumes the shared Seller runtime bundle",
)
for forbidden in (
    "install_payment_checkout(",
    "install_payment_selector(",
    "install_stars_checkout(",
):
    need(
        forbidden not in webhook,
        f"aiohttp transport duplicated shared payment authority: {forbidden!r}",
    )

need("start_polling" not in webhook, "aiohttp webhook bridge must never start polling")

ensure_fn = find_async(webhook_tree, "_ensure_webhook")
need(ensure_fn is not None, "aiohttp _ensure_webhook() not found exactly once")
if ensure_fn is not None:
    source = ast.get_source_segment(webhook, ensure_fn) or ""
    need("while True" in source, "aiohttp webhook registration retry loop missing")
    need("await bot.set_webhook(" in source, "aiohttp Telegram setWebhook call missing")
    need(
        "await bot.get_webhook_info()" in source,
        "aiohttp webhook registration verification missing",
    )
    need(
        "await asyncio.sleep(delay)" in source,
        "aiohttp bounded registration retry backoff missing",
    )
    need(
        'event="seller_webhook.registration_retry"' in source,
        "aiohttp registration failures are not captured by observability",
    )

startup_fn = find_async(webhook_tree, "_start_webhook_registration")
need(startup_fn is not None, "aiohttp non-blocking webhook startup hook missing")
if startup_fn is not None:
    source = ast.get_source_segment(webhook, startup_fn) or ""
    need(
        "asyncio.create_task(_ensure_webhook(app))" in source,
        "aiohttp setWebhook must not block API startup",
    )

stop_fn = find_async(webhook_tree, "_stop_webhook_registration")
need(stop_fn is not None, "aiohttp webhook cleanup hook missing")
if stop_fn is not None:
    source = ast.get_source_segment(webhook, stop_fn) or ""
    need(
        "delete_webhook" not in source,
        "normal aiohttp shutdown must not delete the live webhook",
    )

clear_fn = find_async(webhook_tree, "_clear_disabled_webhook")
need(clear_fn is not None, "aiohttp disabled webhook cleanup function missing")
if clear_fn is not None:
    source = ast.get_source_segment(webhook, clear_fn) or ""
    need(
        "delete_webhook(drop_pending_updates=False)" in source,
        "aiohttp disabled mode must clear webhook without dropping updates",
    )

register_fn = find_sync(webhook_tree, "register_dz_seller_webhook")
need(register_fn is not None, "aiohttp register_dz_seller_webhook() not found exactly once")
if register_fn is not None:
    source = ast.get_source_segment(webhook, register_fn) or ""
    for required in (
        "if not enabled:",
        "bundle = install_seller_runtime()",
        'app["dz_seller_platega_checkout_enabled"] = bundle.platega_enabled',
        'app["dz_seller_payment_checkout_enabled"] = bundle.stars_enabled',
        "setup_application(app, seller_runtime.dp",
        "app.on_startup.append(_clear_disabled_webhook)",
    ):
        need(required in source, f"aiohttp webhook registration contract missing: {required!r}")


# ------------------------------------------------------------
# FastAPI transport consumes the same path/config/payment authority.
# ------------------------------------------------------------

need(
    "from bot.dz_seller_webhook_core import" in fastapi_webhook,
    "FastAPI Seller webhook does not consume the shared webhook core",
)
need(
    "install_seller_runtime(**loader_kwargs)" in fastapi_webhook,
    "FastAPI Seller webhook no longer consumes the shared Seller runtime bundle",
)
need(
    'request.headers.get(\n            "X-Telegram-Bot-Api-Secret-Token"' in fastapi_webhook,
    "FastAPI Telegram secret header validation missing",
)
need(
    "secrets.compare_digest(" in fastapi_webhook,
    "FastAPI webhook secret comparison must remain constant-time",
)
need(
    "FASTAPI_EXTERNAL_LIFECYCLE_INACTIVE" in fastapi_webhook,
    "FastAPI shadow webhook must fail closed before production cutover",
)
need(
    "app.add_api_route(\n        WEBHOOK_PATH," in fastapi_webhook,
    "FastAPI webhook must mount the shared canonical path",
)
need("start_polling" not in fastapi_webhook, "FastAPI Seller webhook must never start polling")
for forbidden in (
    "install_payment_checkout(",
    "install_payment_selector(",
    "install_stars_checkout(",
):
    need(
        forbidden not in fastapi_webhook,
        f"FastAPI transport duplicated shared payment authority: {forbidden!r}",
    )

need(
    "from bot.fastapi_dz_seller_webhook import register_fastapi_dz_seller_webhook" in fastapi_server,
    "canonical FastAPI server does not import the Seller webhook adapter",
)
need(
    "register_fastapi_dz_seller_webhook(" in fastapi_server,
    "canonical FastAPI server does not mount the Seller webhook adapter",
)


# ------------------------------------------------------------
# Legacy aiohttp API remains compatible during migration.
# ------------------------------------------------------------

need(
    "from dz_seller_webhook import register_dz_seller_webhook" in api_server,
    "api_server does not import the aiohttp seller webhook bridge",
)
need(
    "register_dz_seller_webhook(app)" in api_server,
    "api_server does not mount the aiohttp seller webhook bridge",
)
need(
    api_server.index("init_observability(")
    < api_server.index("from dz_seller_webhook import"),
    "observability must initialize before aiohttp seller webhook import",
)


# ------------------------------------------------------------
# Seller runtime stays webhook-only. Never resurrect a second poller.
# ------------------------------------------------------------

need("start_polling" not in seller, "DZ Seller must remain webhook-only")
need(
    "SELLER_RUNTIME_LEASE" not in seller,
    "retired standalone Seller polling lease returned",
)
need(
    'runtime_role="telegram-seller-webhook"' in seller,
    "Seller runtime role is no longer webhook-only",
)


if violations:
    print("STAGE_P2_3_2_SELLER_WEBHOOK: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_3_2_SELLER_WEBHOOK_OK: DZ Seller keeps one framework-neutral "
    "HTTPS/secret/payment authority shared by aiohttp and FastAPI transports; "
    "both transports remain webhook-only, retry-safe and fail-closed; normal "
    "shutdown preserves webhook state; explicit disable clears it safely; and "
    "Platega + Stars installation remains server-side and observable."
)
