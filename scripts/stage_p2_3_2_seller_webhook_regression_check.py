import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBHOOK_PATH = ROOT / "bot/dz_seller_webhook.py"
API_SERVER_PATH = ROOT / "bot/api_server.py"
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"

webhook = WEBHOOK_PATH.read_text(encoding="utf-8")
api_server = API_SERVER_PATH.read_text(encoding="utf-8")
seller = SELLER_PATH.read_text(encoding="utf-8")

webhook_tree = ast.parse(webhook, filename=str(WEBHOOK_PATH))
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
# API owns the single Seller webhook runtime.
# ------------------------------------------------------------

need(
    "from dz_seller_webhook import register_dz_seller_webhook" in api_server,
    "api_server does not import the seller webhook bridge",
)
need(
    "register_dz_seller_webhook(app)" in api_server,
    "api_server does not mount the seller webhook bridge",
)
need(
    api_server.index("init_observability(")
    < api_server.index("from dz_seller_webhook import"),
    "observability must initialize before seller webhook import",
)

need(
    'WEBHOOK_PATH = "/telegram/dz-seller/webhook"' in webhook,
    "canonical DZ Seller webhook path changed",
)

# ------------------------------------------------------------
# Telegram webhook security.
# ------------------------------------------------------------

for required in (
    'WEBHOOK_ENABLED_ENV = "DZ_SELLER_WEBHOOK_ENABLED"',
    'WEBHOOK_BASE_URL_ENV = "DZ_SELLER_WEBHOOK_BASE_URL"',
    'WEBHOOK_SECRET_ENV = "DZ_SELLER_WEBHOOK_SECRET"',
    'SELLER_TOKEN_ENV = "DZ_SELLER_BOT_TOKEN"',
    "secret_token=webhook_secret",
    "allowed_updates=dispatcher.resolve_used_update_types()",
    "drop_pending_updates=False",
):
    need(
        required in webhook,
        f"seller webhook security/config contract regressed: {required!r}",
    )

need(
    "TokenBasedRequestHandler" not in webhook,
    "token-based webhook URL handler is forbidden",
)
need(
    "SimpleRequestHandler" in webhook,
    "secret-verified SimpleRequestHandler is missing",
)
need("_SECRET_PATTERN" in webhook, "webhook secret validation missing")
need(
    'parsed.scheme != "https"' in webhook,
    "webhook base URL must fail closed without HTTPS",
)

resolve_config = find_sync(webhook_tree, "_resolve_webhook_config")
need(resolve_config is not None, "_resolve_webhook_config() not found exactly once")

if resolve_config is not None:
    source = ast.get_source_segment(webhook, resolve_config) or ""
    need(
        'return f"{base_url}{WEBHOOK_PATH}", secret' in source,
        "webhook URL must use fixed path",
    )
    need(
        "SELLER_TOKEN_ENV" not in source and "_seller_token" not in source,
        "bot token must not participate in webhook URL construction",
    )

# ------------------------------------------------------------
# Seller is webhook-only. Never resurrect a second poller.
# ------------------------------------------------------------

need("start_polling" not in webhook, "webhook bridge must never start polling")
need("start_polling" not in seller, "DZ Seller must remain webhook-only")
need(
    "SELLER_RUNTIME_LEASE" not in seller,
    "retired standalone Seller polling lease returned",
)
need(
    'runtime_role="telegram-seller-webhook"' in seller,
    "Seller runtime role is no longer webhook-only",
)

# ------------------------------------------------------------
# P3.6C dual-provider installation stays server-side.
# ------------------------------------------------------------

register_fn = find_sync(webhook_tree, "register_dz_seller_webhook")
need(
    register_fn is not None,
    "register_dz_seller_webhook() not found exactly once",
)

if register_fn is not None:
    source = ast.get_source_segment(webhook, register_fn) or ""

    for required in (
        "if not enabled:",
        "import dz_seller_bot as seller_runtime",
        "install_payment_checkout(seller_runtime=seller_runtime)",
        "install_payment_selector(",
        "install_stars_checkout(seller_runtime=seller_runtime)",
        "handler.register(app, path=WEBHOOK_PATH)",
        "setup_application(app, seller_runtime.dp",
        "app.on_startup.append(_clear_disabled_webhook)",
    ):
        need(required in source, f"webhook registration contract missing: {required!r}")

    # aiogram outer middleware executes in registration order:
    # Platega -> selector -> Stars.
    try:
        platega_pos = source.index("install_payment_checkout(")
        selector_pos = source.index("install_payment_selector(")
        stars_pos = source.index("install_stars_checkout(")
        need(
            platega_pos < selector_pos < stars_pos,
            "dual-provider middleware installation order regressed",
        )
    except ValueError:
        violations.append("cannot verify dual-provider middleware order")

# ------------------------------------------------------------
# Registration is retry-safe and non-blocking.
# ------------------------------------------------------------

ensure_fn = find_async(webhook_tree, "_ensure_webhook")
need(ensure_fn is not None, "_ensure_webhook() not found exactly once")

if ensure_fn is not None:
    source = ast.get_source_segment(webhook, ensure_fn) or ""
    need("while True" in source, "webhook registration retry loop missing")
    need("await bot.set_webhook(" in source, "Telegram setWebhook call missing")
    need(
        "await bot.get_webhook_info()" in source,
        "webhook registration verification missing",
    )
    need(
        "await asyncio.sleep(delay)" in source,
        "bounded registration retry backoff missing",
    )
    need(
        'event="seller_webhook.registration_retry"' in source,
        "registration failures are not captured by observability",
    )

startup_fn = find_async(webhook_tree, "_start_webhook_registration")
need(
    startup_fn is not None,
    "non-blocking webhook startup hook missing",
)

if startup_fn is not None:
    source = ast.get_source_segment(webhook, startup_fn) or ""
    need(
        "asyncio.create_task(_ensure_webhook(app))" in source,
        "setWebhook must not block API startup",
    )

# ------------------------------------------------------------
# Deploy does not delete a valid webhook; explicit disable does.
# ------------------------------------------------------------

stop_fn = find_async(webhook_tree, "_stop_webhook_registration")
need(stop_fn is not None, "webhook cleanup hook missing")

if stop_fn is not None:
    source = ast.get_source_segment(webhook, stop_fn) or ""
    need(
        "delete_webhook" not in source,
        "normal API shutdown must not delete the live webhook",
    )

clear_fn = find_async(webhook_tree, "_clear_disabled_webhook")
need(clear_fn is not None, "disabled webhook cleanup function missing")

if clear_fn is not None:
    source = ast.get_source_segment(webhook, clear_fn) or ""
    need(
        "delete_webhook(drop_pending_updates=False)" in source,
        "disabled mode must clear webhook without dropping updates",
    )

# ------------------------------------------------------------
# Payment/provider failures are observable without leaking secrets.
# ------------------------------------------------------------

for required in (
    'event="dz_seller.platega.checkout_install_failed"',
    'event="dz_seller.payment.selector_install_failed"',
    'event="dz_seller.stars.checkout_install_failed"',
):
    need(
        required in webhook,
        f"payment webhook failure capture missing: {required!r}",
    )

need(
    'app["dz_seller_platega_checkout_enabled"]' in webhook,
    "Platega readiness state missing",
)
need(
    'app["dz_seller_payment_checkout_enabled"]' in webhook,
    "Stars readiness state missing",
)

if violations:
    print("STAGE_P2_3_2_SELLER_WEBHOOK: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_3_2_SELLER_WEBHOOK_OK: DZ Seller remains a single secret-verified "
    "HTTPS webhook inside the API runtime; standalone Seller polling stays retired; "
    "registration is retry-safe; normal deploys preserve webhook state; explicit "
    "disable clears it safely; and Stars + optional Platega install server-side "
    "with observable fail-closed behavior."
)
