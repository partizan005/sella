import ast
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
    matches = [node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == name]
    return matches[0] if len(matches) == 1 else None


need("@supabase/supabase-js" not in admin, "seller admin still loads Supabase JS")
need("window.supabase" not in admin, "seller admin still references browser Supabase")
need("createClient(" not in admin, "seller admin still creates a Supabase client")
need("db.from(" not in admin, "seller admin still performs direct database reads")
need(".from('products')" not in admin and '.from("products")' not in admin, "seller admin still reads products directly")

need("sb_publishable_" in config, "shared browser config lost publishable Supabase key")
need("service_role" not in config.lower(), "service-role material must never enter browser config")
need("sb_secret_" not in config, "Supabase secret key must never enter browser config")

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
for route in ("/add-product", "/update-product", "/delete-product", "/seller-product-variants", "/seller-analytics", "/seller-orders", "/verify-seller"):
    need(route in api, f"existing seller backend route regressed: {route}")

if violations:
    print("STAGE17_2_SELLER_ADMIN_AUTHORITY: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print("STAGE17_2_SELLER_ADMIN_AUTHORITY_OK: standalone seller admin has no direct Supabase dependency; Telegram-authenticated backend resolves seller ownership and returns products plus exact SKU inventory in one trusted snapshot.")
