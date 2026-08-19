from pathlib import Path
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


stage16_path = "webapp/css/stage16-2g-telegram-ui.css"
polish_path = "webapp/css/seller-workspace-polish.css"
owner_path = "webapp/css/seller-workspace-telegram.css"
workflow_path = ".github/workflows/stage-p2-15b1-cascade-ownership-repair.yml"
report_path = "STAGE_P2_15B1_CASCADE_OWNERSHIP_REPAIR_REPORT.md"
script_path = "scripts/stage_p2_15b1_cascade_ownership_repair_regression_check.py"

stage16 = read(stage16_path)
polish = read(polish_path)
owner = read(owner_path)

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
    expected = {stage16_path, polish_path, workflow_path, report_path, script_path}
    require(changed == expected, f"unexpected P2.15B.1 scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.15B.1 must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.15B.1 must not change backend/bot code")
    require("webapp/js/frontend-composition.js" not in changed, "P2.15B.1 must not change composition authority")
    require("webapp/js/seller-workspace-telegram.js" not in changed, "P2.15B.1 must not change seller runtime behavior")
    require(owner_path not in changed, "P2.15B.1 must repair cascade by retiring duplicate owners, not by stacking another override")

# The canonical seller-order owner from P2.15B must remain intact.
require("/* P2.15B — Seller order command surface." in owner, "canonical P2.15B seller order owner missing")
p2_owner = owner.split("/* P2.15B — Seller order command surface.", 1)[1]
for marker in (
    "#sellerWorkspacePage .sn-order-filters",
    "#sellerWorkspacePage .sn-order-card",
    "border-radius: 18px !important;",
    "#sellerWorkspacePage .sn-status-badge",
    "#sellerWorkspacePage .sn-order-item",
    "min-height: 94px;",
    "#sellerWorkspacePage .sn-order-item-media",
    "width: 62px;",
    "height: 78px;",
    "#sellerWorkspacePage .sn-fulfillment",
    "#sellerWorkspacePage .sn-next-step",
    "#sellerWorkspacePage .sn-order-details",
):
    require(marker in p2_owner, f"canonical seller order visual invariant missing: {marker}")

status_match = re.search(r"#sellerWorkspacePage\s+\.sn-status-badge\s*\{(?P<body>.*?)\}", p2_owner, flags=re.S)
require(status_match is not None, "canonical status badge rule missing")
require("display: none" not in status_match.group("body"), "canonical P2.15B status badge must stay visible")

# Legacy presentation layers may keep buyer-order/editor/analytics ownership, but
# they must no longer define seller order-card/status/detail presentation.
legacy_forbidden = (
    r"#sellerWorkspacePage\s+\.sn-orders-list\b",
    r"#sellerWorkspacePage\s+\.sn-order-(?:card|items?|item|details?|total|title)\b",
    r"#sellerWorkspacePage\s+\.sn-status-(?:badge|value)\b",
    r"#sellerWorkspacePage\s+\.sn-detail-(?:row|value)\b",
)
for path, raw in ((stage16_path, stage16), (polish_path, polish)):
    css = strip_comments(raw)
    for pattern in legacy_forbidden:
        require(re.search(pattern, css) is None, f"duplicate seller order owner remains in {path}: {pattern}")
    require(css.count("{") == css.count("}"), f"unbalanced CSS braces in {path}")

# Ensure the cleanup did not erase the unrelated responsibilities of either file.
for marker in (
    ".swe-variant-editor",
    "#sellerWorkspacePage .sn-metrics-group",
    "#sellerWorkspacePage .swprofile-identity",
    ".nv-orders-page",
    ".nv-order-card",
):
    require(marker in stage16, f"Stage16.2G unrelated responsibility lost: {marker}")

for marker in (
    ".swp-editor-sheet",
    ".swe-variant-editor",
    "#sellerWorkspacePage .sn-metrics-group",
    "#sellerWorkspacePage .swprofile-identity",
):
    require(marker in polish, f"seller polish unrelated responsibility lost: {marker}")

for marker in (
    "P2.15B.1 — seller order presentation moved to seller-workspace-telegram.css",
    "Stage16.2G still owns buyer orders and seller editor polish only",
):
    require(marker in stage16 or marker in polish, f"ownership handoff marker missing: {marker}")

print("STAGE_P2_15B1_CASCADE_OWNERSHIP_REPAIR_OK")
