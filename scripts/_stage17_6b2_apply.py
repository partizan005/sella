from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / "webapp" / "css"
SOURCE = CSS_DIR / "nevo-native-profile-orders.css"
INDEX_PATH = ROOT / "webapp" / "index.html"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "nevo-regression.yml"
B1_GATE_PATH = ROOT / "scripts" / "stage17_6b_css_layer_retirement_regression_check.py"
B2_GATE_PATH = ROOT / "scripts" / "stage17_6b2_orders_reviews_returns_split_regression_check.py"

old = SOURCE.read_text(encoding="utf-8")
static_marker = "/* Stage 13.8 — reviews and returns static content. */"
legacy_profile_marker = "/* Stage 13.11.2 — definitive personal profile alignment and semantic icon ownership. */"
order_start = ".nv-order-card {"
for marker in (static_marker, legacy_profile_marker, order_start):
    if marker not in old:
        raise SystemExit(f"missing split marker: {marker}")

runtime = old[old.index(order_start):old.index(static_marker)]

# The canonical Orders page no longer uses the Stage 13 shell. Keep only the
# dynamic order-card/review runtime that marketplace-app.js still emits.
runtime = re.sub(
    r"(?ms)^    \.nv-orders-content \{\n.*?^    \}\n\n",
    "",
    runtime,
)
runtime = re.sub(
    r"(?ms)^    \.nv-buyer-profile,\n    \.nv-orders-page \{\n.*?^    \}\n\n",
    "",
    runtime,
)
runtime = re.sub(
    r"(?ms)^    \.nv-buyer-profile \.profile-v2-quick-grid \{\n.*?^    \}\n\n",
    "",
    runtime,
)
runtime = re.sub(
    r"(?m)^body\.theme-dark-premium \.nv-buyer-profile[^\n]*\n",
    "",
    runtime,
)
runtime = runtime.strip()

for forbidden in (
    ".profile-v2-",
    ".nv-buyer-profile",
    ".nv-orders-page",
    ".nv-orders-header",
    ".nv-order-tabs",
    ".nv-orders-content",
):
    if forbidden in runtime:
        raise SystemExit(f"legacy selector survived runtime split: {forbidden}")

for required in (
    ".nv-order-card {",
    ".nv-order-item {",
    ".nv-order-progress {",
    ".nv-orders-empty,",
    ".nv-orders-loading {",
    ".nv-review-overlay {",
    ".nv-review-sheet {",
    ".rate-stars {",
    "@keyframes nv-orders-loading",
    "@media (prefers-reduced-motion: reduce)",
):
    if required not in runtime:
        raise SystemExit(f"live runtime selector lost: {required}")

runtime_css = """/*
 * DZ Stage 17.6B.2 — live buyer order + review runtime.
 * Owns only dynamic order cards/states and the verified-review sheet emitted
 * by marketplace-app.js. Canonical page shell remains nevo-reference-final.css.
 */

""" + runtime + "\n"

static = old[old.index(static_marker):old.index(legacy_profile_marker)].strip()
for forbidden in (".profile-v2-", ".nv-buyer-profile", ".nv-orders-page"):
    if forbidden in static:
        raise SystemExit(f"legacy selector survived reviews/returns split: {forbidden}")
for required in (
    ".nv-reviews-page,",
    ".nv-reviews-header {",
    ".nv-reviews-content,",
    ".nv-returns-page {",
    ".nv-returns-content {",
    ".nv-returns-card {",
    ".nv-returns-heading {",
):
    if required not in static:
        raise SystemExit(f"live reviews/returns selector lost: {required}")

static_css = """/*
 * DZ Stage 17.6B.2 — live Reviews / Returns pages.
 * Static page ownership extracted from the retired Stage 13 mixed stylesheet.
 */

""" + static + "\n"

(CSS_DIR / "buyer-order-review-runtime.css").write_text(runtime_css, encoding="utf-8")
(CSS_DIR / "buyer-reviews-returns.css").write_text(static_css, encoding="utf-8")
SOURCE.unlink()

index = INDEX_PATH.read_text(encoding="utf-8")
old_link = '    <link rel="stylesheet" href="./css/nevo-native-profile-orders.css?v=3C.34.0">'
new_links = '\n'.join((
    '    <link rel="stylesheet" href="./css/buyer-order-review-runtime.css?v=17.6B.2">',
    '    <link rel="stylesheet" href="./css/buyer-reviews-returns.css?v=17.6B.2">',
))
if index.count(old_link) != 1:
    raise SystemExit("expected exactly one mixed stylesheet link")
INDEX_PATH.write_text(index.replace(old_link, new_links), encoding="utf-8")

b1 = B1_GATE_PATH.read_text(encoding="utf-8")
legacy_guard = 'require((ROOT / "webapp" / "css" / "nevo-native-profile-orders.css").exists(), "reviews/returns mixed layer must not be retired in 17.6B.1")\n\n'
if legacy_guard not in b1:
    raise SystemExit("Stage 17.6B.1 compatibility guard not found")
B1_GATE_PATH.write_text(b1.replace(legacy_guard, ""), encoding="utf-8")

b2_gate = '''from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "webapp" / "js" / "marketplace-app.js").read_text(encoding="utf-8")
REF = (ROOT / "webapp" / "css" / "nevo-reference-final.css").read_text(encoding="utf-8")
ORDER_REVIEW = (ROOT / "webapp" / "css" / "buyer-order-review-runtime.css").read_text(encoding="utf-8")
REVIEWS_RETURNS = (ROOT / "webapp" / "css" / "buyer-reviews-returns.css").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE_17_6B2_SPLIT_FAIL: {message}")


require(not (ROOT / "webapp" / "css" / "nevo-native-profile-orders.css").exists(), "mixed Stage 13 profile/orders stylesheet returned")
require('./css/nevo-native-profile-orders.css' not in INDEX, "mixed stylesheet link returned")
require('./css/buyer-order-review-runtime.css?v=17.6B.2' in INDEX, "order/review runtime owner is not linked")
require('./css/buyer-reviews-returns.css?v=17.6B.2' in INDEX, "reviews/returns owner is not linked")

for forbidden in (
    '.profile-v2-',
    '.nv-buyer-profile',
    '.nv-orders-page',
    '.nv-orders-header',
    '.nv-order-tabs',
    '.nv-orders-content',
):
    require(forbidden not in ORDER_REVIEW, f"retired selector remains in order/review owner: {forbidden}")
    require(forbidden not in REVIEWS_RETURNS, f"retired selector remains in reviews/returns owner: {forbidden}")

for token in (
    '.nv-order-card',
    '.nv-order-item',
    '.nv-order-progress',
    '.nv-orders-empty',
    '.nv-orders-loading',
    '.nv-review-overlay',
    '.nv-review-sheet',
    '.rate-stars',
    '@keyframes nv-orders-loading',
    '@media (prefers-reduced-motion: reduce)',
):
    require(token in ORDER_REVIEW, f"live order/review runtime style missing: {token}")

for token in (
    '.nv-reviews-page',
    '.nv-reviews-header',
    '.nv-reviews-content',
    '.nv-returns-page',
    '.nv-returns-content',
    '.nv-returns-card',
    '.nv-returns-heading',
):
    require(token in REVIEWS_RETURNS, f"live reviews/returns style missing: {token}")

for token in (
    'class="reviews-page nv-reviews-page"',
    'class="order-history-page nv-returns-page"',
    'class="order-history-page nevo-ref-orders-page"',
):
    require(token in INDEX, f"current buyer DOM contract missing: {token}")

for token in (
    'class="nv-order-card"',
    'class="nv-orders-empty"',
    'class="nv-orders-loading"',
    "modal.className = 'nv-review-overlay'",
    'class="nv-review-sheet"',
):
    require(token in APP, f"current runtime contract missing: {token}")

for token in (
    '.nevo-ref-orders-page .nv-order-card',
    '.nevo-ref-orders-page .nv-order-item',
    '.nevo-ref-orders-page .nv-order-meta',
):
    require(token in REF, f"canonical orders refinement missing: {token}")

print("STAGE_17_6B2_SPLIT_OK")
'''
B2_GATE_PATH.write_text(b2_gate, encoding="utf-8")

workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
syntax_old = "            scripts/stage17_6_frontend_composition_regression_check.py \\\n            scripts/stage17_6b_css_layer_retirement_regression_check.py\n"
syntax_new = "            scripts/stage17_6_frontend_composition_regression_check.py \\\n            scripts/stage17_6b_css_layer_retirement_regression_check.py \\\n            scripts/stage17_6b2_orders_reviews_returns_split_regression_check.py\n"
if workflow.count(syntax_old) != 1:
    raise SystemExit("workflow syntax insertion point not found")
workflow = workflow.replace(syntax_old, syntax_new)
step_old = "      - name: Stage 17.6B CSS layer retirement regression\n        run: python scripts/stage17_6b_css_layer_retirement_regression_check.py\n\n"
step_new = step_old + "      - name: Stage 17.6B.2 orders/reviews/returns split regression\n        run: python scripts/stage17_6b2_orders_reviews_returns_split_regression_check.py\n\n"
if workflow.count(step_old) != 1:
    raise SystemExit("workflow step insertion point not found")
WORKFLOW_PATH.write_text(workflow.replace(step_old, step_new), encoding="utf-8")

print("STAGE_17_6B2_APPLY_OK")
