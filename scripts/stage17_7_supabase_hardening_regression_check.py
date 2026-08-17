from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_REL = Path("sql/20260817_stage17_7_supabase_hardening_performance.sql")
MIGRATION = ROOT / MIGRATION_REL
RESIDUAL_MIGRATION_REL = Path("sql/20260817_stage17_7_1_supabase_residual_hardening.sql")
RESIDUAL_MIGRATION = ROOT / RESIDUAL_MIGRATION_REL
EXHAUSTIVE_MIGRATION_REL = Path("sql/20260817_stage17_7_2_exhaustive_supabase_hardening.sql")
EXHAUSTIVE_MIGRATION = ROOT / EXHAUSTIVE_MIGRATION_REL


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Stage 17.7 regression failed: {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def normalize_sql(value: str) -> str:
    value = re.sub(r"/\*.*?\*/", " ", value, flags=re.S)
    value = re.sub(r"--[^\n]*", " ", value)
    return re.sub(r"\s+", " ", value).strip().lower()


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


require(MIGRATION.exists(), "canonical Stage 17.7 migration is missing")
sql = read(MIGRATION)
normalized = normalize_sql(sql)

# Project-owned future objects must fail closed for browser roles. Supabase's
# platform-owned supabase_admin default ACL is intentionally not mutated here.
for marker in (
    "alter default privileges for role postgres in schema public revoke all privileges on tables from anon, authenticated;",
    "alter default privileges for role postgres in schema public revoke all privileges on sequences from anon, authenticated;",
    "alter default privileges for role postgres in schema public revoke execute on functions from anon, authenticated;",
    "revoke all privileges on table public.buyer_profiles from anon, authenticated;",
    "revoke all privileges on table public.seller_subscription_orders from anon, authenticated;",
    "revoke all privileges on table public.seller_payment_transactions from anon, authenticated;",
    "revoke all privileges on all sequences in schema public from anon, authenticated;",
):
    require(marker in normalized, f"privilege hardening marker missing: {marker}")

require(
    "alter default privileges for role supabase_admin" not in normalized,
    "migration must not attempt to mutate Supabase-managed supabase_admin defaults",
)

security_definer_functions = (
    "nevo_apply_subscription_payment",
    "nevo_create_checkout_reservation",
    "nevo_delete_verified_review",
    "nevo_enforce_order_status_transition",
    "nevo_guard_product_active_reservations",
    "nevo_recalculate_review_aggregates",
    "nevo_refresh_product_inventory",
    "nevo_release_expired_reservations",
    "nevo_replace_product_variants",
    "nevo_reviews_aggregate_trigger",
    "nevo_save_verified_review",
    "nevo_transition_order_status",
)
for function_name in security_definer_functions:
    require(
        f"alter function public.{function_name}" in normalized,
        f"SECURITY DEFINER hardening missing for {function_name}",
    )
require(
    normalized.count("set search_path = public, pg_temp;") >= len(security_definer_functions),
    "not every targeted SECURITY DEFINER function pins pg_temp after public",
)

for marker in (
    "delete from public.shop_subscriptions ss where not exists",
    "constraint shop_subscriptions_seller_id_fkey foreign key (seller_id) references public.sellers(id) on delete cascade",
    "create index if not exists products_seller_created_idx on public.products (seller_id, created_at desc);",
    "create index if not exists orders_seller_created_idx on public.orders (seller_id, created_at desc);",
    "create index if not exists orders_buyer_created_idx on public.orders (buyer_telegram_id, created_at desc);",
    "create index if not exists home_banners_media_asset_idx on public.home_banners (media_asset_id) where media_asset_id is not null;",
    "drop index if exists public.favorites_telegram_product_uidx;",
    "drop index if exists public.online_users_user_id_uidx;",
    "drop index if exists public.shop_subscriptions_telegram_seller_uidx;",
    "drop index if exists public.online_users_last_seen_idx;",
):
    require(marker in normalized, f"schema/performance marker missing: {marker}")

# Stage 17.7.1 closes the residual Supabase advisor findings found after the
# canonical Stage 17.7 migration was applied and verified in production.
require(RESIDUAL_MIGRATION.exists(), "Stage 17.7.1 residual migration is missing")
residual = normalize_sql(read(RESIDUAL_MIGRATION))
residual_functions = (
    "nevo_csv_canonical(text,text)",
    "nevo_csv_contains(text,text)",
    "nevo_order_status_code(text)",
    "nevo_status_confirms_reservation(text)",
    "nevo_status_is_cancelled(text)",
)
for signature in residual_functions:
    marker = f"alter function public.{signature} set search_path = public, pg_temp;"
    require(marker in residual, f"Stage 17.7.1 search_path hardening missing: {signature}")
require(
    "create index if not exists shop_subscriptions_seller_id_idx on public.shop_subscriptions (seller_id);" in residual,
    "Stage 17.7.1 shop_subscriptions seller_id covering index is missing",
)
require(
    not re.search(r"\bgrant\b.{0,500}\bto\s+(?:anon|authenticated)\b", residual),
    "Stage 17.7.1 must not grant database authority to browser roles",
)

# Stage 17.7.2 closes the exhaustive live-audit delta and installs a
# postgres-owner-only, fail-closed DDL guard for future DZ objects.
require(EXHAUSTIVE_MIGRATION.exists(), "Stage 17.7.2 exhaustive migration is missing")
exhaustive = normalize_sql(read(EXHAUSTIVE_MIGRATION))
for marker in (
    "alter view public.product_variant_catalog set (security_invoker = true);",
    "alter function public.dz_apply_subscription_order(uuid, timestamptz) set search_path = public, pg_temp;",
    'drop policy if exists "public_access 1ifhysk_0" on storage.objects;',
    "alter table public.sellers alter column telegram_id set not null;",
    "create unique index if not exists sellers_telegram_id_uidx on public.sellers (telegram_id);",
    "create index if not exists sellers_slug_lookup_idx on public.sellers (slug);",
    "create index if not exists product_events_product_type_idx on public.product_events (product_id, event_type);",
    "create schema if not exists private authorization postgres;",
    "create or replace function private.dz_harden_public_ddl() returns event_trigger",
    "security definer set search_path = pg_catalog",
    "create event trigger dz_harden_public_ddl_guard on ddl_command_end",
    "execute function private.dz_harden_public_ddl();",
):
    require(marker in exhaustive, f"Stage 17.7.2 hardening marker missing: {marker}")

for marker in (
    "'create table'",
    "'create table as'",
    "'select into'",
    "'create view'",
    "'create materialized view'",
    "'create sequence'",
    "'create function'",
    "'create procedure'",
):
    require(marker in exhaustive, f"Stage 17.7.2 DDL tag missing: {marker}")

require(
    exhaustive.count("'postgres'::regrole") >= 2,
    "Stage 17.7.2 guard must be limited to postgres-owned DZ objects",
)
require(
    "alter default privileges for role supabase_admin" not in exhaustive,
    "Stage 17.7.2 must not mutate Supabase-managed supabase_admin defaults",
)
require(
    not re.search(r"\bgrant\b.{0,500}\bto\s+(?:anon|authenticated)\b", exhaustive),
    "Stage 17.7.2 must not grant database authority to browser roles",
)

# The canonical migration's add-commit is the permanent security boundary.
# Every SQL file changed after that boundary is reviewed on every future run.
stage_commits = git(
    "log",
    "--diff-filter=A",
    "--format=%H",
    "--",
    MIGRATION_REL.as_posix(),
).splitlines()
require(stage_commits, "cannot locate Stage 17.7 migration creation commit")
stage_commit = stage_commits[-1].strip()
require(stage_commit, "Stage 17.7 migration creation commit is empty")

changed_output = git("diff", "--name-only", f"{stage_commit}..HEAD", "--", "sql/")
known_stage_migrations = {
    MIGRATION_REL.as_posix(),
    RESIDUAL_MIGRATION_REL.as_posix(),
    EXHAUSTIVE_MIGRATION_REL.as_posix(),
}
changed_sql = [
    ROOT / line.strip()
    for line in changed_output.splitlines()
    if line.strip().endswith(".sql") and line.strip() not in known_stage_migrations
]

for path in changed_sql:
    if not path.exists():
        continue
    future = normalize_sql(read(path))
    require(
        not re.search(r"\bgrant\b.{0,500}\bto\s+(?:anon|authenticated)\b", future),
        f"post-17.7 migration grants database authority to browser role: {path.relative_to(ROOT)}",
    )

    require(
        "disable row level security" not in future,
        f"post-17.7 migration disables RLS: {path.relative_to(ROOT)}",
    )
    require(
        "disable event trigger dz_harden_public_ddl_guard" not in future,
        f"post-17.7 migration disables the DDL guard: {path.relative_to(ROOT)}",
    )
    require(
        "reset (security_invoker)" not in future,
        f"post-17.7 migration removes view security_invoker: {path.relative_to(ROOT)}",
    )

    public_tables = re.findall(
        r"\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?public\.([a-z_][a-z0-9_]*)",
        future,
    )
    for table_name in public_tables:
        require(
            f"alter table public.{table_name} enable row level security" in future,
            f"post-17.7 public table lacks explicit RLS: {path.relative_to(ROOT)}::{table_name}",
        )

    function_starts = list(
        re.finditer(r"\bcreate\s+(?:or\s+replace\s+)?function\b", future)
    )
    for index, start in enumerate(function_starts):
        end = function_starts[index + 1].start() if index + 1 < len(function_starts) else len(future)
        block = future[start.start():end]
        if "security definer" in block:
            require(
                "set search_path" in block and "pg_temp" in block,
                f"post-17.7 SECURITY DEFINER does not pin pg_temp: {path.relative_to(ROOT)}",
            )

    for forbidden in (
        "drop index if exists public.products_seller_created_idx",
        "drop index public.products_seller_created_idx",
        "drop index if exists public.orders_seller_created_idx",
        "drop index public.orders_seller_created_idx",
        "drop index if exists public.orders_buyer_created_idx",
        "drop index public.orders_buyer_created_idx",
        "drop index if exists public.shop_subscriptions_seller_id_idx",
        "drop index public.shop_subscriptions_seller_id_idx",
        "drop constraint shop_subscriptions_seller_id_fkey",
        "drop index if exists public.sellers_telegram_id_uidx",
        "drop index public.sellers_telegram_id_uidx",
        "drop index if exists public.sellers_slug_lookup_idx",
        "drop index public.sellers_slug_lookup_idx",
        "drop index if exists public.product_events_product_type_idx",
        "drop index public.product_events_product_type_idx",
        "drop event trigger if exists dz_harden_public_ddl_guard",
        "drop event trigger dz_harden_public_ddl_guard",
        "favorites_telegram_product_uidx",
        "online_users_user_id_uidx",
        "shop_subscriptions_telegram_seller_uidx",
        "online_users_last_seen_idx",
    ):
        require(
            forbidden not in future,
            f"post-17.7 migration reopens retired/required schema path {forbidden}: {path.relative_to(ROOT)}",
        )

print("Stage 17.7 Supabase hardening regression: PASS")

