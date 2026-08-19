from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


control_backend_path = "bot/control_plane.py"
control_runtime_path = "webapp/js/control-plane-runtime.js"
brand_runtime_path = "webapp/js/dz-brand-runtime.js"
seller_runtime_path = "webapp/js/seller-workspace-telegram.js"
composition_path = "webapp/js/frontend-composition.js"
composition_gate_path = "scripts/stage17_6_frontend_composition_regression_check.py"
api_path = "bot/api.py"
parent_workflow_path = ".github/workflows/stage-p2-12e-seller-trust-profile-completeness.yml"

control_backend = read(control_backend_path)
control_runtime = read(control_runtime_path)
brand_runtime = read(brand_runtime_path)
seller_runtime = read(seller_runtime_path)
composition = read(composition_path)
composition_gate = read(composition_gate_path)
api_runtime = read(api_path)
parent_workflow = read(parent_workflow_path)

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
        ".github/workflows/stage-p2-12e-seller-trust-profile-completeness.yml",
        ".github/workflows/stage-p2-13-launch-readiness-conversion.yml",
        "STAGE_P2_13_LAUNCH_READINESS_CONVERSION_REPORT.md",
        "scripts/stage_p2_13_launch_readiness_conversion_regression_check.py",
        composition_gate_path,
        control_backend_path,
        control_runtime_path,
        brand_runtime_path,
        seller_runtime_path,
        composition_path,
    }
    require(changed == expected, f"unexpected P2.13 scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.13 must not change SQL")

# Control Plane remains trusted-server authored. P2.13 adds authoring guards,
# not a browser-side workaround or a second content database.
for marker in (
    'CONTROL_PLANE_VERSION = "16.1.1"',
    'LEGACY_PUBLIC_BRAND_PATTERN = re.compile',
    'def _validate_public_brand_text',
    'def _banner_contains_legacy_public_brand',
    'brand_safe = bool(rows)',
    'Legacy public brand is forbidden',
    'Category has no products',
    'api.supabase.table("products")',
    'async def control_home_save',
    '_verify_superadmin(',
    'expected_version',
    'api.record_audit_event(',
):
    require(marker in control_backend, f"P2.13 Control Plane invariant missing: {marker}")

save_start = control_backend.index('async def control_home_save')
save_end = control_backend.index('\ndef _inspect_control_image', save_start)
save_body = control_backend[save_start:save_end]
require(
    save_body.index('_validate_public_brand_text(value, field_name)')
    < save_body.index('target_type, target_value = _validate_target('),
    "public brand validation must run before target persistence",
)
for forbidden in ('SUPABASE_SERVICE_ROLE_KEY', 'SUPABASE_SECRET_KEY', 'create_client('):
    require(forbidden not in control_runtime, f"browser Control Plane gained secret authority: {forbidden}")

# Existing dirty live content must fail closed in the candidate public endpoint,
# while the actual rows still require an authenticated Control Plane correction.
require('banners = [_public_banner_payload(row) for row in rows] if brand_safe else []' in control_backend,
        "legacy-brand public Home fail-closed boundary missing")

# Dynamic Control Plane hydration explicitly re-runs the established DZ brand
# compatibility boundary. No observer or recurring timer is introduced here.
for marker in (
    "const BUILD = '16.1.1'",
    'function refreshDzBrand()',
    "window.DZ_BRAND && typeof window.DZ_BRAND.refresh === 'function'",
    'refreshDzBrand();',
    "slide.dataset.controlTargetValue = banner.target_value || '';",
    "banner.kicker || 'DZ'",
):
    require(marker in control_runtime, f"P2.13 dynamic Home brand contract missing: {marker}")
require('new MutationObserver(' not in control_runtime, "Control Plane must not gain DOM observation")
require('setInterval(' not in control_runtime, "Control Plane must not gain polling")

# DZ brand compatibility now includes the hero content dynamically overwritten
# by the Control Plane, while internal NEVO_* identifiers remain untouched.
for marker in (
    "const BUILD = '16.DZ.1'",
    "'.hero-slide-content'",
    "'.nevo-control-banner-copy'",
    "text = text.replace(/\\bNEVO\\b/gi, 'DZ');",
    'refresh: applyBrand',
):
    require(marker in brand_runtime, f"P2.13 DZ brand boundary missing: {marker}")
require('new MutationObserver(' not in brand_runtime, "DZ brand boundary must remain observer-free")
require('setInterval(' not in brand_runtime, "DZ brand boundary must remain polling-free")

# Seller cancellation uses the existing trusted update-order-status endpoint.
# The client presents only transitions accepted by the database transition graph.
for marker in (
    "const BUILD = '16.2F.1'",
    "const CANCELLED_STATUS = '❌ Отменён';",
    'const ALLOWED_NEXT_CODES = Object.freeze({',
    "pending: Object.freeze(['assembly'])",
    "assembly: Object.freeze(['ready', 'shipped'])",
    "ready: Object.freeze(['done'])",
    "shipped: Object.freeze(['done'])",
    'function statusCode(value)',
    'function allowedStatusOptions(value)',
    'async function transitionOrderStatus(order, status, button, refresh)',
    "await post('/update-order-status'",
    'function openCancelConfirmation(order, refresh)',
    "el('strong', '', 'Отменить заказ?')",
    'allowedStatusOptions(order && order.status).forEach',
):
    require(marker in seller_runtime, f"P2.13 seller cancellation contract missing: {marker}")
require(seller_runtime.count("post('/update-order-status'") == 1,
        "seller native UI must keep one status mutation helper")
for forbidden in ('supabase.', 'createClient(', '.rpc(', 'service_role', 'sb_secret_'):
    require(forbidden not in seller_runtime, f"seller browser gained backend authority: {forbidden}")

# The trusted API already delegates status mutation to the inventory-aware RPC;
# P2.13 must reuse it rather than updating orders directly from the browser.
for marker in (
    'supabase.rpc(',
    '"nevo_transition_order_status"',
    '"p_order_id": str(order_id)',
    '"p_seller_id": str(seller_id)',
    '"p_new_status": status',
):
    require(marker in api_runtime, f"inventory-aware status authority missing: {marker}")

# Asset cache busting must match the modified runtime builds, and the permanent
# Stage17.6 composition owner must advance to those exact reviewed versions.
for marker in (
    "const DZ_BRAND_BUILD = '16.DZ.1'",
    "'./js/control-plane-runtime.js?v=16.1.1'",
    "'./js/seller-workspace-telegram.js?v=16.2F.1'",
    "'nevoSellerTelegramRuntime',\n                '16.2F.1'",
):
    require(marker in composition, f"P2.13 composition cache-bust missing: {marker}")
for marker in (
    "'control-plane-runtime.js?v=16.1.1'",
    "'seller-workspace-telegram.js?v=16.2F.1'",
    "print('STAGE17_6_FRONTEND_COMPOSITION_OK')",
):
    require(marker in composition_gate, f"Stage17.6 reviewed asset contract missing: {marker}")
require("'control-plane-runtime.js?v=16.1.0'" not in composition_gate,
        "Stage17.6 still pins the pre-P2.13 Control Plane asset")
require("'seller-workspace-telegram.js?v=16.2F.0'" not in composition_gate,
        "Stage17.6 still pins the pre-P2.13 seller native asset")

# Parent stage stays exact on its native P2.12D PR and invariant-only for
# descendants such as P2.13.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-12d-buyer-trust-product-decision" ]; then'
    in parent_workflow,
    "P2.12E native-base scope guard missing",
)
require(
    'GITHUB_BASE_REF= python scripts/stage_p2_12e_seller_trust_profile_completeness_regression_check.py'
    in parent_workflow,
    "P2.12E descendant invariant mode missing",
)

print("STAGE_P2_13_LAUNCH_READINESS_CONVERSION_OK")
