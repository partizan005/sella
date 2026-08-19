from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


backend = read("bot/seller_entitlement_origin.py")
api_server = read("bot/api_server.py")
frontend = read("webapp/js/dz-entitlement-origin.js")
composition = read("webapp/js/frontend-composition.js")
parent_workflow = read(".github/workflows/stage-p2-8b-seller-approval-handoff.yml")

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
        ".github/workflows/stage-p2-11-entitlement-origin-safety.yml",
        "STAGE_P2_11_ENTITLEMENT_ORIGIN_SAFETY_REPORT.md",
        "bot/api_server.py",
        "bot/seller_entitlement_origin.py",
        "scripts/stage_p2_11_entitlement_origin_safety_regression_check.py",
        "webapp/css/dz-entitlement-origin.css",
        "webapp/js/dz-entitlement-origin.js",
        "webapp/js/frontend-composition.js",
    }
    require(changed == expected, f"unexpected P2.11 scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.11 must not change SQL")

for forbidden in (".insert(", ".update(", ".delete(", ".upsert(", ".rpc("):
    require(forbidden not in backend, f"read-only backend gained mutation: {forbidden}")

for marker in (
    'ENTITLEMENT_ROUTE = "/control/entitlements/inspect"',
    'str(caller_telegram_id) != str(admin_chat_id)',
    'parse_and_verify_init_data(',
    '"read_only": True',
    '"origin": "PROVIDER_PAID"',
    '"origin": "TRIAL"',
    '"origin": "MANUAL_ADMIN"',
    'origin = "LEGACY_INDEFINITE"',
    'origin = "LEGACY_FAR_FUTURE"',
    'origin = "LEGACY_TIMED"',
    'origin = "LEGACY_EXPIRED"',
    'warnings.append("LEGACY_ACCESS_PRESERVE")',
    'warnings.append("EXPIRY_SOURCE_NOT_AUDITED")',
    'warnings.append("PROVIDER_HISTORY_NOT_CURRENT")',
    'warnings.append("TRIAL_HISTORY_NOT_CURRENT")',
    'warnings.append("MANUAL_HISTORY_NOT_CURRENT")',
    'FAR_FUTURE_DAYS = 3650',
    'EVIDENCE_EXPIRY_TOLERANCE_SECONDS = 60',
    'CURRENT_PROVIDER_STATUS = "applied"',
    '.eq("actor_role", "superadmin")',
    '.eq("action", "seller.change_plan")',
    '.eq("outcome", "success")',
):
    require(marker in backend, f"entitlement safety marker missing: {marker}")

require(
    'and _same_expiry(seller.get("plan_expires_at"), row.get("applied_expires_at"))'
    in backend,
    "provider evidence must prove the current seller expiry",
)
require(
    '_same_expiry(seller.get("plan_expires_at"), row.get("expires_at"))' in backend,
    "trial evidence must prove the current seller expiry",
)
require(
    'if _norm(row.get("status")) == CURRENT_PROVIDER_STATUS' in backend,
    "provider origin must require applied state",
)
require(
    'latest_manual = _latest(manual_history, "created_at")' in backend,
    "manual origin must use the latest successful manual event",
)
require(
    '_norm((latest_manual.get("metadata") or {}).get("plan")) == plan' in backend,
    "latest manual event must match the current plan",
)
require(
    'if current is None or evidence is None:\n        return False' in backend,
    "missing expiry must not become current provider/trial proof",
)
require(
    '"seller_id": seller.get("id")' not in backend,
    "sanitized API should use seller db id field directly, not seller_id authority payload",
)
for secret_field in (
    '"telegram_id"',
    '"payment_key"',
    '"invoice_payload"',
    '"telegram_payment_charge_id"',
    '"provider_payment_charge_id"',
):
    require(secret_field not in backend, f"sensitive field leaked from classifier response: {secret_field}")

require(
    "from seller_entitlement_origin import register_seller_entitlement_origin" in api_server,
    "P2.11 backend registration import missing",
)
require("register_seller_entitlement_origin(" in api_server, "P2.11 backend registration missing")
require(
    api_server.index("register_seller_trial_lifecycle(app)")
    < api_server.index("register_seller_entitlement_origin(")
    < api_server.index("register_seller_workspace(app)"),
    "P2.11 registration order changed",
)

for marker in (
    "const BUILD = 'P2.11.0'",
    "'/control/entitlements/inspect'",
    "json: { init_data: initData }",
    "MANUAL_ADMIN: 'Ручной доступ'",
    "LEGACY_INDEFINITE: 'Legacy · бессрочно'",
    "PROVIDER_HISTORY_NOT_CURRENT:",
    "TRIAL_HISTORY_NOT_CURRENT:",
    "MANUAL_HISTORY_NOT_CURRENT:",
    "Ничего не меняет и не нормализует",
):
    require(marker in frontend, f"read-only Control Plane marker missing: {marker}")

for forbidden in (
    "createClient(",
    ".from(",
    ".rpc(",
    "seller_id:",
    "telegram_id",
    "admin_id",
    "service_role",
    "sb_secret_",
    "/seller-action",
    "/control/trials/save",
    "/control/trials/grant-founding",
):
    require(forbidden not in frontend, f"P2.11 frontend gained authority/mutation: {forbidden}")

require("const DZ_ENTITLEMENT_ORIGIN_BUILD = 'P2.11.0'" in composition,
        "P2.11 composition build missing")
require("function loadDzEntitlementOrigin()" in composition,
        "P2.11 composition loader missing")
require(composition.count("loadDzEntitlementOrigin();") == 1,
        "P2.11 loader duplicated")
require(
    "'./js/dz-entitlement-origin.js?v=' + encodeURIComponent(DZ_ENTITLEMENT_ORIGIN_BUILD)"
    in composition,
    "P2.11 JS is not cache-busted",
)
require(
    "'./css/dz-entitlement-origin.css?v=' + encodeURIComponent(DZ_ENTITLEMENT_ORIGIN_BUILD)"
    in composition,
    "P2.11 CSS is not cache-busted",
)
for forbidden in ("apiFetch(", "apiJson(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# Parent Stage workflows must preserve their strict own-PR scope checks without
# rejecting descendant Stages that intentionally compose on top of them.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-10d-release-composition" ]; then' in parent_workflow,
    "P2.8B workflow lost its own-PR strict scope boundary",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_8b_seller_approval_handoff_regression_check.py"
    in parent_workflow,
    "P2.8B invariant gate is not stack-aware for descendant Stages",
)

for ddl in ("CREATE TABLE", "ALTER TABLE", "DROP TABLE", "CREATE FUNCTION"):
    require(ddl not in backend.upper(), f"P2.11 unexpectedly contains DDL: {ddl}")

print("STAGE_P2_11_ENTITLEMENT_ORIGIN_SAFETY_OK")
