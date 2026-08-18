from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.strip()


composition = read("webapp/js/frontend-composition.js")
runtime = read("webapp/js/dz-first-seller-launch.js")
styles = read("webapp/css/dz-first-seller-launch.css")
admin = read("webapp/admin.html")
seller_bot = read("bot/dz_seller_bot.py")
api_server = read("bot/api_server.py")

# Composition owner: P2.8A may load only on the seller admin page.
require(
    "const DZ_FIRST_SELLER_LAUNCH_BUILD = 'P2.8A.0';" in composition,
    "P2.8A build marker missing from frontend composition",
)
require(
    "function loadDzFirstSellerLaunch()" in composition
    and "if (!isAdmin) return;" in composition,
    "first-launch assets must be admin-only",
)
for marker in (
    "./css/dz-first-seller-launch.css",
    "./js/dz-first-seller-launch.js",
    "loadDzFirstSellerLaunch();",
):
    require(marker in composition, f"composition marker missing: {marker}")

# First-launch UX must solve the audited zero-product dead end.
for marker in (
    "const BUILD = 'P2.8A.0';",
    "currentProducts().length !== 0",
    "Запустите витрину магазина",
    "Добавить первый товар",
    "Опубликовать товар",
    "Профиль магазина",
    "buildProductsEmptyState",
    "enhanceAttention",
    "enhanceProductsEmpty",
):
    require(marker in runtime, f"first-launch UX marker missing: {marker}")

require(
    "window.switchTab('products')" in runtime
    and "window.openProductForm()" in runtime,
    "first-product CTA must reuse the existing seller editor",
)
require(
    "window.switchTab('profile')" in runtime,
    "launch checklist must link to the existing shop profile",
)

# P2.8A is presentation-only. No new authority, API mutation or provider logic.
for forbidden in (
    "apiFetch(",
    "fetch(",
    "createClient(",
    ".from(",
    "SUPABASE_",
    "service_role",
    "/seller-action",
    "/subscription-invoice",
    "platega",
    "starsov",
    "X-MerchantId",
    "X-Secret",
):
    require(
        forbidden not in runtime,
        f"first-launch browser runtime contains forbidden boundary: {forbidden}",
    )

# Existing server-authoritative product path remains the only write path.
require(
    "async function addProduct()" in admin
    and "apiFetch('/add-product'" in admin
    and "init_data: getTelegramInitData()" in admin,
    "existing authenticated product creation path changed or disappeared",
)
require(
    "seller, _ = resolve_seller_for_user(tid, data.get(\"seller_id\"))" in read("bot/api.py"),
    "backend seller ownership resolution missing",
)

# P2.8A must not disturb the bank-visible payment freeze/tariffs.
require(
    "SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server,
    "legacy subscription checkout kill switch changed",
)
require(
    "Business · 9 990 ₽ · 30 дней" in seller_bot
    and "Pro · 19 990 ₽ · 30 дней" in seller_bot,
    "DZ Seller bank-visible tariffs changed",
)

# Canonical UI layer and both themes are intentionally covered.
for marker in (
    ".dz-first-launch-card",
    ".dz-first-products-empty",
    "body.admin-theme-dark",
    "var(--brand-indigo-600)",
    "var(--radius-lg)",
):
    require(marker in styles, f"first-launch style marker missing: {marker}")

# This stage is deliberately narrow. Fail if unrelated product/backend/payment
# files sneak into the PR. Workflow/report/check files are part of the stage.
allowed = {
    ".github/workflows/stage-p2-8a-first-seller-launch.yml",
    "STAGE_P2_8A_FIRST_SELLER_LAUNCH_REPORT.md",
    "scripts/stage_p2_8a_first_seller_launch_regression_check.py",
    "webapp/css/dz-first-seller-launch.css",
    "webapp/js/dz-first-seller-launch.js",
    "webapp/js/frontend-composition.js",
}
try:
    merge_base = git("merge-base", "origin/main", "HEAD")
    changed = {
        line.strip()
        for line in git("diff", "--name-only", f"{merge_base}..HEAD").splitlines()
        if line.strip()
    }
    unexpected = changed - allowed
    require(not unexpected, f"unexpected P2.8A files: {sorted(unexpected)}")
except subprocess.CalledProcessError as error:
    raise AssertionError(f"unable to verify P2.8A file scope: {error}") from error

print("STAGE_P2_8A_FIRST_SELLER_LAUNCH_OK")
