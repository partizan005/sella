from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


control_runtime_path = "webapp/js/control-plane-runtime.js"
parent_workflow_path = ".github/workflows/stage-p2-13-launch-readiness-conversion.yml"
workflow_path = ".github/workflows/stage-p2-13a-home-launch-content-finalization.yml"
report_path = "STAGE_P2_13A_HOME_LAUNCH_CONTENT_FINALIZATION_REPORT.md"
script_path = "scripts/stage_p2_13a_home_launch_content_finalization_regression_check.py"

control_runtime = read(control_runtime_path)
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
        control_runtime_path,
        parent_workflow_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.13A scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.13A must not change SQL")

# P2.13A keeps Home content ownership inside the existing Control Plane runtime.
for marker in (
    "const BUILD = '16.1.1'",
    "const LAUNCH_FALLBACK_SHOES_IMAGE = 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2';",
    'function applyLaunchSafeFallback(slides)',
    "kicker.textContent = 'DZ · Обувь';",
    "title.textContent = 'Пара, которая собирает образ';",
    "subtitle.textContent = 'Кроссовки, туфли и пары на каждый день';",
    "slide.dataset.launchFallback = 'shoes';",
    "slide.dataset.controlTarget = 'category';",
    "slide.dataset.controlTargetValue = 'shoes';",
    "window.openCategory('shoes');",
    'applyLaunchSafeFallback(slides);',
):
    require(marker in control_runtime, f"P2.13A Home fallback invariant missing: {marker}")

# The launch-safe fallback must be installed before the live Control Plane fetch,
# so a failed/fail-closed /public/home response never leaves the empty beauty hero active.
hydrate_start = control_runtime.index('async function hydrateBuyerHome()')
hydrate_end = control_runtime.index('\n    function addStylesheetOnce()', hydrate_start)
hydrate_body = control_runtime[hydrate_start:hydrate_end]
require(
    hydrate_body.index('applyLaunchSafeFallback(slides);')
    < hydrate_body.index("window.apiJson('/public/home'"),
    'launch-safe fallback must be applied before /public/home',
)

# P2.13A does not create a second content authority or browser data path.
for forbidden in (
    'window.supabase',
    'createClient(',
    'SUPABASE_SERVICE_ROLE_KEY',
    'SUPABASE_SECRET_KEY',
    'new MutationObserver(',
    'setInterval(',
):
    require(forbidden not in control_runtime, f"P2.13A browser authority/observer regression: {forbidden}")

# Existing dynamic content still overrides fallback only after trusted validation.
for marker in (
    'const banners = rawBanners.map(validPublicBanner);',
    'if (banners.some(function (item) { return !item; })) return;',
    "slider.dataset.controlPlane = 'live';",
    'refreshDzBrand();',
):
    require(marker in hydrate_body, f"trusted dynamic Home override missing: {marker}")

# Parent P2.13 remains exact on its native PR and invariant-only for descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-12e-seller-trust-profile-completeness" ]; then'
    in parent_workflow,
    'P2.13 native-base scope guard missing',
)
require(
    'GITHUB_BASE_REF= python scripts/stage_p2_13_launch_readiness_conversion_regression_check.py'
    in parent_workflow,
    'P2.13 descendant invariant mode missing',
)

print('STAGE_P2_13A_HOME_LAUNCH_CONTENT_FINALIZATION_OK')
