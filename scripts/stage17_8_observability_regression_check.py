#!/usr/bin/env python3
"""Permanent regression gate for Stage 17.8 observability contracts."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOT_DIR = ROOT / "bot"
OBS_PATH = BOT_DIR / "observability.py"
READINESS_PATH = BOT_DIR / "readiness.py"
DB_CONTRACT_PATH = BOT_DIR / "dz_db_contract.py"
API_PATH = BOT_DIR / "api.py"
API_SERVER_PATH = BOT_DIR / "api_server.py"
SERVICE_PATH = BOT_DIR / "bot_service.py"
ENTRYPOINT_PATH = BOT_DIR / "dz_bot_entrypoint.py"
MARKETPLACE_PATH = BOT_DIR / "bot.py"
SELLER_PATH = BOT_DIR / "dz_seller_bot.py"
WEBHOOK_PATH = BOT_DIR / "dz_seller_webhook.py"
WEBHOOK_CORE_PATH = BOT_DIR / "dz_seller_webhook_core.py"
SMOKE_PATH = ROOT / "scripts/live_release_smoke_check.py"
WORKFLOW_PATH = ROOT / ".github/workflows/dz-regression.yml"

paths = (
    OBS_PATH,
    READINESS_PATH,
    DB_CONTRACT_PATH,
    API_PATH,
    API_SERVER_PATH,
    SERVICE_PATH,
    ENTRYPOINT_PATH,
    MARKETPLACE_PATH,
    SELLER_PATH,
    WEBHOOK_PATH,
    WEBHOOK_CORE_PATH,
    SMOKE_PATH,
    WORKFLOW_PATH,
)
violations: list[str] = []


def need(value: object, message: str) -> None:
    if not value:
        violations.append(message)


for path in paths:
    need(path.is_file(), f"required Stage 17.8 file is missing: {path.relative_to(ROOT)}")

if violations:
    print("STAGE17_8_OBSERVABILITY: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

obs = OBS_PATH.read_text(encoding="utf-8")
readiness = READINESS_PATH.read_text(encoding="utf-8")
db_contract = DB_CONTRACT_PATH.read_text(encoding="utf-8")
api = API_PATH.read_text(encoding="utf-8")
api_server = API_SERVER_PATH.read_text(encoding="utf-8")
service = SERVICE_PATH.read_text(encoding="utf-8")
entrypoint = ENTRYPOINT_PATH.read_text(encoding="utf-8")
marketplace = MARKETPLACE_PATH.read_text(encoding="utf-8")
seller = SELLER_PATH.read_text(encoding="utf-8")
webhook = WEBHOOK_PATH.read_text(encoding="utf-8")
webhook_core = WEBHOOK_CORE_PATH.read_text(encoding="utf-8")
smoke = SMOKE_PATH.read_text(encoding="utf-8")
workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

for source, path in (
    (obs, OBS_PATH),
    (readiness, READINESS_PATH),
    (db_contract, DB_CONTRACT_PATH),
    (api, API_PATH),
    (api_server, API_SERVER_PATH),
    (service, SERVICE_PATH),
    (entrypoint, ENTRYPOINT_PATH),
    (marketplace, MARKETPLACE_PATH),
    (seller, SELLER_PATH),
    (webhook, WEBHOOK_PATH),
    (webhook_core, WEBHOOK_CORE_PATH),
    (smoke, SMOKE_PATH),
):
    try:
        ast.parse(source, filename=str(path))
    except SyntaxError as error:
        violations.append(f"{path.relative_to(ROOT)} is not valid Python: {error}")

# Sentry is optional and privacy settings are hardcoded fail-closed.
for required in (
    'dsn = os.getenv("SENTRY_DSN", "").strip()',
    "if not dsn:",
    "send_default_pii=False",
    "include_local_variables=False",
    "include_source_context=False",
    'max_request_body_size="never"',
    "max_breadcrumbs=0",
    "profiles_sample_rate=0.0",
    "disabled_integrations=[LoggingIntegration]",
    "auto_enabling_integrations=False",
    "before_send=_before_send",
    "before_send_transaction=_before_send_transaction",
    'event["spans"] = []',
    'reason_code="fail_open"',
    'os.getenv("SENTRY_STARTUP_CHECK", "")',
    '"observability.startup_check"',
):
    need(required in obs, f"observability privacy/fail-open contract missing: {required!r}")

need("enable_logs" not in obs, "Sentry automatic log capture must stay disabled")
need("dict(request.headers)" not in obs and "request.headers.items()" not in obs,
     "request middleware must not serialize all request headers")
need("request.body" not in obs, "request bodies must never be read by observability")
need('REQUEST_ID_HEADER = "X-Request-ID"' in obs, "X-Request-ID contract missing")
need("contextvars.ContextVar" in obs, "request correlation must be context-local")
need("SAFE_LOG_FIELDS = frozenset" in obs, "structured log field allowlist missing")
need("install_stream_redaction()" in obs, "legacy stdout redaction is not installed")

# API middleware stays inside CORS but outside auth/validation; readiness is
# registered before aiohttp freezes the router.
need('API_VERSION = "3C.20.8"' in api, "Stage 17.8 API build marker changed")
for required in (
    "init_observability(",
    "register_api_readiness(app, supabase=supabase, api_version=API_VERSION)",
    "app.middlewares.insert(1, web.middleware(request_observability_middleware))",
    "app.middlewares.append(telegram_only_public_middleware)",
    "app.middlewares.append(product_size_validation_middleware)",
    'release=API_RELEASE',
):
    need(required in api_server, f"API observability integration missing: {required!r}")

need(
    api_server.index("init_observability(") < api_server.index("from api import"),
    "Sentry must initialize before importing the API runtime",
)
need(
    api_server.index("middlewares.insert(1") < api_server.index(
        "middlewares.append(telegram_only_public_middleware)"
    ),
    "request correlation middleware ordering regressed",
)

# Readiness uses the canonical DZ database namespace rather than a retired
# brand-specific table literal.
need(
    'RUNTIME_LEASES_TABLE = "dz_runtime_leases"' in db_contract,
    "canonical DZ runtime lease table contract missing",
)
for required in (
    "DATABASE_CHECK_TABLE = RUNTIME_LEASES_TABLE",
    "asyncio.to_thread(self._database_query)",
    "asyncio.wait_for(",
    '"READINESS_CACHE_TTL_SECONDS"',
    '"READINESS_DATABASE_TIMEOUT_SECONDS"',
    'app.router.add_get("/health/ready", health_ready)',
    'status=200 if payload["ready"] else 503',
    '"database": database',
    '"seller_webhook": seller_webhook',
    '"observability": observability_status()',
):
    need(required in readiness, f"readiness contract missing: {required!r}")

# Seller webhook state is a required readiness component only when explicitly
# enabled. Secrets remain in process memory and never enter health/log payloads.
for required in (
    'app["dz_seller_webhook_enabled"] = enabled',
    'app["dz_seller_webhook_configured"] = False',
    'app["dz_seller_webhook_status"] = "ready"',
    'app["dz_seller_webhook_status"] = "registration_retry"',
    '"seller_webhook.ready"',
):
    need(required in webhook, f"seller webhook readiness state missing: {required!r}")

need(
    "webhook_secret" not in re.sub(
        r'app\["dz_seller_webhook_secret"\]\s*=\s*webhook_secret',
        "",
        "\n".join(line for line in webhook.splitlines() if "log_event(" in line),
    ),
    "webhook secret must never be logged",
)

for required in (
    "capture_operational_event(",
    "capture_exception(",
    "request_observability_middleware",
    "flush_observability()",
):
    need(required in service, f"bot supervisor observability missing: {required!r}")

need(
    entrypoint.index("init_observability(") < entrypoint.index("import bot as bot_runtime"),
    "marketplace Sentry must initialize before importing bot runtime",
)
need(
    marketplace.index("init_observability(") < marketplace.index("from aiogram import"),
    "direct marketplace runtime must initialize Sentry before importing aiogram",
)
need("capture_exception(error, event=\"marketplace_bot.fatal\")" in marketplace,
     "direct marketplace fatal exceptions are not captured")
need(
    api_server.index("init_observability(") < api_server.index(
        "from dz_seller_webhook import"
    ),
    "API Sentry must initialize before importing seller webhook runtime",
)
need(
    "start_polling" not in seller,
    "seller runtime must remain webhook-only; standalone polling would duplicate the Telegram runtime",
)
need(
    'event="seller_webhook.registration_retry"' in webhook,
    "seller webhook registration retry observability capture missing",
)
for required in (
    'event="dz_seller.stars.checkout_install_failed"',
    'event="dz_seller.platega.checkout_install_failed"',
    'event="dz_seller.payment.selector_install_failed"',
):
    need(
        required in webhook_core,
        f"shared seller payment observability capture missing: {required!r}",
    )

requirements_in = (ROOT / "requirements.in").read_text(encoding="utf-8")
requirements_lock = (ROOT / "requirements.txt").read_text(encoding="utf-8")
need("sentry-sdk==2.68.0" in requirements_in, "sentry-sdk direct pin missing")
need("sentry-sdk==2.68.0" in requirements_lock, "sentry-sdk lock pin missing")
need("urllib3==2.7.0" in requirements_lock, "sentry-sdk transitive urllib3 pin missing")

for required in (
    'DEFAULT_BACKEND = "https://nevo-api.twc1.net"',
    'data-build="3C.34.0-release-security-gate"',
    '("backend liveness", "/health/live")',
    '("backend readiness", "/health/ready")',
    'headers.get("x-request-id") == request_id',
    'observability.get("structured_logs") is True',
):
    need(required in smoke, f"live smoke Stage 17.8 check missing: {required!r}")

need(
    "scripts/stage17_8_observability_regression_check.py" in workflow,
    "Stage 17.8 regression gate is not wired into CI",
)

# Semantic privacy tests load only the stdlib-only observability module.
sys.path.insert(0, str(BOT_DIR))
spec = importlib.util.spec_from_file_location("stage17_8_observability", OBS_PATH)
need(spec is not None and spec.loader is not None, "cannot load observability module")
if spec is not None and spec.loader is not None:
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    telegram_token = "123456789:AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    jwt = "eyJabcdefghijk.abcdefghijklmnop.abcdefghijklmnop"
    email = "owner@example.com"
    phone = "+358 40 123 4567"
    secret_key = "sb_secret_stage17_8_super_secret_value"
    raw = (
        f"Authorization: Bearer {jwt}; token={telegram_token}; "
        f"email={email}; phone={phone}; key={secret_key}"
    )
    scrubbed = module.redact_text(raw)
    for secret in (telegram_token, jwt, email, phone, secret_key):
        need(secret not in scrubbed, f"redact_text leaked secret/PII: {secret!r}")

    valid_request_id = "stage17-8-valid-request"
    need(
        module.normalize_request_id(valid_request_id) == valid_request_id,
        "valid external request ID is not preserved",
    )
    generated = module.normalize_request_id("bad\nheader")
    need(bool(re.fullmatch(r"[0-9a-f]{32}", generated)), "unsafe request ID is not replaced")

    safe_path = module.sanitize_path(
        "/orders/123e4567-e89b-42d3-a456-426614174000?token=top-secret"
    )
    need("top-secret" not in safe_path and "?" not in safe_path, "path sanitizer kept query data")
    need(":id" in safe_path, "path sanitizer kept a UUID identifier")

    record = module.build_log_record(
        "test.event",
        message=raw,
        body=raw,
        status=200,
        path="/health/live?token=secret",
    )
    serialized_record = json.dumps(record, ensure_ascii=False)
    need(raw not in serialized_record, "non-allowlisted log field reached structured stdout")
    need("token=secret" not in serialized_record, "structured path retained query data")

    event = {
        "user": {"email": email},
        "request": {
            "method": "POST",
            "url": f"https://api.example/orders?token={telegram_token}",
            "headers": {"Authorization": f"Bearer {jwt}"},
            "data": {"phone": phone},
        },
        "exception": {"values": [{"value": raw}]},
        "breadcrumbs": {"values": [{"message": raw}]},
    }
    safe_event = module._before_send(event, {})
    serialized_event = json.dumps(safe_event, ensure_ascii=False)
    for secret in (telegram_token, jwt, email, phone, secret_key):
        need(secret not in serialized_event, f"Sentry before_send leaked secret/PII: {secret!r}")
    need("headers" not in serialized_event, "Sentry request headers were retained")
    need("breadcrumbs" in safe_event and safe_event["breadcrumbs"] == {"values": []},
         "Sentry breadcrumbs are not disabled")

if violations:
    print("STAGE17_8_OBSERVABILITY: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE17_8_OBSERVABILITY_OK: optional fail-open Sentry, privacy scrubbers, "
    "structured allowlisted logs, X-Request-ID correlation, cached database and "
    "seller-webhook readiness, bot crash capture, canonical live smoke and CI "
    "contracts are enforced."
)
