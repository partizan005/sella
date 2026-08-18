from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


migration = read("sql/20260818_stage_p2_7_seller_trial_lifecycle.sql")
backend = read("bot/seller_trial_lifecycle.py")
api_server = read("bot/api_server.py")
composition = read("webapp/js/frontend-composition.js")
trial_ui = read("webapp/js/dz-trial-control-plane.js")
trial_css = read("webapp/css/dz-trial-control-plane.css")
payment_core = read("sql/20260813_stage16_payment_core_apply_rpc.sql")
bot_runtime = read("bot/bot.py")
seller_bot = read("bot/dz_seller_bot.py")
payment_readiness = read("bot/dz_payment_readiness.py")

# Durable one-time trial state.
require(
    "create table if not exists public.seller_trial_settings" in migration,
    "trial settings table missing",
)
require(
    "create table if not exists public.seller_trial_grants" in migration,
    "trial grants table missing",
)
require(
    "telegram_id text not null unique" in migration,
    "trial reuse prevention must be keyed by durable Telegram identity",
)
require(
    "references public.sellers(id) on delete set null" in migration,
    "seller deletion must not erase trial history",
)
require(
    "auto_trial_enabled boolean not null default false" in migration,
    "automatic trial launch must default fail-closed",
)
require(
    "values ('default', false, 14, 60, 'basic', now(), 1)" in migration,
    "default control settings must remain disabled with approved 14/60 defaults",
)
require(
    "standard_trial_days between 1 and 90" in migration
    and "founding_trial_days between 1 and 180" in migration,
    "trial duration database bounds missing",
)
require(
    "standard_eligible_from timestamptz not null" in migration,
    "standard trial needs an explicit rollout eligibility boundary",
)

# Browser access is denied; service_role is the trusted authority.
for table_name in ("seller_trial_settings", "seller_trial_grants"):
    require(
        f"alter table public.{table_name} enable row level security" in migration,
        f"{table_name} RLS missing",
    )
    for role in ("public", "anon", "authenticated"):
        require(
            f"revoke all on table public.{table_name} from {role}" in migration,
            f"{table_name} must be unavailable to {role}",
        )

# Atomic activation and first-publish trigger.
require(
    "create or replace function public.dz_activate_seller_trial" in migration,
    "trial activation RPC missing",
)
require(
    "grant execute on function public.dz_activate_seller_trial" in migration
    and "to service_role" in migration,
    "trial activation RPC must be backend-only",
)
require(
    "security definer\nset search_path = public, pg_temp" in migration,
    "first-publish SECURITY DEFINER must pin pg_temp after public",
)
require(
    "TRIAL_ALREADY_GRANTED" in migration,
    "trial activation must be idempotent",
)
require(
    "EXISTING_ENTITLEMENT_ACTIVE" in migration,
    "trial activation must not overwrite active manual/paid entitlement",
)
require(
    "PAID_ACCESS_HISTORY" in migration
    and "seller_subscription_orders" in migration
    and "subscription_payments" in migration,
    "trial activation must reject sellers with paid access history",
)
require(
    "create trigger dz_products_first_publish_trial" in migration,
    "first publication trigger missing",
)
require(
    "after insert or update of extra_fields, seller_id" in migration,
    "trial trigger must observe product publication transitions",
)
require(
    "published_count <> 1" in migration,
    "automatic trial must activate only on the first published product",
)
require(
    "old_published is true" in migration,
    "ordinary edits to already-published products must not retrigger trial",
)
require(
    "Product publication must never be rolled back" in migration,
    "trial evaluation failure must not break product publishing",
)

# Existing paid lifecycle remains authoritative after a trial converts.
require(
    "lower(coalesce(seller_snapshot.plan, 'free')) = order_snapshot.plan" in payment_core,
    "paid order application must still extend a same-plan future entitlement",
)
require(
    "base_expiry := seller_snapshot.plan_expires_at at time zone 'UTC'" in payment_core,
    "paid Business after Business trial must extend from the trial expiry",
)

# Existing expiry worker remains the single downgrade mechanism.
require(
    "async def check_subscriptions()" in bot_runtime,
    "existing subscription lifecycle worker missing",
)
require(
    '"plan": "free"' in bot_runtime
    and "hide_products_over_limit" in bot_runtime
    and "subscription_expired_notified_at" in bot_runtime,
    "expiry must still downgrade to Start and hide only over-limit products",
)

# Control Plane boundary.
require(
    "def register_seller_trial_lifecycle" in backend,
    "trial Control Plane route registrar missing",
)
for route in (
    "/control/trials/get",
    "/control/trials/save",
    "/control/trials/sellers",
    "/control/trials/grant-founding",
):
    require(route in backend, f"missing trusted trial route: {route}")
require(
    "str(telegram_id) != str(api.ADMIN_CHAT_ID)" in backend,
    "trial Control Plane must verify superadmin server-side",
)
require(
    "seller_trial.settings.update" in backend
    and "seller_trial.founding_grant" in backend,
    "trial mutations must be audit logged",
)
require(
    "current.get(\"auto_trial_enabled\") is not True" in backend
    and 'update_payload["standard_eligible_from"] = now_iso' in backend,
    "enabling auto-trial must create a fresh eligibility boundary",
)
require(
    "from seller_trial_lifecycle import register_seller_trial_lifecycle" in api_server
    and "register_seller_trial_lifecycle(app)" in api_server,
    "trial Control Plane must be registered before aiohttp router freeze",
)

# Browser is UI-only and superadmin-only.
require(
    "DZ_TRIAL_CONTROL_BUILD = 'P2.7.0'" in composition,
    "trial frontend build marker missing",
)
require(
    "function loadDzTrialControlPlane()" in composition
    and "if (!isSuperadmin) return;" in composition,
    "trial UI must load only in superadmin",
)
require(
    "dz-trial-control-plane.js" in composition
    and "dz-trial-control-plane.css" in composition,
    "trial Control Plane assets not composed",
)
for route in (
    "/control/trials/get",
    "/control/trials/save",
    "/control/trials/sellers",
    "/control/trials/grant-founding",
):
    require(route in trial_ui, f"trial UI does not use expected API route: {route}")
for forbidden in (
    "createClient(",
    ".from(",
    "service_role",
    "SUPABASE_SECRET",
    "SUPABASE_SERVICE_ROLE",
    "X-MerchantId",
    "X-Secret",
):
    require(
        forbidden not in trial_ui,
        f"trial browser runtime contains forbidden authority/secret marker: {forbidden}",
    )
require(
    ".dz-trial-control-panel" in trial_css,
    "trial Control Plane styling missing",
)

# Bank-review payment surface remains frozen.
require(
    "SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server,
    "legacy subscription invoice route must remain fail-closed",
)
require(
    "Business · 9 990 ₽ · 30 дней" in seller_bot
    and "Pro · 19 990 ₽ · 30 дней" in seller_bot,
    "bank-visible DZ Seller tariffs changed unexpectedly",
)
require(
    "CHECKOUT_CALLBACKS" in payment_readiness
    and '"dz_checkout_business": ("Business", "9 990 ₽")' in payment_readiness
    and '"dz_checkout_pro": ("Pro", "19 990 ₽")' in payment_readiness,
    "payment-readiness public tariff boundary changed unexpectedly",
)

# Provider integrations are explicitly out of P2.7.
combined_new = "\n".join((migration, backend, composition, trial_ui))
for forbidden in (
    "app.platega.io",
    "starsov.com",
    "STARSOV_API_TOKEN",
    "X-MerchantId",
    "X-Secret",
):
    require(
        forbidden not in combined_new,
        f"P2.7 must not integrate a payment provider: {forbidden}",
    )

print("STAGE_P2_7_SELLER_SUBSCRIPTION_LIFECYCLE_OK")
