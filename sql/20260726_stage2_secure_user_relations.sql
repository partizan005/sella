-- NEVO security audit — Stage 2
-- Favorites and shop subscriptions become backend-only relations.
-- Run only after API 3C.9.0 and the matching frontend are deployed.

begin;

-- Remove malformed legacy rows before enforcing integrity.
delete from public.favorites
where telegram_id is null or product_id is null;

delete from public.shop_subscriptions
where telegram_id is null or seller_id is null;

-- Deduplicate legacy rows without assuming whether id is bigint or uuid.
delete from public.favorites older
using public.favorites newer
where older.ctid < newer.ctid
  and older.telegram_id = newer.telegram_id
  and older.product_id = newer.product_id;

delete from public.shop_subscriptions older
using public.shop_subscriptions newer
where older.ctid < newer.ctid
  and older.telegram_id = newer.telegram_id
  and older.seller_id = newer.seller_id;

alter table public.favorites
    alter column telegram_id set not null,
    alter column product_id set not null;

alter table public.shop_subscriptions
    alter column telegram_id set not null,
    alter column seller_id set not null;

create unique index if not exists favorites_telegram_product_uidx
    on public.favorites (telegram_id, product_id);

create unique index if not exists shop_subscriptions_telegram_seller_uidx
    on public.shop_subscriptions (telegram_id, seller_id);

-- The browser no longer needs direct access to these user-owned relations.
alter table public.favorites enable row level security;
alter table public.shop_subscriptions enable row level security;

-- Remove legacy browser policies regardless of their names.
do $$
declare
    policy_row record;
begin
    for policy_row in
        select schemaname, tablename, policyname
        from pg_policies
        where schemaname = 'public'
          and tablename in ('favorites', 'shop_subscriptions')
    loop
        execute format(
            'drop policy if exists %I on %I.%I',
            policy_row.policyname,
            policy_row.schemaname,
            policy_row.tablename
        );
    end loop;
end
$$;

revoke all on table public.favorites from anon, authenticated;
revoke all on table public.shop_subscriptions from anon, authenticated;

-- Timeweb API must use the Supabase service-role key from its environment.
grant select, insert, update, delete on table public.favorites to service_role;
grant select, insert, update, delete on table public.shop_subscriptions to service_role;

commit;
