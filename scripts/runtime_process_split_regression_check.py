import ast
from pathlib import Path

root = Path(__file__).resolve().parents[1]

docker = (root / "Dockerfile").read_text(encoding="utf-8")
api = (root / "bot" / "api.py").read_text(encoding="utf-8")
api_server = (root / "bot" / "api_server.py").read_text(encoding="utf-8")
bot = (root / "bot" / "bot.py").read_text(encoding="utf-8")
bot_service_path = root / "bot" / "bot_service.py"
bot_service = bot_service_path.read_text(encoding="utf-8")
entrypoint = (root / "bot" / "runtime_entrypoint.py").read_text(encoding="utf-8")

violations = []

for required in (
    "ENV PORT=8080",
    "ENV DZ_RUNTIME_TARGET=api",
    "EXPOSE 8080",
    'CMD ["python", "runtime_entrypoint.py"]',
):
    if required not in docker:
        violations.append(f"Dockerfile missing {required!r}")

for required in (
    'RUNTIME_TARGET_ENV = "DZ_RUNTIME_TARGET"',
    '"api": BASE_DIR / "api_server.py"',
    '"bot": BASE_DIR / "bot_service.py"',
    '"fastapi": BASE_DIR / "fastapi_runtime_entrypoint.py"',
    "os.execv(",
):
    if required not in entrypoint:
        violations.append(f"runtime_entrypoint missing {required!r}")

if "NEVO_RUNTIME_ROLE" in docker or "NEVO_RUNTIME_ROLE" in entrypoint:
    violations.append("legacy runtime selector namespace returned")

if "start_polling" in api_server:
    violations.append("API bootstrap contains polling")

if "start_polling" in api:
    violations.append("business API unexpectedly contains polling")

if "web.AppRunner" in bot or "web.TCPSite" in bot:
    violations.append("bot.py still owns business HTTP server")

tree = ast.parse(bot_service, filename=str(bot_service_path))
has_health = False
has_child = False

for node in ast.walk(tree):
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
    violations.append("bot supervisor /health/live route missing")

if not has_child:
    violations.append("bot supervisor child-process isolation missing")

for required in (
    'app.router.add_get("/health/live", health_live)',
    'app.router.add_get("/public-catalog", public_catalog)',
    'app.router.add_post("/verify-seller", verify_seller)',
    'app.router.add_post("/superadmin-data", superadmin_data)',
):
    if required not in api:
        violations.append(f"business API lost {required!r}")

if violations:
    print("RUNTIME PROCESS SPLIT REGRESSION DETECTED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "Runtime process split check passed: Docker defaults to legacy API; "
    "FastAPI is an explicit isolated runtime target; Telegram polling stays isolated."
)
