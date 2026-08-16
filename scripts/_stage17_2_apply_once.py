from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "bot/api.py"
ADMIN = ROOT / "webapp/admin.html"
WORKFLOW = ROOT / ".github/workflows/nevo-regression.yml"
REGRESSION = ROOT / "scripts/stage17_2_seller_admin_authority_regression_check.py"
SELF = ROOT / "scripts/_stage17_2_apply_once.py"
TEMP_WORKFLOW = ROOT / ".github/workflows/stage17-2-apply-once.yml"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count}")
    return text.replace(old, new, 1)


# ---------------------------------------------------------------------------
# Backend: one server-authoritative seller product snapshot.
# ---------------------------------------------------------------------------
api = API.read_text(encoding="utf-8")
api = replace_once(
    api,
    'API_VERSION = "3C.20.7"',
    'API_VERSION = "3C.20.8"',
    "API version",
)

seller_products_fn = r'''async def seller_products(request):
    """Return the authenticated seller's products and exact SKU inventory.

    Frontend seller_id is only a routing hint. Telegram initData is verified and
    ownership is resolved on the trusted backend before any product query runs.
    """
    try:
        data = await request.json()
        telegram_id, auth_error = parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error:
            return web.json_response(
                {"ok": False, "error": "Auth required"},
                status=403,
            )

        seller, _ = resolve_seller_for_user(
            telegram_id,
            data.get("seller_id"),
        )
        if not seller:
            return web.json_response(
                {"ok": False, "error": "Seller not found"},
                status=403,
            )

        seller_id = seller["id"]
        if check_rate_limit(
            f"seller-products:{seller_id}",
            max_calls=60,
            window=60,
        ):
            return rate_limit_response()

        products_response = (
            supabase.table("products")
            .select("*")
            .eq("seller_id", seller_id)
            .order("created_at", desc=True)
            .execute()
        )
        products = [
            row
            for row in (products_response.data or [])
            if isinstance(row, dict)
        ]
        product_ids = [
            str(row.get("id"))
            for row in products
            if row.get("id") is not None
        ]
        variants = (
            _fetch_product_variant_rows(
                product_ids=product_ids,
                include_unassigned=True,
            )
            if product_ids
            else []
        )

        return web.json_response(
            {
                "ok": True,
                "products": products,
                "variants": variants,
                "api_version": API_VERSION,
            }
        )
    except Exception as error:
        print(f"[seller_products] error: {error}", flush=True)
        return web.json_response(
            {
                "ok": False,
                "error": "Seller products temporarily unavailable",
                "api_version": API_VERSION,
            },
            status=500,
        )


'''

api = replace_once(
    api,
    "async def seller_product_variants(request):\n",
    seller_products_fn + "async def seller_product_variants(request):\n",
    "seller_products function insertion",
)
api = replace_once(
    api,
    'app.router.add_post("/seller-product-variants", seller_product_variants)\n',
    'app.router.add_post("/seller-products", seller_products)\n'
    'app.router.add_route(\'OPTIONS\', \'/seller-products\', lambda r: web.Response())\n'
    'app.router.add_post("/seller-product-variants", seller_product_variants)\n',
    "seller-products route insertion",
)
API.write_text(api, encoding="utf-8")


# ---------------------------------------------------------------------------
# Standalone seller admin: remove direct browser Supabase dependency.
# ---------------------------------------------------------------------------
admin = ADMIN.read_text(encoding="utf-8")
admin = replace_once(
    admin,
    '    <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.39.0/dist/umd/supabase.min.js"></script>\n',
    "",
    "admin Supabase CDN removal",
)
admin = replace_once(
    admin,
    "        const { createClient } = window.supabase;\n"
    "        const db = createClient(SUPABASE_URL, SUPABASE_KEY);\n",
    "",
    "admin direct Supabase client removal",
)

new_load_products = r'''async function loadProducts() {
    if (!currentSeller) await loadCurrentSeller();

    if (!currentSeller) {
        document.getElementById('productsList').innerHTML = '<div class="empty">Нет доступа</div>';
        return;
    }

    let result;
    try {
        const response = await apiFetch('/seller-products', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            timeoutMs: 12000,
            body: JSON.stringify({
                init_data: getTelegramInitData(),
                seller_id: currentSeller.id
            })
        });
        result = await parseApiResponseJson(response);
        if (!response.ok || !result?.ok) {
            throw new Error(result?.error || `Products HTTP ${response.status}`);
        }
    } catch (error) {
        console.warn('secure seller products load failed:', error);
        document.getElementById('productsList').innerHTML = '<div class="empty">Не удалось загрузить товары</div>';
        return;
    }

    const productRows = Array.isArray(result.products) ? result.products : [];
    const variantRows = Array.isArray(result.variants) ? result.variants : [];
    const variantsByProduct = new Map();
    variantRows.forEach(variant => {
        const key = String(variant.product_id);
        if (!variantsByProduct.has(key)) variantsByProduct.set(key, []);
        variantsByProduct.get(key).push(variant);
    });
    allProducts = productRows.map(product => ({
        ...product,
        variants: variantsByProduct.get(String(product.id)) || [],
        _variantsLoaded: true
    }));

    const plan = currentSeller?.plan || 'free';
    const limits = { free: 5, basic: 30, pro: Infinity, vip: Infinity };
    const limit = limits[plan] || 5;
    const count = allProducts.length;
    const counter = document.getElementById('productsCounter');

    if (counter) {
        counter.textContent = limit === Infinity
            ? `${count} товаров`
            : `${count} / ${limit} товаров`;
    }

    renderAdminProductsView();
    updateAdminDashboardProductMetrics();

    await loadProductStats(allProducts.map(product => product.id));

    const brands = [...new Set(allProducts.map(product => product.brand).filter(Boolean))];
    const datalist = document.getElementById('brandsList');
    if (datalist) {
        datalist.innerHTML = brands.map(brand => `<option value="${escHtml(brand)}">`).join('');
    }
}

function renderProducts(items) {'''

pattern = re.compile(
    r"async function loadProducts\(\) \{.*?\n\}\n\nfunction renderProducts\(items\) \{",
    re.S,
)
admin, count = pattern.subn(new_load_products, admin, count=1)
if count != 1:
    raise RuntimeError(
        f"admin loadProducts replacement: expected exactly one match, found {count}"
    )
ADMIN.write_text(admin, encoding="utf-8")


# ---------------------------------------------------------------------------
# Permanent regression guard.
# ---------------------------------------------------------------------------
regression = r'''import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_PATH = ROOT / "bot/api.py"
ADMIN_PATH = ROOT / "webapp/admin.html"
CONFIG_PATH = ROOT / "webapp/js/config.js"

api = API_PATH.read_text(encoding="utf-8")
admin = ADMIN_PATH.read_text(encoding="utf-8")
config = CONFIG_PATH.read_text(encoding="utf-8")
api_tree = ast.parse(api, filename=str(API_PATH))
violations = []


def need(value, message):
    if not value:
        violations.append(message)


def find_async(tree, name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


# Standalone seller admin must not talk to Supabase directly.
need("@supabase/supabase-js" not in admin, "seller admin still loads Supabase JS")
need("window.supabase" not in admin, "seller admin still references browser Supabase")
need("createClient(" not in admin, "seller admin still creates a Supabase client")
need("db.from(" not in admin, "seller admin still performs direct database reads")
need(".from('products')" not in admin and '.from("products")' not in admin, "seller admin still reads products directly")

# Public shared config remains publishable-only; do not replace it with a secret.
need("sb_publishable_" in config, "shared browser config lost publishable Supabase key")
need("service_role" not in config.lower(), "service-role material must never enter browser config")
need("sb_secret_" not in config, "Supabase secret key must never enter browser config")

# Product list now comes from one trusted backend snapshot.
need("apiFetch('/seller-products'" in admin, "seller admin does not use trusted /seller-products")
need("result.products" in admin, "seller admin does not consume backend product rows")
need("result.variants" in admin, "seller admin does not consume backend SKU rows")
need("/seller-product-variants" not in admin, "seller admin still performs a second SKU ownership read")

seller_products = find_async(api_tree, "seller_products")
need(seller_products is not None, "seller_products() backend handler missing")
if seller_products is not None:
    source = ast.get_source_segment(api, seller_products) or ""
    for required, message in (
        ("parse_and_verify_init_data", "seller_products must verify Telegram initData"),
        ("resolve_seller_for_user", "seller_products must resolve seller authority server-side"),
        ('supabase.table("products")', "seller_products must query products on trusted backend"),
        ('.eq("seller_id", seller_id)', "seller_products must scope products to resolved seller"),
        ("_fetch_product_variant_rows", "seller_products must return exact SKU rows"),
        ("include_unassigned=True", "seller_products must preserve legacy unassigned inventory"),
        ('"products": products', "seller_products response missing products"),
        ('"variants": variants', "seller_products response missing variants"),
    ):
        need(required in source, message)

need('app.router.add_post("/seller-products", seller_products)' in api, "seller-products route missing")
need("seller_id = seller[\"id\"]" in api, "resolved seller id is not authoritative")

# Existing secure write/read surfaces remain present; this Stage must not regress them.
for route in (
    "/add-product",
    "/update-product",
    "/delete-product",
    "/seller-product-variants",
    "/seller-analytics",
    "/seller-orders",
    "/verify-seller",
):
    need(route in api, f"existing seller backend route regressed: {route}")

if violations:
    print("STAGE17_2_SELLER_ADMIN_AUTHORITY: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE17_2_SELLER_ADMIN_AUTHORITY_OK: standalone seller admin has no direct "
    "Supabase dependency; Telegram-authenticated backend resolves seller ownership "
    "and returns products plus exact SKU inventory in one trusted snapshot."
)
'''
REGRESSION.write_text(regression, encoding="utf-8")


# ---------------------------------------------------------------------------
# CI: compile and execute the permanent gate.
# ---------------------------------------------------------------------------
workflow = WORKFLOW.read_text(encoding="utf-8")
workflow = replace_once(
    workflow,
    "            scripts/stage_p2_3_2_seller_webhook_regression_check.py \\\n"
    "            scripts/stage17_1_legacy_payment_kill_switch_regression_check.py\n",
    "            scripts/stage_p2_3_2_seller_webhook_regression_check.py \\\n"
    "            scripts/stage17_1_legacy_payment_kill_switch_regression_check.py \\\n"
    "            scripts/stage17_2_seller_admin_authority_regression_check.py\n",
    "CI py_compile insertion",
)
workflow = replace_once(
    workflow,
    "      - name: Stage 17.1 legacy payment kill switch regression\n"
    "        run: python scripts/stage17_1_legacy_payment_kill_switch_regression_check.py\n",
    "      - name: Stage 17.1 legacy payment kill switch regression\n"
    "        run: python scripts/stage17_1_legacy_payment_kill_switch_regression_check.py\n\n"
    "      - name: Stage 17.2 seller admin authority regression\n"
    "        run: python scripts/stage17_2_seller_admin_authority_regression_check.py\n",
    "CI Stage 17.2 step insertion",
)
WORKFLOW.write_text(workflow, encoding="utf-8")


# The one-shot patch machinery must not survive in the final branch diff.
if TEMP_WORKFLOW.exists():
    TEMP_WORKFLOW.unlink()
if SELF.exists():
    SELF.unlink()

print("STAGE17_2_APPLY_OK")
