#!/usr/bin/env python3
"""Regression guard for NEVO browser and checkout trust boundaries.

Run before deployment:
    python scripts/security_regression_check.py

This does not replace a full audit. It protects the architectural guarantees
introduced in Stages 1-10: private data, media, reviews, and presence stay behind the backend,
checkout stock changes happen only through atomic PostgreSQL RPC functions,
checkout uses one exact size-by-color SKU row for every stock change,
reviews are tied to verified completed orders, and critical review/inventory UI remains operable.
"""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "webapp"
API_PATH = ROOT / "bot" / "api.py"
BOT_PATH = ROOT / "bot" / "bot.py"
STAGE4_SQL = ROOT / "sql" / "20260726_stage4_atomic_reservations.sql"
STAGE4_1_SQL = ROOT / "sql" / "20260726_stage4_1_strict_variants.sql"
STAGE4_2_SQL = ROOT / "sql" / "20260726_stage4_2_exact_sku_inventory.sql"
STAGE5_SQL = ROOT / "sql" / "20260726_stage5_verified_reviews.sql"
STAGE5_1_SQL = ROOT / "sql" / "20260726_stage5_1_item_reviews_shared_stock.sql"
STAGE5_3_SQL = ROOT / "sql" / "20260726_stage5_3_review_runtime_stability.sql"
STAGE5_3_3_SQL = ROOT / "sql" / "20260727_stage5_3_3_review_stepwise_verification.sql"
STAGE6_SQL = ROOT / "sql" / "20260727_stage6_unique_shop_slugs.sql"
STAGE7_SQL = ROOT / "sql" / "20260727_stage7_distributed_rate_limits.sql"
STAGE8_SQL = ROOT / "sql" / "20260727_stage8_append_only_audit_log.sql"
STAGE9_SQL = ROOT / "sql" / "20260727_stage9_verified_media_fingerprints.sql"
STAGE10_SQL = ROOT / "sql" / "20260728_stage10_verified_online_presence.sql"

FORBIDDEN = {
    "direct browser access to orders": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]orders['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to favorites": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]favorites['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to shop subscriptions": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]shop_subscriptions['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to reviews": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]reviews['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to audit logs": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]audit_logs['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to Supabase Storage": re.compile(
        r"\b(?:db|supabase)\s*\.\s*storage\b|\.storage\s*\.\s*from\s*\(",
        re.IGNORECASE,
    ),
}

violations: list[str] = []

TIMEWEB_REQUIREMENTS_PATH = ROOT / "bot" / "requirements.txt"
EXPECTED_TIMEWEB_REQUIREMENTS = (
    "# Timeweb generated Python builder runs this file from /app/bot.\n"
    "# Load the single audited production lock from the repository root.\n"
    "-r ../requirements.txt\n"
)

try:
    timeweb_requirements = TIMEWEB_REQUIREMENTS_PATH.read_text(encoding="utf-8")
except Exception as error:
    violations.append(f"bot/requirements.txt: cannot read Timeweb runtime lock: {error}")
else:
    if timeweb_requirements.replace("\r\n", "\n") != EXPECTED_TIMEWEB_REQUIREMENTS:
        violations.append(
            "bot/requirements.txt must include only the audited root requirements.txt lock"
        )

# Deployment must never reach Timeweb with a Python syntax/indentation error.
for python_path in (API_PATH, BOT_PATH):
    try:
        source = python_path.read_text(encoding="utf-8")
        compile(source, str(python_path), "exec")
    except Exception as error:
        violations.append(
            f"{python_path.relative_to(ROOT)}: Python compile failed: {error}"
        )

for path in WEBAPP.rglob("*"):
    if path.suffix.lower() not in {".html", ".js"} or not path.is_file():
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for label, pattern in FORBIDDEN.items():
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{path.relative_to(ROOT)}:{line}: {label}")

index_html_text = (WEBAPP / "index.html").read_text(encoding="utf-8", errors="replace")
marketplace_app_path = WEBAPP / "js" / "marketplace-app.js"
marketplace_app_text = marketplace_app_path.read_text(encoding="utf-8", errors="replace") if marketplace_app_path.exists() else ""
index_text = index_html_text + "\n" + marketplace_app_text
runtime_stability_text = (WEBAPP / "js" / "runtime-stability.js").read_text(encoding="utf-8", errors="replace")
vercel_path = ROOT / "vercel.json"
vercel_text = vercel_path.read_text(encoding="utf-8", errors="replace") if vercel_path.exists() else ""
if "cdn.jsdelivr.net/npm/@supabase/supabase-js" in index_text:
    violations.append("webapp/index.html: buyer runtime still depends on external Supabase SDK")
if "window.supabase" in index_text or "createClient(SUPABASE_URL, SUPABASE_KEY)" in index_text:
    violations.append("webapp/index.html: dead buyer Supabase client can stop catalog startup")
if "'/verify-seller'" not in index_text:
    violations.append("webapp/index.html: seller profile does not reuse verified seller backend")
if "'/superadmin-data'" not in index_text:
    violations.append("webapp/index.html: superadmin profile control lacks backend verification")
if "window.NEVO_MARKETPLACE_BOOT = waitForMarketplaceDom()" not in index_text:
    violations.append("Stage 12.3.8: marketplace boot is not deferred until DOM readiness")
if "sessionTimeoutMs: 700" not in index_text or "hardBootTimeoutMs: 1800" not in index_text:
    violations.append("Stage 12.3.8: splash is still coupled to remote data loading")
if "await Promise.race([" not in runtime_stability_text or "hard boot timeout; revealing application" not in runtime_stability_text:
    violations.append("Stage 12.3.5: runtime splash can hide the application indefinitely")
if ".replaceAll('ё', 'е')" in index_text:
    violations.append("Stage 12.3.5: buyer category normalization uses unsupported replaceAll")

# Stage 12.3.6: Telegram clients must not receive mixed cached buyer assets.
if "function sleep(ms)" not in runtime_stability_text:
    violations.append("Stage 12.3.6: runtime Promise.race references an undefined sleep helper")
if 'id="nevo-critical-runtime-fallback"' not in index_text:
    violations.append("Stage 12.3.6: buyer critical runtime fallback is missing")
if 'data-build="3C.34.0-release-security-gate"' not in index_html_text:
    violations.append("Stage 12.3.6: marketplace cache-isolated build marker is missing")

bot_runtime_text = BOT_PATH.read_text(encoding="utf-8", errors="replace")
if "build_marketplace_url" not in bot_runtime_text:
    violations.append("Stage 12.3.6: bot does not create a fresh marketplace URL per launch")
if 'WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"' not in bot_runtime_text:
    violations.append("Stage 12.3.6: bot still launches the ambiguous root marketplace path")
if '@dp.message(Command("app"))' not in bot_runtime_text:
    violations.append("Stage 12.3.6: explicit fresh marketplace command is missing")

if not vercel_text:
    violations.append("Stage 12.3.6: vercel.json cache policy is missing")
else:
    try:
        vercel_config = json.loads(vercel_text)
    except Exception as error:
        violations.append(f"Stage 12.3.6: invalid vercel.json: {error}")
    else:
        serialized_vercel = json.dumps(vercel_config, sort_keys=True)
        if "no-store" not in serialized_vercel or "/index.html" not in serialized_vercel:
            violations.append("Stage 12.3.6: Vercel does not disable caching for marketplace runtime")

# Stage 12.3.7: buyer runtime must parse in older Telegram mobile WebViews.
legacy_polyfills_text = index_html_text
critical_mobile_files = {
    "webapp/index.html": index_html_text,
    "webapp/js/marketplace-app.js": marketplace_app_text,
    "webapp/js/api-client.js": (WEBAPP / "js" / "api-client.js").read_text(encoding="utf-8", errors="replace"),
    "webapp/js/telegram-auth.js": (WEBAPP / "js" / "telegram-auth.js").read_text(encoding="utf-8", errors="replace"),
    "webapp/js/runtime-stability.js": runtime_stability_text,
}
if not marketplace_app_text:
    violations.append("Stage 12.3.7: marketplace application is not externalized")
if 'id="nevo-legacy-polyfills"' not in index_html_text:
    violations.append("Stage 12.3.7: inline mobile legacy polyfills are missing")
for required in ("queueMicrotask", "Promise.allSettled", "Array.prototype.flatMap"):
    if required not in legacy_polyfills_text:
        violations.append(f"Stage 12.3.7: required mobile polyfill missing: {required}")
if '<script async src="https://telegram.org/js/telegram-web-app.js"></script>' not in index_html_text:
    violations.append("Stage 12.3.7: Telegram SDK still blocks mobile HTML parsing")
if './js/marketplace-app.js?v=3C.34.0' not in index_html_text:
    violations.append("Stage 12.3.7: versioned marketplace bundle is missing")
for label, source in critical_mobile_files.items():
    if '?.' in source or '??' in source:
        violations.append(f"Stage 12.3.7: modern optional syntax remains in {label}")
if "typeof AbortController === 'function'" not in critical_mobile_files["webapp/js/api-client.js"]:
    violations.append("Stage 12.3.7: API client still requires AbortController")
if vercel_text and '"/css/(.*)"' not in vercel_text:
    violations.append("Stage 12.3.7: Vercel CSS cache isolation is missing")

# Stage 12.3.8: remote data must load behind visible skeletons and recover
# from an early empty Telegram context or a transient mobile request failure.
marketplace_css_text = (WEBAPP / "css" / "marketplace.css").read_text(encoding="utf-8", errors="replace")
for required in (
    "function renderCatalogSkeleton()",
    "function loadCatalogWithRetry(options = {})",
    "async function getMarketplaceTelegramContext(options = {})",
    "function retryMarketplaceData()",
    "function scheduleMarketplaceRecovery(reason)",
    "document.addEventListener('visibilitychange'",
    "loadCatalog({ throwOnError: true })",
    "profilePage.classList.add('is-profile-loading')",
):
    if required not in marketplace_app_text:
        violations.append(f"Stage 12.3.8 mobile orchestration missing: {required}")
for forbidden in (
    "const marketplaceTelegramContextPromise =",
    "window.NEVO_MARKETPLACE_BOOT = bootstrapMarketplace().catch",
):
    if forbidden in marketplace_app_text:
        violations.append(f"Stage 12.3.8 stale one-shot startup returned: {forbidden}")
for required in (
    ".home-pick-skeleton",
    ".home-category-count.is-skeleton",
    ".home-load-retry",
    "#profilePage.is-profile-loading",
):
    if required not in marketplace_css_text:
        violations.append(f"Stage 12.3.8 skeleton CSS missing: {required}")
if 'class="home-category-count is-skeleton"' not in index_html_text:
    violations.append("Stage 12.3.8: category counts do not render an initial skeleton")
if 'class="home-pick-skeleton"' not in index_html_text:
    violations.append("Stage 12.3.8: home product skeleton is missing from initial HTML")

# Stage 12.4: production cleanup, versioned local-storage migrations and
# an isolated order-history error boundary.
storage_migrations_path = WEBAPP / "js" / "storage-migrations.js"
storage_migrations_text = storage_migrations_path.read_text(encoding="utf-8", errors="replace") if storage_migrations_path.exists() else ""
storage_regression_path = ROOT / "scripts" / "storage_migration_regression_check.js"

for forbidden in (
    'id="nevo-mobile-blackbox"',
    "NEVO_MOBILE_DEBUG",
    "marketplaceDebugMark(",
):
    if forbidden in index_html_text or forbidden in marketplace_app_text:
        violations.append(f"Stage 12.4 temporary mobile diagnostics remain: {forbidden}")
for forbidden in (
    '@dp.message(Command("appdebug"))',
    '@dp.message(Command("diag"))',
    "DIAGNOSTICS_WEBAPP_URL",
):
    if forbidden in bot_runtime_text:
        violations.append(f"Stage 12.4 temporary bot diagnostics remain: {forbidden}")
if (WEBAPP / "diagnostics.html").exists():
    violations.append("Stage 12.4: diagnostics.html remains in production")

for required in (
    "STORAGE_SCHEMA_KEY = 'nevo_storage_schema_version'",
    "STORAGE_SCHEMA_VERSION = 3",
    "function runMigrations(storage)",
    "function normalizeOrderHistoryCollection(value)",
    "function backupRawValue(storage, key, rawValue, reason)",
):
    if required not in storage_migrations_text:
        violations.append(f"Stage 12.4 storage migration module missing: {required}")
for required in (
    "window.NEVO_STORAGE.runMigrations(window.localStorage)",
    "function renderOrderHistoryUnsafe()",
    "function renderOrderHistoryFailure(container, error)",
    "function retryOrderHistoryRender()",
    "subOrders: [subOrder]",
):
    if required not in marketplace_app_text:
        violations.append(f"Stage 12.4 buyer stability guard missing: {required}")
if "const subOrdersHtml = group.subOrders.map" in marketplace_app_text:
    violations.append("Stage 12.4: unsafe group.subOrders.map returned")
if not storage_regression_path.exists():
    violations.append("Stage 12.4: permanent storage migration regression test is missing")
if 'data-build="3C.34.0-release-security-gate"' not in index_html_text:
    violations.append("Stage 12.4: production stability runtime marker is missing")
if './js/storage-migrations.js?v=3C.34.0' not in index_html_text:
    violations.append("Stage 12.4: storage migration module is not loaded before buyer runtime")

# Stage 12.5: notification permission stays Telegram-native and the profile
# presents permission state without trusting it for authorization.
telegram_auth_text = critical_mobile_files["webapp/js/telegram-auth.js"]
for required in (
    "function hasTelegramWriteAccess()",
    "function requestTelegramWriteAccess()",
    "allows_write_to_pm",
    "webApp.requestWriteAccess",
):
    if required not in telegram_auth_text:
        violations.append(f"Stage 12.5 Telegram write-access guard missing: {required}")
for required in (
    'id="profileWriteAccessCard"',
    'id="profileNotificationToggle"',
    'onchange="toggleProfileNotifications(this.checked)"',
    './css/profile-v2.css?v=3C.34.0',
):
    if required not in index_html_text:
        violations.append(f"Stage 12.5 profile notification UI missing: {required}")
for required in (
    "function syncProfileWriteAccessUI(options = {})",
    "async function requestProfileWriteAccess()",
    "async function toggleProfileNotifications(enabled)",
):
    if required not in marketplace_app_text:
        violations.append(f"Stage 12.5 profile permission runtime missing: {required}")
if '@dp.message(F.write_access_allowed)' not in bot_runtime_text:
    violations.append("Stage 12.5 bot write_access_allowed handler is missing")

# Stage 12.3.4: buyer startup must remain independent from optional Telegram
# capabilities and from the asynchronous favorites request.
for required in (
    "let favorites = [];",
    "function getMarketplaceWebApp()",
    "async function getMarketplaceTelegramContext",
    "if (profileInitData) {",
    "async function bootstrapMarketplace(options = {})",
    "syncAddToHomeAvailability();",
):
    if required not in index_text:
        violations.append(f"Stage 12.3.4 marketplace runtime guard missing: {required}")

for forbidden in (
    "if (uid && profileInitData)",
    "if (tg.addToHomeScreen)",
    "if (row && tg.addToHomeScreen)",
):
    if forbidden in index_text:
        violations.append(f"Stage 12.3.4 marketplace fatal/racy pattern returned: {forbidden}")

favorites_declaration = index_text.find("let favorites = [];")
favorites_loader = index_text.find("async function loadFavorites()")
catalog_boot = index_text.find("window.NEVO_MARKETPLACE_BOOT = waitForMarketplaceDom()")
if not (0 <= favorites_declaration < favorites_loader < catalog_boot):
    violations.append("Stage 12.3.4: favorites state is not initialized before concurrent startup")

try:
    profile_body = index_text.split("async function openProfile()", 1)[1].split(
        "function openSellerLink", 1
    )[0]
except IndexError:
    profile_body = ""
    violations.append("Stage 12.3.4: marketplace profile boundary not found")
if "[profile] verify-seller failed:" not in profile_body or "[profile] superadmin verification failed:" not in profile_body:
    violations.append("Stage 12.3.5: marketplace profile still hides verified auth errors")
if "checkout_id:" not in index_text or "getStableCheckoutId" not in index_text:
    violations.append("webapp/index.html: checkout retry idempotency is missing")

api_text = API_PATH.read_text(encoding="utf-8", errors="replace")
if "async def session_context(request):" not in api_text:
    violations.append("bot/api.py: verified session context endpoint is missing")
if 'app.router.add_post("/session-context", session_context)' not in api_text:
    violations.append("bot/api.py: session context route is missing")
if "GET, POST, OPTIONS" not in api_text:
    violations.append("bot/api.py: CORS does not allow public GET routes")
try:
    send_order_body = api_text.split("async def send_order(request):", 1)[1].split(
        "PUBLIC_PRODUCT_FIELDS =", 1
    )[0]
except IndexError:
    send_order_body = ""
    violations.append("bot/api.py: send_order function boundary not found")

if "nevo_create_checkout_reservation" not in send_order_body:
    violations.append("bot/api.py: send_order does not use atomic checkout RPC")
if 'table("orders").insert' in send_order_body or "table('orders').insert" in send_order_body:
    violations.append("bot/api.py: send_order inserts orders outside PostgreSQL transaction")
if "stock decrement" in send_order_body.lower():
    violations.append("bot/api.py: legacy non-atomic stock decrement returned")
if "_fetch_product_variant_rows(" not in send_order_body:
    violations.append("bot/api.py: checkout does not load the complete exact SKU inventory")
if "variants_by_key" not in send_order_body or "variant_key = (pid, size.casefold(), color.casefold())" not in send_order_body:
    violations.append("bot/api.py: checkout can fall back outside the exact size/color SKU")
if "canonical_color" not in send_order_body:
    violations.append("bot/api.py: selected color is not canonicalized and checked")

try:
    status_body = api_text.split("async def update_order_status(request):", 1)[1].split(
        "async def add_product", 1
    )[0]
except IndexError:
    status_body = ""
    violations.append("bot/api.py: update_order_status function boundary not found")

if "nevo_transition_order_status" not in status_body:
    violations.append("bot/api.py: order status does not use atomic inventory transition RPC")

if not STAGE4_SQL.exists():
    violations.append("sql/20260726_stage4_atomic_reservations.sql: migration missing")
else:
    sql_text = STAGE4_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "nevo_create_checkout_reservation",
        "nevo_transition_order_status",
        "nevo_release_expired_reservations",
        "inventory_movements",
        "orders_checkout_seller_unique_idx",
    ):
        if required not in sql_text:
            violations.append(f"Stage 4 SQL: required object missing: {required}")

if not STAGE4_1_SQL.exists():
    violations.append("sql/20260726_stage4_1_strict_variants.sql: migration missing")
else:
    strict_sql = STAGE4_1_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "nevo_csv_canonical",
        "A declared size never falls back",
        "jsonb_typeof(size_stock_value) <> 'object'",
    ):
        if required not in strict_sql:
            violations.append(f"Stage 4.1 SQL: required strict-variant rule missing: {required}")

if not STAGE4_2_SQL.exists():
    violations.append("sql/20260726_stage4_2_exact_sku_inventory.sql: migration missing")
else:
    sku_sql = STAGE4_2_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "create table if not exists public.product_variants",
        "nevo_replace_product_variants",
        "nevo_refresh_product_inventory",
        "stock_scope_value := 'variant'",
        "is_unassigned boolean",
        "product_variants_public_read",
        "using (is_unassigned = false)",
        "where variant_inventory_status = 'legacy'",
        "Compatibility for an old active order",
    ):
        if required not in sku_sql:
            violations.append(f"Stage 4.2 SQL: required exact-SKU rule missing: {required}")

if re.search(
    r"\.from\s*\(\s*['\"]product_variants['\"]\s*\)\s*\.\s*(?:insert|update|upsert|delete)\s*\(",
    index_text + "\n" + (WEBAPP / "admin.html").read_text(encoding="utf-8", errors="replace"),
    re.IGNORECASE,
):
    violations.append("webapp: browser can write product_variants directly")

admin_text = (WEBAPP / "admin.html").read_text(encoding="utf-8", errors="replace")
if ".from('product_variants')" in admin_text or '.from("product_variants")' in admin_text:
    violations.append("webapp/admin.html: seller inventory bypasses authenticated backend")
if "/seller-product-variants" not in admin_text or "seller_product_variants" not in api_text:
    violations.append("Stage 4.2: secure seller variant inventory endpoint is missing")

if "getExactProductVariant" not in index_text or "variantOptionStock" not in index_text:
    violations.append("webapp/index.html: exact SKU availability helpers are missing")
# Stage 12.3.1 moved public SKU reads into the trusted backend.
# The backend pagination guard below protects PostgREST row limits, while this
# frontend guard ensures a failed catalog request cannot reuse shared stock.
if (
    "public catalog load failed:" not in index_text
    or "window._variantInventoryUnavailable = true;" not in index_text
    or "window._catalog = [];" not in index_text
):
    violations.append("webapp/index.html: trusted catalog failure is not fail-closed")
if "def _fetch_product_variant_rows(" not in api_text or ".range(offset, offset + page_size - 1)" not in api_text:
    violations.append("bot/api.py: SKU reads are not safely paginated")
if "getInventoryScopeKey(productId, canonicalSize, canonicalColor)" not in index_text:
    violations.append("webapp/index.html: cart quantity scope does not include color")

if "collectVariantInventory" not in admin_text or "variantStockDraft" not in admin_text:
    violations.append("webapp/admin.html: seller SKU matrix editor is missing")

if "validateCartAvailability" not in index_text or "checkout-summary-card" not in index_text:
    violations.append("webapp/index.html: checkout variant validation/summary is missing")

if not STAGE5_SQL.exists():
    violations.append("sql/20260726_stage5_verified_reviews.sql: migration missing")
else:
    review_sql = STAGE5_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "nevo_save_verified_review",
        "nevo_delete_verified_review",
        "reviews_verified_order_product_uidx",
        "verified_purchase boolean",
        "source_order_id text",
        "nevo_recalculate_review_aggregates",
        "revoke all on table public.reviews from anon, authenticated",
    ):
        if required not in review_sql:
            violations.append(f"Stage 5 SQL: required verified-review rule missing: {required}")

for required in (
    "async def public_reviews(request):",
    "async def delete_review(request):",
    "nevo_save_verified_review",
    "nevo_delete_verified_review",
    'app.router.add_post("/reviews/public", public_reviews)',
    'app.router.add_post("/reviews/delete", delete_review)',
):
    if required not in api_text:
        violations.append(f"bot/api.py: verified review backend missing: {required}")

for required in (
    "fetchReviewBundle",
    "applyReviewSummaries",
    "product_id: productId",
    "order_id: orderId",
    "Покупка подтверждена",
):
    if required not in index_text:
        violations.append(f"webapp/index.html: verified review UI missing: {required}")

# product_name is sent only as a rolling-deploy compatibility field. The trusted
# identity must still include exact order_id + product_id.
if "product_names:" not in index_text:
    violations.append("webapp/index.html: rolling review compatibility payload is missing")
if "openOrderItemReview" not in index_text or "Оценить товар" not in index_text:
    violations.append("webapp/index.html: completed orders are not reviewed per product")
if "product_name: String(productName" not in index_text:
    violations.append("webapp/index.html: old backend compatibility for product_name is missing")

if not STAGE5_1_SQL.exists():
    violations.append("sql/20260726_stage5_1_item_reviews_shared_stock.sql: migration missing")
else:
    stage5_1_sql = STAGE5_1_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "stock_pool_id uuid",
        "product_variant_catalog",
        "stock_source_snapshot",
        "legacy shared stock pool",
        "left join lateral",
        "size_option.option_key",
        "revoke all on table public.product_variants from anon, authenticated",
    ):
        if required not in stage5_1_sql:
            violations.append(f"Stage 5.1 SQL: shared-pool rule missing: {required}")

if ".from('product_variants')" in index_text or '.from("product_variants")' in index_text:
    violations.append("webapp/index.html: buyer directly reads private product variants")
if ".from('product_variant_catalog')" in index_text or '.from("product_variant_catalog")' in index_text:
    violations.append("webapp/index.html: buyer directly reads the SKU view")
if ".from('sellers')" in index_text or '.from("sellers")' in index_text:
    violations.append("webapp/index.html: buyer directly reads seller records")
if ".from('products')" in index_text or '.from("products")' in index_text:
    violations.append("webapp/index.html: buyer directly reads products instead of backend catalog")
for required in (
    "async def public_catalog(request):",
    'app.router.add_get("/public-catalog", public_catalog)',
    "PUBLIC_PRODUCT_FIELDS",
    "PUBLIC_SELLER_FIELDS",
    "_public_seller_payload",
    "'/public-catalog'",
):
    haystack = api_text if required != "'/public-catalog'" else index_text
    if required not in haystack:
        violations.append(f"Stage 12 backend catalog missing: {required}")
if 'source_name = "product_variants" if include_unassigned else "product_variant_catalog"' not in api_text:
    violations.append("bot/api.py: backend SKU catalog does not resolve shared pools")
for required in (
    "SUPABASE_SECRET_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "publishable-invalid",
    '"server_key_mode": SUPABASE_SERVER_KEY_MODE',
):
    if required not in api_text:
        violations.append(f"Stage 12 server Supabase key enforcement missing: {required}")

api_version_match = re.search(
    r'API_VERSION\s*=\s*"3C\.(\d+)\.(\d+)"',
    api_text,
)
if not api_version_match:
    violations.append("bot/api.py: API_VERSION is missing or malformed")
else:
    api_version_tuple = tuple(int(part) for part in api_version_match.groups())
    if api_version_tuple < (18, 0):
        violations.append("bot/api.py: API version is older than Stage 10 baseline 3C.18.0")


for required in (
    "function setStarRating(index, stars)",
    "hapticSelection();",
    "hapticImpact('soft');",
    'data-quick-variant="1"',
    "admin-quick-matrix",
    "quickEditInventoryDirty",
    "interactive-stars",
    "size-color-matrix",
    "restrained-telegram-native",
):
    haystack = index_text if required in ("function setStarRating(index, stars)", "hapticSelection();", "hapticImpact('soft');") else (admin_text + api_text)
    if required not in haystack:
        violations.append(f"Stage 5.2 UX: required behavior missing: {required}")

if "quickEditInventoryLocked = colors.length > 0" in admin_text:
    violations.append("webapp/admin.html: color SKU inventory is still locked out of quick edit")
if "style=\"${compact ? 'width:72px;' : 'width:100%;'}background:#0a0a0a" in admin_text:
    violations.append("webapp/admin.html: exact inventory inputs still hardcode unreadable dark colors")


if not STAGE5_3_SQL.exists():
    violations.append("sql/20260726_stage5_3_review_runtime_stability.sql: migration missing")
else:
    stage5_3_sql = STAGE5_3_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "alter column buyer_telegram_id type text",
        "NEVO_ERROR:REVIEW_STORAGE",
        "set row_security = off",
        "nevo_save_verified_review",
    ):
        if required not in stage5_3_sql:
            violations.append(f"Stage 5.3 SQL: review compatibility rule missing: {required}")

runtime_js = (WEBAPP / "js" / "runtime-stability.js").read_text(encoding="utf-8", errors="replace")
runtime_css = (WEBAPP / "css" / "runtime-stability.css").read_text(encoding="utf-8", errors="replace")
telegram_auth_text = (WEBAPP / "js" / "telegram-auth.js").read_text(encoding="utf-8", errors="replace")
superadmin_text = (WEBAPP / "superadmin.html").read_text(encoding="utf-8", errors="replace")
for required in (
    "waitForTelegramSession",
    "disableVerticalSwipes",
    "stabilizeTelegramViewport",
):
    if required not in telegram_auth_text:
        violations.append(f"Stage 5.3 Telegram runtime missing: {required}")
for required in (
    "NEVO_RUNTIME",
    "nevo-runtime-booting",
    "applySuperadminTheme",
):
    if required not in runtime_js:
        violations.append(f"Stage 5.3 boot runtime missing: {required}")
for required in (
    "body.admin-theme-dark .admin-control-dock",
    "body.superadmin-theme-dark",
    "overscroll-behavior-y: none",
):
    if required not in runtime_css:
        violations.append(f"Stage 5.3 theme/viewport CSS missing: {required}")
if "superadmin-app" not in superadmin_text or "disableVerticalSwipes: true" not in superadmin_text:
    violations.append("webapp/superadmin.html: stable Telegram runtime is not enabled")
if "submitReviewButton" not in index_text or "waitForTelegramSession({ timeoutMs: 5000 })" not in index_text:
    violations.append("webapp/index.html: review save does not await Telegram session or lock duplicate submits")


review_resolution_sql = ROOT / "sql" / "20260727_stage5_3_1_review_order_resolution.sql"
if not review_resolution_sql.exists():
    violations.append("missing Stage 5.3.1 review order resolution migration")
else:
    review_resolution_text = review_resolution_sql.read_text(encoding="utf-8")
    for required in (
        "o.id::text = p_order_id",
        "o.checkout_id::text = p_order_id",
        "resolved_order_id",
        "source_order_id = resolved_order_id",
    ):
        if required not in review_resolution_text:
            violations.append(f"Stage 5.3.1 SQL missing: {required}")

if '"order_resolution": "order-id-or-checkout-id"' not in api_text:
    violations.append("bot/api.py: review order resolution health marker is missing")

review_status_sql = ROOT / "sql" / "20260727_stage5_3_2_review_status_normalization.sql"
if not review_status_sql.exists():
    violations.append("missing Stage 5.3.2 review status normalization migration")
else:
    review_status_text = review_status_sql.read_text(encoding="utf-8")
    for required in (
        "regexp_replace(",
        "'[^a-zа-яё]+'",
        "in ('done', 'completed', 'выполнен')",
        "nevo_save_verified_review",
    ):
        if required not in review_status_text:
            violations.append(f"Stage 5.3.2 SQL missing: {required}")


review_stepwise_sql = STAGE5_3_3_SQL
if not review_stepwise_sql.exists():
    violations.append("missing Stage 5.3.3 stepwise review verification migration")
else:
    review_stepwise_text = review_stepwise_sql.read_text(encoding="utf-8")
    for required in (
        "select o.*",
        "normalized_status := regexp_replace",
        "select exists (",
        "has_order_item boolean",
        "NEVO_ERROR:PRODUCT_NOT_IN_ORDER",
    ):
        if required not in review_stepwise_text:
            violations.append(f"Stage 5.3.3 SQL missing: {required}")

if not STAGE6_SQL.exists():
    violations.append("missing Stage 6 unique shop slug migration")
else:
    stage6_sql = STAGE6_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "create or replace function public.nevo_slugify",
        "pg_advisory_xact_lock",
        "create unique index if not exists sellers_slug_lower_uidx",
        "on public.sellers (lower(slug))",
        "create or replace function public.nevo_enforce_unique_seller_slug",
        "create trigger nevo_unique_seller_slug_trigger",
        "sellers_slug_canonical_chk",
    ):
        if required not in stage6_sql:
            violations.append(f"Stage 6 SQL missing: {required}")

for required in (
    "def _slugify_shop_name(value: str) -> str:",
    "requested_slug = _slugify_shop_name(shop_name)",
    "saved_slug = str(saved_seller.get(\"slug\") or \"\").strip()",
    "slug_shape_ok",
    '"slug_uniqueness": "database-trigger+case-insensitive-index"',
):
    if required not in api_text:
        violations.append(f"Stage 6 API slug integrity missing: {required}")

if 'select("id").eq("slug", slug)' in BOT_PATH.read_text(encoding="utf-8", errors="replace"):
    violations.append("bot/bot.py: race-prone slug uniqueness pre-check returned")
if "атомарно добавляет suffix" not in BOT_PATH.read_text(encoding="utf-8", errors="replace"):
    violations.append("bot/bot.py: database slug authority marker is missing")

if not STAGE7_SQL.exists():
    violations.append("missing Stage 7 distributed rate-limit migration")
else:
    stage7_sql = STAGE7_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "create table if not exists public.api_rate_limits",
        "alter table public.api_rate_limits enable row level security",
        "revoke all on table public.api_rate_limits from public, anon, authenticated",
        "create or replace function public.nevo_consume_rate_limit",
        "on conflict (scope, subject_hash, window_started_at, window_seconds)",
        "p_subject_hash text,",
        "v_subject_hash !~ '^[0-9a-f]{64}$'",
        "create or replace function public.nevo_cleanup_rate_limits",
        "grant execute on function public.nevo_consume_rate_limit",
    ):
        if required not in stage7_sql:
            violations.append(f"Stage 7 SQL missing: {required}")

for required in (
    "def client_ip(request) -> str:",
    "if not _is_trusted_proxy(peer):",
    "for address in reversed(chain):",
    '"nevo_consume_rate_limit"',
    "def _rate_limit_subject_hash(scope: str, subject: str) -> str:",
    "hashlib.sha256",
    "def rate_limit_response(",
    'headers={"Retry-After": str(retry_after)}',
    '"backend": "atomic-postgres-fixed-window"',
    '"identity": "telegram-first+trusted-proxy-ip"',
    "start_rate_limit_worker",
    "stop_rate_limit_worker",
):
    if required not in api_text:
        violations.append(f"Stage 7 API rate-limit integrity missing: {required}")

if 'return xff.split(",")[0].strip()' in api_text:
    violations.append("bot/api.py: blindly trusted X-Forwarded-For returned")
if 'f"ip:{client_ip(request)}"' in api_text:
    violations.append("bot/api.py: generic IP-only authenticated rate limit returned")
if 'f"heartbeat:{user_id}"' not in api_text:
    violations.append("bot/api.py: heartbeat is not rate-limited by verified Telegram identity")

if not STAGE10_SQL.exists():
    violations.append("missing Stage 10 verified online presence migration")
else:
    stage10_sql = STAGE10_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "create table if not exists public.online_users",
        "create unique index if not exists online_users_user_id_uidx",
        "alter table public.online_users enable row level security",
        "revoke all on table public.online_users from public, anon, authenticated",
        "create or replace function public.nevo_touch_online_user",
        "create or replace function public.nevo_online_user_count",
        "create or replace function public.nevo_cleanup_online_users",
        "grant execute on function public.nevo_touch_online_user",
        "grant execute on function public.nevo_online_user_count",
        "grant execute on function public.nevo_cleanup_online_users",
        "to service_role",
    ):
        if required not in stage10_sql:
            violations.append(f"Stage 10 SQL missing: {required}")

for required in (
    '"nevo_touch_online_user"',
    '"nevo_online_user_count"',
    '"nevo_cleanup_online_users"',
    "def _touch_online_user_sync(user_id: str):",
    "def _online_user_count_sync(window_seconds: int) -> int:",
    "def _cleanup_online_users_sync() -> int:",
    "await asyncio.to_thread(_touch_online_user_sync, user_id)",
    "async def online_presence_cleanup_worker(app):",
    "start_online_presence_worker",
    "stop_online_presence_worker",
    '"identity": "verified-telegram-user-id"',
    '"storage": "service-only-postgres-rpc"',
):
    if required not in api_text:
        violations.append(f"Stage 10 verified online presence missing: {required}")

if 'supabase.table("online_users").upsert' in api_text:
    violations.append("Stage 10: heartbeat returned to direct table upsert")
if re.search(
    r'supabase\.table\("online_users"\).*?\.select\("telegram_id"\)',
    api_text,
    re.DOTALL,
):
    violations.append("Stage 10: superadmin still queries missing online_users.telegram_id")

for required in (
    "document.visibilityState === 'hidden'",
    "heartbeatInFlight",
    "visibilitychange",
    "clearInterval(heartbeatInterval)",
):
    if required not in index_text:
        violations.append(f"Stage 10 active-session heartbeat missing: {required}")

if not STAGE8_SQL.exists():
    violations.append("missing Stage 8 append-only audit migration")
else:
    stage8_sql = STAGE8_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "create table if not exists public.audit_logs",
        "alter table public.audit_logs enable row level security",
        "revoke all on table public.audit_logs from public, anon, authenticated",
        "create or replace function public.nevo_append_audit_log",
        "create trigger nevo_audit_logs_immutable",
        "before update or delete on public.audit_logs",
        "NEVO_ERROR:AUDIT_LOG_IMMUTABLE",
        "grant execute on function public.nevo_append_audit_log",
        "to service_role",
        "audit_logs_metadata_size_chk",
    ):
        if required not in stage8_sql:
            violations.append(f"Stage 8 SQL missing: {required}")

for required in (
    "def record_audit_event(",
    '"nevo_append_audit_log"',
    "_AUDIT_SENSITIVE_KEY_RE",
    "def _audit_ip_hash(request):",
    "audit_unavailable_response",
    'action="media.upload"',
    'action="media.delete"',
    'action="order.status_change"',
    'action="product.create"',
    'action="product.update"',
    'action="product.delete"',
    'action="shop.profile_update"',
    'action="shop.logo_update"',
    'action=f"seller.{action}"',
    '"mode": "append-only-service-rpc"',
    '"viewer": "superadmin-only"',
):
    if required not in api_text:
        violations.append(f"Stage 8 API audit integrity missing: {required}")

bot_text = BOT_PATH.read_text(encoding="utf-8", errors="replace")
for required in (
    "def record_bot_audit_event(",
    '"nevo_append_audit_log"',
    'action="seller.registration_submitted"',
    'action="seller.approve"',
    'action="seller.reject_delete"',
    'action="subscription.plan_changed"',
    'action="subscription.payment_applied"',
):
    if required not in bot_text:
        violations.append(f"Stage 8 bot audit integrity missing: {required}")

for forbidden in (
    '"p_phone"',
    '"p_address"',
    '"p_init_data"',
    '"p_token"',
    '"p_payment_charge_id"',
):
    if forbidden in api_text or forbidden in bot_text:
        violations.append(f"Stage 8 audit payload may expose sensitive field: {forbidden}")

for required in (
    'id="tab-audit"',
    "loadAuditLog",
    "AUDIT_ACTION_LABELS",
    "Записи неизменяемые",
    'data-tab="audit"',
):
    if required not in superadmin_text:
        violations.append(f"Stage 8 superadmin audit viewer missing: {required}")

if not STAGE9_SQL.exists():
    violations.append("missing Stage 9 verified media fingerprint migration")
else:
    stage9_sql = STAGE9_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "add column if not exists sha256 text",
        "add column if not exists width integer",
        "add column if not exists height integer",
        "add column if not exists duration_seconds",
        "media_assets_sha256_chk",
        "media_assets_verified_shape_chk",
        "sha256 ~ '^[0-9a-f]{64}$'",
        "when 'product_image' then",
        "mime_type = 'image/jpeg'",
        "width = 900",
        "height = 1200",
        "when 'shop_logo' then",
        "mime_type = 'image/png'",
        "width = 800",
        "height = 800",
        "when 'product_video' then",
        "mime_type = 'video/mp4'",
        "duration_seconds <= 30.5",
        "revoke all on table public.media_assets from public, anon, authenticated",
    ):
        if required not in stage9_sql:
            violations.append(f"Stage 9 SQL missing: {required}")

for required in (
    "def _inspect_uploaded_media(",
    "def _sha256_file(",
    'declared_mime != config["mime_type"]',
    '"sha256": media_metadata["sha256"]',
    '"width": media_metadata["width"]',
    '"height": media_metadata["height"]',
    '"duration_seconds": media_metadata["duration_seconds"]',
    "def _registered_owned_media_asset(",
    "def _download_verified_ai_image(",
    "allow_redirects=False",
    "auto_decompress=False",
    '"Accept-Encoding": "identity"',
    "_jpeg_dimensions(image_bytes) != (900, 1200)",
    "hmac.compare_digest(hashlib.sha256(image_bytes).hexdigest(), expected_hash)",
    "AI_DESCRIPTION_REQUEST_MAX_BYTES",
    "AI_PROVIDER_RESPONSE_MAX_BYTES",
    "def _read_json_body_limited(",
    "def _read_provider_json_limited(",
    '"upload_validation": "declared-mime+magic-bytes+exact-shape"',
    '"ai_source": "registered-owned-supabase-jpeg-only"',
    '"ai_download": "redirects-disabled+bounded-stream+integrity-check"',
):
    if required not in api_text:
        violations.append(f"Stage 9 API media integrity missing: {required}")

try:
    ai_body = api_text.split("async def generate_description(request):", 1)[1].split(
        "async def share_product", 1
    )[0]
except IndexError:
    ai_body = ""
    violations.append("bot/api.py: generate_description function boundary not found")

if 'content_type.startswith("image/")' in ai_body:
    violations.append("bot/api.py: Gemini still trusts a broad image/* response type")
if '.select("photo,photos")' in ai_body:
    violations.append("bot/api.py: Gemini still accepts legacy product URLs outside media registry")
if "session.get(photo_url" in ai_body:
    violations.append("bot/api.py: Gemini download bypasses the bounded verified image helper")

for required in (
    '"thinkingConfig": {"thinkingBudget": 0}',
    '"maxOutputTokens": 400',
    'finish_reason != "MAX_TOKENS"',
    'AI_INCOMPLETE_RESPONSE',
    'extract_candidate_text',
    'description_is_complete',
):
    if required not in ai_body:
        violations.append(f"Stage 9.1 Gemini completeness guard missing: {required}")

for required in (
    "const MEDIA_UPLOAD_RULES = Object.freeze({",
    "String(blob.type || '').toLowerCase() !== rule.mimeType",
    "blob.size > rule.maxBytes",
    "AI_PHOTO_REUPLOAD_REQUIRED",
    "timeoutMs: 45000",
    "AI_INCOMPLETE_RESPONSE",
):
    if required not in admin_text:
        violations.append(f"Stage 9 admin media guard missing: {required}")

for required in (
    "function getOrderedProductPhotoEntries",
    "function updateProductPhotoCoverBadge",
    "Обложка · AI",
    "const coverEntry = getOrderedProductPhotoEntries(preview)[0]",
    "Gemini всегда анализирует ровно первое фото",
    "photos = orderedPhotoEntries",
    "photo = photos[0] || null",
):
    if required not in admin_text:
        violations.append(f"Stage 9.2 cover-only Gemini rule missing: {required}")

for required in (
    'id="productDescription"',
    'id="productDescriptionText"',
    'id="productDescriptionToggle"',
    "descriptionText.textContent = productDescription",
    "descriptionText.scrollHeight > descriptionText.clientHeight + 2",
    "function toggleProductDescription()",
):
    if required not in index_text:
        violations.append(f"Stage 9.3 buyer product description missing: {required}")

for required in (
    "AI_COVER_REVERIFY_REQUIRED",
    "AI_COVER_REPLACE_REQUIRED",
    "2 или 3 законченных предложения",
    "ориентир 180-380 знаков",
    "160 <= len(value) <= 420",
):
    if required not in ai_body:
        violations.append(f"Stage 9.3 concise Gemini output guard missing: {required}")

for required in (
    "async function prepareExistingCoverForAI",
    "Подготавливаем старую обложку для AI",
    "preview._aiTemporaryMediaUrls",
    "AI_COVER_REVERIFY_REQUIRED",
):
    if required not in admin_text:
        violations.append(f"Stage 9.3 legacy cover recovery missing: {required}")

for required in (
    'id="productInfoTabs"',
    'data-product-info-tab="details"',
    'data-product-info-tab="delivery"',
    'data-product-info-tab="returns"',
    'data-product-info-panel="details"',
    'data-product-info-panel="delivery"',
    'data-product-info-panel="returns"',
    "function activateProductInfoTab(tabName)",
):
    if required not in index_text:
        violations.append(f"Stage 9.3 product info tabs missing: {required}")


for required in (
    "const PRODUCT_DETAIL_EXTRA_FIELDS = Object.freeze({",
    "audience: Object.freeze({",
    "men: 'Мужской'",
    "women: 'Женский'",
    "unisex: 'Унисекс'",
    "kids: 'Детский'",
    "function formatProductDetailExtraField(key, rawValue)",
    "if (!config || rawValue === null || rawValue === undefined)",
    "const detail = formatProductDetailExtraField(key, value);",
    "const seenDetailLabels = new Set();",
):
    if required not in index_text:
        violations.append(f"Stage 9.3.1 buyer detail localization missing: {required}")

if "rows.push([extraLabels[key] || key, value])" in index_text:
    violations.append("Stage 9.3.1: raw technical extra_fields keys are still buyer-visible")

# Every public route except the health probe must declare an endpoint-specific
# limiter in its handler. This guard prevents a future endpoint from silently
# bypassing the distributed limiter.
route_pairs = re.findall(
    r"""app\.router\.add_(?:post|get)\(\s*['"]([^'"]+)['"]\s*,\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)""",
    api_text,
)
for route, handler in route_pairs:
    if route in {"/health", "/health/live"}:
        continue
    match = re.search(
        rf"async def {re.escape(handler)}\(request\):(?P<body>.*?)(?=\nasync def |\napp = web\.Application|\Z)",
        api_text,
        re.DOTALL,
    )
    if not match or "check_rate_limit(" not in match.group("body"):
        violations.append(f"Stage 7 API route lacks a limiter: {route} -> {handler}")


# Stage 12.7 — compact profile + authenticated notification preferences
notification_sql_path = ROOT / "sql" / "20260802_stage12_7_buyer_notification_preferences.sql"
notification_sql_text = notification_sql_path.read_text(encoding="utf-8") if notification_sql_path.exists() else ""
if "async def notification_preferences(request):" not in api_text:
    violations.append("Stage 12.7 notification preference endpoint is missing")
if "buyer_notifications_enabled(buyer_telegram_id)" not in api_text:
    violations.append("Stage 12.7 buyer order confirmation does not honor notification preference")
if "enable row level security" not in notification_sql_text.lower():
    violations.append("Stage 12.7 notification preference RLS migration is missing")
if "revoke all on table public.buyer_notification_preferences from anon" not in notification_sql_text.lower():
    violations.append("Stage 12.7 browser roles retain notification preference table access")

if violations:
    print("SECURITY REGRESSION DETECTED", file=sys.stderr)
    for item in violations:
        print(f"- {item}", file=sys.stderr)
    raise SystemExit(1)

print(
    "Security regression check passed: backend-only data/media/reviews, atomic checkout, "
    "exact SKU/shared-pool inventory, per-item verified reviews, normalized completed-order statuses, atomic case-insensitive shop slugs, distributed PostgreSQL rate limits, trusted proxy identity, Retry-After responses, append-only sanitized audit logs, superadmin-only audit viewing, verified media fingerprints, bounded redirect-free Gemini image downloads, complete concise Gemini descriptions, cover-only AI image selection with legacy-cover recovery, buyer-visible clamped product descriptions, localized safe product details and product info tabs, verified service-only online presence with stale cleanup, interactive ratings, quick SKU editing, stable Telegram boot, cross-theme surfaces, restrained haptics, and Python deployment compile are enforced."
)
