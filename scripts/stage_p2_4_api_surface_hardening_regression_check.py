import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
API_PATH = ROOT / "bot/api.py"
BOT_PATH = ROOT / "bot/bot.py"
SELLER_WORKSPACE_PATH = ROOT / "bot/seller_workspace.py"
QUOTA_SQL_PATH = ROOT / "sql/20260818_stage_p2_4_atomic_product_quota.sql"
MEDIA_QUOTA_SQL_PATH = ROOT / "sql/20260818_stage_p2_4_atomic_media_quota.sql"
RESERVATION_QUOTA_SQL_PATH = (
    ROOT / "sql/20260818_stage_p2_4_buyer_reservation_quota.sql"
)
WORKFLOW_PATH = ROOT / ".github/workflows/dz-regression.yml"

api = API_PATH.read_text(encoding="utf-8")
bot = BOT_PATH.read_text(encoding="utf-8")
seller_workspace = SELLER_WORKSPACE_PATH.read_text(encoding="utf-8")
quota_sql = QUOTA_SQL_PATH.read_text(encoding="utf-8")
media_quota_sql = MEDIA_QUOTA_SQL_PATH.read_text(encoding="utf-8")
reservation_quota_sql = RESERVATION_QUOTA_SQL_PATH.read_text(encoding="utf-8")
workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
ast.parse(api, filename=str(API_PATH))
ast.parse(bot, filename=str(BOT_PATH))
ast.parse(seller_workspace, filename=str(SELLER_WORKSPACE_PATH))

violations = []


def need(value, message):
    if not value:
        violations.append(message)


# api.py keeps a large global transport ceiling only for the authenticated,
# streaming media route. Every JSON/control write is bounded before its handler
# can call request.json(), including a fail-closed rule for chunked requests.
for marker in (
    "DEFAULT_REQUEST_BODY_MAX_BYTES = 256 * 1024",
    '"/media/upload",',
    '"/control/media/upload",',
    "async def bounded_request_body_middleware(request, handler):",
    "request.can_read_body and content_length is None",
    '"code": "LENGTH_REQUIRED"',
    "content_length > DEFAULT_REQUEST_BODY_MAX_BYTES",
    '"code": "REQUEST_TOO_LARGE"',
    'f"preauth-body:{client_ip(request)}"',
    "middlewares=[cors_middleware, bounded_request_body_middleware]",
):
    need(marker in api, f"bounded request-body marker missing: {marker}")
need(
    api.index("async def bounded_request_body_middleware")
    < api.index("app = web.Application("),
    "request-body middleware is declared after app construction",
)

# The emergency in-process rate limiter must remain bounded even when the
# distributed Supabase rate-limit RPC is unavailable.
for marker in (
    "_local_rate_limit = OrderedDict()",
    "LOCAL_RATE_LIMIT_MAX_BUCKETS = 10_000",
    "_local_rate_limit.move_to_end(key)",
    "_local_rate_limit.popitem(last=False)",
):
    need(marker in api, f"bounded fallback limiter marker missing: {marker}")

# Buyer catalog rows are reduced to published products owned by active sellers
# before variants or seller metadata are serialized.
for marker in (
    "def _public_seller_is_available(row):",
    "def _public_product_is_published(row):",
    '.eq("active", True)',
    '.eq("status", "active")',
    "if _public_product_is_published(row)",
    'if str(product.get("seller_id")) in sellers_by_id',
):
    need(marker in api, f"public catalog visibility marker missing: {marker}")

catalog = api[api.index("async def public_catalog"):api.index("async def session_context")]
need(
    catalog.index("products = [\n            product")
    < catalog.index("_fetch_product_variant_rows("),
    "catalog filters inactive sellers after fetching public variants",
)
share_product = api[api.index("async def share_product"):api.index("async def share_shop")]
share_shop = api[api.index("async def share_shop"):api.index("async def get_seller_profile")]
for marker in (
    're.fullmatch(r"[1-9][0-9]{0,19}\", product_id)',
    "seller_id, extra_fields, sellers(shop_name,active,status)",
    "not _public_product_is_published(product)",
    'not _public_seller_is_available(product.get("sellers"))',
):
    need(marker in share_product, f"HTML product share visibility marker missing: {marker}")
for marker in (
    're.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}\", slug)',
    '"shop_name, description, logo, slug, instagram, active, status"',
    '.eq("active", True)',
    '.eq("status", "active")',
    "not _public_seller_is_available(shop)",
):
    need(marker in share_shop, f"HTML shop share visibility marker missing: {marker}")
public_reviews = api[api.index("async def public_reviews"):api.index("def _touch_online_user_sync")]
for marker in (
    '"sellers(active,status)"',
    "not _public_product_is_published(product)",
    'not _public_seller_is_available(product.get("sellers"))',
    "product_ids = visible_product_ids",
    '.select("id,rating_avg,reviews_count,active,status")',
    '.eq("active", True)',
    '.eq("status", "active")',
    "_public_seller_is_available(seller_result.data[0])",
):
    need(marker in public_reviews, f"public review visibility marker missing: {marker}")
need(
    public_reviews.index("product_ids = visible_product_ids")
    < public_reviews.index("single_product_id ="),
    "review content is queried before hidden products are removed",
)

# Dynamic analytics dimensions are normalized and sit behind a coarser stable
# identity ceiling, preventing unbounded local bucket creation during outages.
track = api[api.index("async def track_product_event"):api.index("async def seller_products")]
for marker in (
    'product_id = str(data.get("product_id") or "").strip()',
    're.fullmatch(r"[A-Za-z0-9_-]{1,128}\", product_id)',
    'f"event-user:{telegram_id}"',
):
    need(marker in track, f"event rate-key hardening marker missing: {marker}")
need(
    track.index('f"event-user:{telegram_id}"') < track.index("rate_key = f\"event:"),
    "dynamic event bucket is consumed before the stable user ceiling",
)

# api_server.py intentionally retains the compatibility registration call; the
# module must detect api.py's canonical route and return before adding a second
# POST /seller-products route that aiohttp would reject at startup.
for marker in (
    "for route in app.router.routes():",
    'getattr(resource, "canonical", None) == "/seller-products"',
    'route.method == "POST"',
):
    need(marker in seller_workspace, f"idempotent route marker missing: {marker}")
need(
    seller_workspace.index("for route in app.router.routes():")
    < seller_workspace.index('app.router.add_post("/seller-products"'),
    "duplicate seller-workspace route is checked after registration",
)

# Contact deep links and callbacks never become a raw arbitrary Telegram relay:
# the target is numeric, resolves to an active canonical seller at every state
# transition, and buyer-originated deliveries have a bounded in-memory quota.
for marker in (
    "def _contact_relay_rate_limited(buyer_id):",
    "CONTACT_RELAY_MAX_MESSAGES = 5",
    "CONTACT_RELAY_MAX_BUCKETS = 5_000",
    're.fullmatch(r"[1-9][0-9]{4,19}\", seller_telegram_id)',
    're.fullmatch(r"[1-9][0-9]{4,19}\", seller_id)',
    "seller.get(\"active\") is not True",
    '_contact_relay_rate_limited(message.from_user.id)',
):
    need(marker in bot, f"contact relay hardening marker missing: {marker}")
contact_start = bot[bot.index("if message.text and 'contact_' in message.text:"):]
need(
    contact_start.index("get_canonical_seller(")
    < contact_start.index("callback_data=f\"msg_seller_"),
    "contact deep link emits a relay callback before seller validation",
)
forward = bot[bot.index("async def forward_to_seller"):bot.index("async def reply_buyer_start")]
need(
    forward.index("get_canonical_seller(") < forward.index("await bot.send_message("),
    "contact relay does not revalidate the seller before delivery",
)

# Telegram share/deep links enforce the same publication and seller-activity
# boundary as /public-catalog before disclosing shop or product metadata.
shop_deep_link = bot[
    bot.index("if message.text and 'shop_' in message.text:"):
    bot.index("if message.text and 'product_' in message.text:")
]
product_deep_link_start = bot.index("if message.text and 'product_' in message.text:")
product_deep_link = bot[
    product_deep_link_start:
    bot.index(
        "seller, seller_rows = get_canonical_seller(message.from_user.id)",
        product_deep_link_start,
    )
]
for marker in (
    're.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}\", slug)',
    '.eq("active", True)',
    '.eq("status", "active")',
):
    need(marker in shop_deep_link, f"shop deep-link visibility marker missing: {marker}")
for marker in (
    're.fullmatch(r"[1-9][0-9]{0,19}\", product_id)',
    '.select("id,name,price,brand,seller_id,extra_fields")',
    'extra_fields.get("is_published") is not False',
    '.eq("active", True)',
    '.eq("status", "active")',
):
    need(marker in product_deep_link, f"product deep-link visibility marker missing: {marker}")
need(
    product_deep_link.index('extra_fields.get("is_published") is not False')
    < product_deep_link.index("product_url = build_marketplace_url"),
    "product deep link discloses metadata before publication validation",
)

# Product counts and draft-to-published transitions are serialized in Postgres,
# where every service-role writer is covered. Python's pre-check remains only a
# fast friendly rejection; the trigger is authoritative under concurrency.
for marker in (
    "create or replace function public.nevo_enforce_product_plan_quota()",
    "security definer",
    "set search_path = public, pg_temp",
    "pg_advisory_xact_lock(",
    "hashtextextended('nevo-product-quota:' || new.seller_id::text, 0)",
    "if tg_op = 'INSERT' then",
    "if v_will_be_published and not v_was_published then",
    "NEVO_ERROR:PRODUCT_PLAN_LIMIT:",
    "create trigger nevo_enforce_product_plan_quota_trigger",
    "before insert or update of seller_id, extra_fields",
    "revoke all on function public.nevo_enforce_product_plan_quota() from public",
):
    need(marker.lower() in quota_sql.lower(), f"atomic product quota marker missing: {marker}")
for marker in (
    "def _product_plan_limit_from_error(error):",
    '"code": "PRODUCT_PLAN_LIMIT"',
):
    need(marker in api, f"product quota API mapping marker missing: {marker}")

# Media registration uses the same per-seller serialization pattern after the
# object upload. If a concurrent request loses the quota race, the API deletes
# that just-uploaded object and never leaves an unregistered storage leak.
for marker in (
    "create or replace function public.nevo_register_media_asset(",
    "security definer",
    "set search_path = public, pg_temp",
    "pg_advisory_xact_lock(",
    "hashtextextended('nevo-media-quota:' || p_seller_id, 0)",
    "MEDIA_DAILY_LIMIT",
    "MEDIA_TOTAL_LIMIT",
    "insert into public.media_assets",
    "grant execute on function public.nevo_register_media_asset(",
):
    need(marker.lower() in media_quota_sql.lower(), f"atomic media quota marker missing: {marker}")
media_upload = api[api.index("async def media_upload"):api.index("async def media_delete")]
for marker in (
    '"nevo_register_media_asset"',
    '"p_daily_limit_bytes": SELLER_MEDIA_DAILY_MAX_BYTES',
    '"p_total_limit_bytes": SELLER_MEDIA_TOTAL_MAX_BYTES',
    'await _remove_storage_object(config["bucket"], object_path)',
    'registration.get("asset_id")',
):
    need(marker in media_upload, f"atomic media registration marker missing: {marker}")
need(
    '.table("media_assets")\n                .insert(' not in media_upload,
    "media upload still bypasses the atomic registration RPC",
)

# A verified Telegram identity cannot use fresh checkout UUIDs to monopolize
# inventory for a full reservation window. The orders trigger serializes every
# buyer, counts distinct active checkouts and their quantities, and rejects the
# transaction before its stock changes can commit.
for marker in (
    "create or replace function public.nevo_guard_buyer_active_reservation_quota()",
    "security definer",
    "set search_path = public, pg_temp",
    "pg_advisory_xact_lock(",
    "'nevo-buyer-reservation:' || trim(new.buyer_telegram_id)",
    "count(distinct o.checkout_id)",
    "not v_same_checkout_exists and v_active_checkouts >= 3",
    "v_active_units + v_new_units > 50",
    "NEVO_ERROR:BUYER_ACTIVE_RESERVATION_LIMIT:3",
    "NEVO_ERROR:BUYER_ACTIVE_RESERVED_UNITS_LIMIT:50",
    "create trigger nevo_guard_buyer_active_reservation_quota_trigger",
    "before insert on public.orders",
    "orders_buyer_active_reservation_idx",
):
    need(
        marker.lower() in reservation_quota_sql.lower(),
        f"atomic buyer reservation quota marker missing: {marker}",
    )
for marker in (
    '"BUYER_ACTIVE_RESERVATION_LIMIT": (',
    '"BUYER_ACTIVE_RESERVED_UNITS_LIMIT": (',
):
    need(marker in api, f"buyer reservation API mapping marker missing: {marker}")

for marker in (
    "scripts/stage_p2_4_api_surface_hardening_regression_check.py",
    "Stage P2.4 API surface hardening regression",
):
    need(marker in workflow, f"CI marker missing: {marker}")

if violations:
    print("STAGE_P2_4_API_SURFACE_HARDENING: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_4_API_SURFACE_HARDENING_OK: non-media request bodies are "
    "pre-handler bounded, fallback rate buckets are capped, buyer catalog "
    "visibility is fail-closed, analytics keys are normalized, seller "
    "workspace registration is idempotent, and product, media, and buyer "
    "reservation quotas are database-authoritative."
)
