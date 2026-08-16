import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBHOOK_PATH = ROOT / "bot/dz_seller_webhook.py"
API_SERVER_PATH = ROOT / "bot/api_server.py"
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"
RUNTIME_PATH = ROOT / "bot/runtime_entrypoint.py"

webhook = WEBHOOK_PATH.read_text(encoding="utf-8")
api_server = API_SERVER_PATH.read_text(encoding="utf-8")
seller = SELLER_PATH.read_text(encoding="utf-8")
runtime = RUNTIME_PATH.read_text(encoding="utf-8")
webhook_tree = ast.parse(webhook, filename=str(WEBHOOK_PATH))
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


# The API owns the webhook route; no third always-on seller runtime is required.
need(
    "from dz_seller_webhook import register_dz_seller_webhook" in api_server,
    "api_server does not import the seller webhook bridge",
)
need(
    "register_dz_seller_webhook(app)" in api_server,
    "api_server does not mount the seller webhook bridge before router freeze",
)
need(
    'WEBHOOK_PATH = "/telegram/dz-seller/webhook"' in webhook,
    "canonical DZ Seller webhook path changed or is missing",
)

# Explicit opt-in and secrets are mandatory; token must never be embedded in URL.
for required in (
    'WEBHOOK_ENABLED_ENV = "DZ_SELLER_WEBHOOK_ENABLED"',
    'WEBHOOK_BASE_URL_ENV = "DZ_SELLER_WEBHOOK_BASE_URL"',
    'WEBHOOK_SECRET_ENV = "DZ_SELLER_WEBHOOK_SECRET"',
    'SELLER_TOKEN_ENV = "DZ_SELLER_BOT_TOKEN"',
    "secret_token=webhook_secret",
    "allowed_updates=dispatcher.resolve_used_update_types()",
    "drop_pending_updates=False",
):
    need(required in webhook, f"seller webhook security/config contract regressed: {required!r}")

need("TokenBasedRequestHandler" not in webhook, "token-based webhook URL handler is forbidden")
need("SimpleRequestHandler" in webhook, "single-bot secret-verified webhook handler is missing")
need("_SECRET_PATTERN" in webhook, "webhook secret format validation is missing")
need('parsed.scheme != "https"' in webhook, "webhook base URL must fail closed without HTTPS")

resolve_config_fn = find_sync(webhook_tree, "_resolve_webhook_config")
need(resolve_config_fn is not None, "_resolve_webhook_config() not found exactly once")
if resolve_config_fn is not None:
    source = ast.get_source_segment(webhook, resolve_config_fn) or ""
    need(
        'return f"{base_url}{WEBHOOK_PATH}", secret' in source,
        "webhook URL must be built only from base URL and fixed path",
    )
    need(
        "SELLER_TOKEN_ENV" not in source and "_seller_token" not in source,
        "seller token must not participate in webhook URL construction",
    )

# Webhook mode must never start a polling loop or acquire the seller polling lease.
need("start_polling" not in webhook, "webhook bridge must not start Telegram polling")
need("acquire_lease(" not in webhook, "webhook bridge must not acquire the seller polling lease")
need("renew_lease(" not in webhook, "webhook bridge must not renew the seller polling lease")
need("SELLER_RUNTIME_LEASE_NAME" not in webhook, "webhook bridge must not depend on polling lease state")

# Existing seller handlers stay reusable; polling main remains a rollback path only.
need('@dp.message(Command("start"))' in seller, "seller /start handler regressed")
need("dp.start_polling" in seller, "isolated seller polling rollback path unexpectedly disappeared")
need('if __name__ == "__main__":' in seller, "seller polling runtime is no longer import-safe")

register_fn = find_sync(webhook_tree, "register_dz_seller_webhook")
need(register_fn is not None, "register_dz_seller_webhook() not found exactly once")
if register_fn is not None:
    source = ast.get_source_segment(webhook, register_fn) or ""
    need("if not _enabled()" in source, "webhook mode must be explicit opt-in")
    need("import dz_seller_bot as seller_runtime" in source, "seller handlers must be imported lazily")
    need("handler.register(app, path=WEBHOOK_PATH)" in source, "webhook route is not registered on API app")
    need("setup_application(app, seller_runtime.dp" in source, "aiogram dispatcher lifecycle is not mounted")
    need("app.on_startup.append(_clear_disabled_webhook)" in source, "disabled/invalid mode must clean stale Telegram webhook state")

ensure_fn = find_async(webhook_tree, "_ensure_webhook")
need(ensure_fn is not None, "_ensure_webhook() not found exactly once")
if ensure_fn is not None:
    source = ast.get_source_segment(webhook, ensure_fn) or ""
    need("while True" in source, "webhook registration must retry after temporary Telegram outages")
    need("await bot.set_webhook(" in source, "Telegram setWebhook call missing")
    need("await bot.get_webhook_info()" in source, "webhook registration must verify Telegram state")
    need("await asyncio.sleep(delay)" in source, "bounded registration retry backoff missing")

startup_fn = find_async(webhook_tree, "_start_webhook_registration")
need(startup_fn is not None, "non-blocking webhook startup hook missing")
if startup_fn is not None:
    source = ast.get_source_segment(webhook, startup_fn) or ""
    need("asyncio.create_task(_ensure_webhook(app))" in source, "setWebhook must not block core API startup")

# Do not clear a live webhook on normal shutdown/redeploy; Telegram can retry while API returns.
stop_fn = find_async(webhook_tree, "_stop_webhook_registration")
need(stop_fn is not None, "webhook cleanup hook missing")
if stop_fn is not None:
    source = ast.get_source_segment(webhook, stop_fn) or ""
    need("delete_webhook" not in source, "normal API shutdown must not delete the live webhook")

# Explicit disable must clear Telegram state so getUpdates can be used for rollback.
clear_fn = find_async(webhook_tree, "_clear_disabled_webhook")
need(clear_fn is not None, "disabled webhook cleanup function missing")
if clear_fn is not None:
    source = ast.get_source_segment(webhook, clear_fn) or ""
    need("delete_webhook(drop_pending_updates=False)" in source, "disabled mode must clear Telegram webhook without dropping updates")

# Docker DZ stays in API role; seller token presence cannot invoke bot_service by itself.
need('"api": BASE_DIR / "api_server.py"' in runtime, "API runtime target regressed")
need('"bot": BASE_DIR / "bot_service.py"' in runtime, "bot runtime target regressed")
need("DZ_SELLER_BOT_TOKEN" not in runtime, "runtime role must not be selected by seller token presence")

if violations:
    print("STAGE_P2_3_2_SELLER_WEBHOOK: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_3_2_SELLER_WEBHOOK_OK: DZ Seller is mounted as a secret-verified "
    "HTTPS webhook on the existing API runtime, registration is non-blocking and "
    "retry-safe, normal API deploys keep Telegram webhook state, explicit disable "
    "clears it for polling rollback, and Marketplace polling isolation is untouched."
)
