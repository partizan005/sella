from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


handoff = read("bot/seller_approval_handoff.py")
api_server = read("bot/api_server.py")
first_launch = read("webapp/js/dz-first-seller-launch.js")
composition = read("webapp/js/frontend-composition.js")

# Scope is deliberately stacked on the verified P2.10D candidate. When CI
# provides GITHUB_BASE_REF, reject unrelated files in this Stage.
base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref:
    changed = {
        line.strip()
        for line in subprocess.check_output(
            ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"],
            cwd=ROOT,
            text=True,
        ).splitlines()
        if line.strip()
    }
    expected = {
        ".github/workflows/stage-p2-8b-seller-approval-handoff.yml",
        "STAGE_P2_8B_SELLER_APPROVAL_HANDOFF_REPORT.md",
        "bot/api_server.py",
        "bot/seller_approval_handoff.py",
        "scripts/stage_p2_8b_seller_approval_handoff_regression_check.py",
        "webapp/js/dz-first-seller-launch.js",
        "webapp/js/frontend-composition.js",
    }
    require(changed == expected, f"unexpected P2.8B scope: {sorted(changed)}")

# Backend notification interception: existing moderation remains canonical.
for marker in (
    'NOTIFY_PATH = "/notify-seller"',
    'str(data.get("type") or "").strip().lower() != "approved"',
    'str(caller_telegram_id) != str(admin_chat_id)',
    'seller.get("active") is not True',
    '.eq("telegram_id", target_telegram_id)',
    '.eq("seller_id", seller.get("id"))',
    'return await handler(request)',
    '"text": "Добавить первый товар"',
    '"web_app": {"url": FIRST_PRODUCT_URL}',
):
    require(marker in handoff, f"approval handoff marker missing: {marker}")

require(
    'FIRST_PRODUCT_URL = "https://sella-chi.vercel.app/admin.html?action=first-product"'
    in handoff,
    "first-product URL changed",
)
require("seller_id=" not in handoff and "telegram_id=" not in handoff.split("FIRST_PRODUCT_URL", 1)[1].split("\n", 1)[0],
        "navigation URL must not carry seller authority")
for forbidden in (".insert(", ".update(", ".delete(", ".upsert(", ".rpc("):
    require(forbidden not in handoff, f"approval notification gained DB mutation: {forbidden}")
require("service_role" not in handoff and "sb_secret_" not in handoff,
        "approval handoff must not embed privileged credentials")
require("chat_id" not in " ".join(
    line for line in handoff.splitlines() if "print(" in line or "error_type=" in line
), "approval logs must not expose Telegram IDs")

# API bootstrap installs the notification boundary, but seller-action remains
# untouched and no second moderation endpoint is registered.
require(
    "from seller_approval_handoff import install as install_seller_approval_handoff"
    in api_server,
    "P2.8B installer import missing",
)
require("install_seller_approval_handoff(" in api_server, "P2.8B installer missing")
require(
    api_server.index("install_audit_integrity(app, api_module=api_runtime)")
    < api_server.index("install_seller_approval_handoff(")
    < api_server.index("register_control_plane(app)"),
    "P2.8B bootstrap order changed",
)
require('"/seller-action"' not in handoff, "handoff module must not create moderation authority")

# Browser intent is navigation-only and waits for the authenticated seller state.
for marker in (
    "const BUILD = 'P2.8B.0'",
    "const FIRST_PRODUCT_ACTION = 'first-product'",
    "url.searchParams.get('action') === FIRST_PRODUCT_ACTION",
    "sellerIsActive()",
    "currentProducts().length === 0",
    "window.openProductForm()",
    "window.history.replaceState",
):
    require(marker in first_launch, f"first-product browser marker missing: {marker}")
for forbidden in (
    "seller_id",
    "admin_id",
    "telegram_id",
    "fetch(",
    "apiFetch(",
    "apiJson(",
    "createClient(",
    ".from(",
    ".rpc(",
    "service_role",
    "sb_secret_",
):
    require(forbidden not in first_launch, f"navigation intent gained authority: {forbidden}")

# Preserve P2.8A lineage while cache-busting only the upgraded JS runtime.
require("const DZ_FIRST_SELLER_LAUNCH_BUILD = 'P2.8A.0'" in composition,
        "P2.8A composition lineage marker missing")
require("const DZ_SELLER_APPROVAL_HANDOFF_BUILD = 'P2.8B.0'" in composition,
        "P2.8B composition marker missing")
require(
    "'./js/dz-first-seller-launch.js?v=' + encodeURIComponent(DZ_SELLER_APPROVAL_HANDOFF_BUILD)"
    in composition,
    "P2.8B first-launch runtime is not cache-busted",
)
require(composition.count("loadDzFirstSellerLaunch();") == 1,
        "first seller launch loader duplicated")
for forbidden in ("apiFetch(", "apiJson(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# No schema/DDL belongs to this Stage.
require("CREATE TABLE" not in handoff.upper() and "ALTER TABLE" not in handoff.upper(),
        "P2.8B must not introduce schema changes")

print("STAGE_P2_8B_SELLER_APPROVAL_HANDOFF_OK")
