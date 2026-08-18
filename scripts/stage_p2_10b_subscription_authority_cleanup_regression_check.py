from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


base_trial_sql = read("sql/20260818_stage_p2_7_seller_trial_lifecycle.sql")
hardening_sql = read("sql/20260818_stage_p2_10b_trial_entitlement_guard.sql")
payment_guard = read("bot/dz_payment_readiness.py")
bot_entrypoint = read("bot/dz_bot_entrypoint.py")
legacy_payment_regression = read("scripts/stage17_1_legacy_payment_kill_switch_regression_check.py")

# P2.7 must remain fail closed until explicitly enabled after release approval.
require(
    "auto_trial_enabled boolean not null default false" in base_trial_sql,
    "P2.7 automatic trial must remain disabled by default",
)
require(
    "values ('default', false, 14, 60, 'basic'" in base_trial_sql,
    "P2.7 default settings row must keep automatic trial disabled",
)

# P2.10B protects any non-free entitlement with no expiry before trial writes.
require(
    "EXISTING_ENTITLEMENT_INDEFINITE" in hardening_sql,
    "indefinite non-free entitlements must have an explicit fail-closed code",
)
require(
    "lower(coalesce(seller_snapshot.plan, 'free')) <> 'free'" in hardening_sql,
    "indefinite guard must apply to every non-free plan, including legacy VIP",
)
require(
    "seller_snapshot.plan_expires_at is null" in hardening_sql,
    "indefinite guard must explicitly test NULL expiry",
)

guard_pos = hardening_sql.index("EXISTING_ENTITLEMENT_INDEFINITE")
grant_pos = hardening_sql.index("insert into public.seller_trial_grants")
seller_update_pos = hardening_sql.index("update public.sellers")
require(
    guard_pos < grant_pos < seller_update_pos,
    "indefinite entitlement guard must run before grant insert and seller mutation",
)

# Existing timed entitlement + paid-history guards remain mandatory.
require(
    "EXISTING_ENTITLEMENT_ACTIVE" in hardening_sql,
    "future timed non-free entitlements must remain protected",
)
require(
    "public.seller_subscription_orders" in hardening_sql
    and "status in ('paid', 'applied')" in hardening_sql,
    "current provider payment history must block trial reuse",
)
require(
    "public.subscription_payments" in hardening_sql
    and "legacy_payment.status = 'applied'" in hardening_sql,
    "legacy applied payment history must block trial reuse",
)

# Keep database authority locked to service_role and hardened search_path.
require(
    "security invoker" in hardening_sql.lower(),
    "trial activation must not gain SECURITY DEFINER authority",
)
require(
    "set search_path = public, pg_temp" in hardening_sql,
    "trial activation must keep hardened search_path",
)
for role in ("public", "anon", "authenticated"):
    require(
        f"revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from {role};"
        in hardening_sql,
        f"trial activation execute must remain revoked from {role}",
    )
require(
    "grant execute on function public.dz_activate_seller_trial(bigint, text, timestamptz) to service_role;"
    in hardening_sql,
    "trial activation execute must remain service-role only",
)

# Correct the P2.10 audit assumption: Stage 17.1 already closes legacy Stars.
require(
    "event.successful_payment is not None" in payment_guard,
    "legacy Stars successful_payment must remain intercepted",
)
require(
    "runtime.dp.pre_checkout_query.outer_middleware(_PreCheckoutKillSwitchMiddleware())"
    in payment_guard,
    "legacy Stars pre-checkout must remain intercepted",
)
require(
    "runtime.dp.message.outer_middleware(_MessageReadinessMiddleware())" in payment_guard,
    "successful_payment guard must remain an outer middleware",
)
require(
    bot_entrypoint.index("install_payment_readiness(bot_runtime)")
    < bot_entrypoint.index("asyncio.run(bot_runtime.main())"),
    "payment readiness boundary must install before polling starts",
)
require(
    "legacy successful payment must fail closed before the old activation handler"
    in legacy_payment_regression,
    "Stage 17.1 permanent regression contract must remain present",
)

# This Stage must not normalize existing seller rows in bulk.
for forbidden in (
    "update public.sellers set plan",
    "delete from public.sellers",
    "truncate public.sellers",
):
    require(
        forbidden not in hardening_sql.lower(),
        f"P2.10B must not perform legacy seller normalization: {forbidden}",
    )

print("STAGE_P2_10B_SUBSCRIPTION_AUTHORITY_CLEANUP_OK")
