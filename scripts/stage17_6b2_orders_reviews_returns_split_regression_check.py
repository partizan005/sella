from pathlib import Path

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
