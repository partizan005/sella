from pathlib import Path

root = Path(__file__).resolve().parents[1]

docker = (root / "Dockerfile").read_text(encoding="utf-8")
bot = (root / "bot" / "bot.py").read_text(encoding="utf-8")
api = (root / "bot" / "api.py").read_text(encoding="utf-8")
api_server = (
    root / "bot" / "api_server.py"
).read_text(encoding="utf-8")
entrypoint = (
    root / "bot" / "runtime_entrypoint.py"
).read_text(encoding="utf-8")

violations = []

# Docker defaults to HTTP API.
for required in (
    "ENV PORT=8080",
    "ENV NEVO_RUNTIME_ROLE=api",
    'EXPOSE 8080',
    'CMD ["python", "runtime_entrypoint.py"]',
):
    if required not in docker:
        violations.append(
            f"Dockerfile missing: {required}"
        )

if 'CMD ["python", "bot.py"]' in docker:
    violations.append(
        "Dockerfile still boots Telegram bot directly"
    )

# Runtime dispatcher supports isolated roles.
for required in (
    'os.getenv("NEVO_RUNTIME_ROLE", "api")',
    '"api": BASE_DIR / "api_server.py"',
    '"bot": BASE_DIR / "bot.py"',
    "os.execv(",
):
    if required not in entrypoint:
        violations.append(
            f"runtime_entrypoint.py missing: {required}"
        )

# API bootstrap must contain HTTP only.
for required in (
    "from api import API_VERSION, app",
    "web.run_app(",
    'host="0.0.0.0"',
    'os.getenv("PORT", "8080")',
    "[api_startup] ROLE=api",
):
    if required not in api_server:
        violations.append(
            f"api_server.py missing: {required}"
        )

for forbidden in (
    "aiogram",
    "Dispatcher",
    "start_polling",
    "TelegramConflictError",
    "delete_webhook",
):
    if forbidden in api_server:
        violations.append(
            f"api_server.py contains Telegram runtime token: "
            f"{forbidden}"
        )

# Bot bootstrap must no longer own the business HTTP server.
for forbidden in (
    "web.AppRunner",
    "web.TCPSite",
    "importlib.util",
    "_api_path",
    "api_module",
    "verify_local_http_health",
    "HTTP_BIND_OK",
    "SELF_HEALTH_OK",
    "TIMEWEB_READY",
):
    if forbidden in bot:
        violations.append(
            f"bot.py still owns API startup: {forbidden}"
        )

for required in (
    "await dp.start_polling(",
    "async def clear_webhook_safely():",
    "asyncio.create_task(check_subscriptions())",
    "asyncio.create_task(check_price_drops())",
    "asyncio.create_task(check_new_products())",
    "[bot_startup] ROLE=bot",
    "[bot_startup] TELEGRAM_POLLING_START",
):
    if required not in bot:
        violations.append(
            f"bot.py missing bot runtime token: {required}"
        )

# Existing business API remains intact.
for required in (
    "app = web.Application(",
    'app.router.add_get("/health/live", health_live)',
    'app.router.add_get("/public-catalog", public_catalog)',
    'app.router.add_post("/verify-seller", verify_seller)',
    'app.router.add_post("/superadmin-data", superadmin_data)',
):
    if required not in api:
        violations.append(
            f"api.py lost business API token: {required}"
        )

if "start_polling" in api:
    violations.append(
        "api.py unexpectedly contains Telegram polling"
    )

if violations:
    print("RUNTIME PROCESS SPLIT REGRESSION DETECTED")

    for violation in violations:
        print(f"- {violation}")

    raise SystemExit(1)

print(
    "Runtime process split check passed: "
    "Docker defaults to API-only; "
    "API bootstrap contains no Telegram polling; "
    "bot bootstrap contains no business HTTP server; "
    "role-based runtime entrypoint is ready."
)
