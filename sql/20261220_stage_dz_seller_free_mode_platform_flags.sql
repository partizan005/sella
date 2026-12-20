-- DZ seller free mode — single server-owned switch and effective entitlement.
-- The backend reads the switch through public.seller_effective_entitlement().

begin;

create table if not exists public.platform_flags (
    flag_key text primary key,
    enabled boolean not null default false,
    free_mode_ended_at timestamptz,
    ai_daily_limit_per_seller integer not null default 20,
    ai_daily_global_limit integer not null default 1000,
    updated_at timestamptz not null default clock_timestamp(),
    updated_by text not null default 'system',
    constraint platform_flags_key_chk check (flag_key in ('seller_free_mode')),
    constraint platform_flags_ai_seller_limit_chk
        check (ai_daily_limit_per_seller between 0 and 1000),
    constraint platform_flags_ai_global_limit_chk
        check (ai_daily_global_limit between 0 and 1000000),
    constraint platform_flags_updated_by_chk
        check (updated_by = 'system' or updated_by ~ '^[0-9]{1,32}$')
);

insert into public.platform_flags (
    flag_key,
    enabled,
    ai_daily_limit_per_seller,
    ai_daily_global_limit,
    updated_by
)
values ('seller_free_mode', false, 20, 1000, 'system')
on conflict (flag_key) do update
   set ai_daily_limit_per_seller = excluded.ai_daily_limit_per_seller,
       ai_daily_global_limit = excluded.ai_daily_global_limit,
       updated_at = clock_timestamp()
 where platform_flags.ai_daily_limit_per_seller = 10
   and platform_flags.ai_daily_global_limit = 100;

alter table public.platform_flags
    alter column ai_daily_limit_per_seller set default 20,
    alter column ai_daily_global_limit set default 1000;

alter table public.platform_flags enable row level security;
revoke all on table public.platform_flags from public, anon, authenticated;
revoke all on table public.platform_flags from service_role;
grant select on table public.platform_flags to service_role;

alter table public.products
    add column if not exists launch_protected boolean not null default false;

create index if not exists products_seller_launch_protected_idx
    on public.products (seller_id, created_at desc)
    where launch_protected = true;

create or replace function public.seller_free_mode_enabled()
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select coalesce(
        (select f.enabled from public.platform_flags f where f.flag_key = 'seller_free_mode'),
        false
    );
$$;

revoke all on function public.seller_free_mode_enabled() from public, anon, authenticated;
grant execute on function public.seller_free_mode_enabled() to service_role;

create or replace function public.seller_effective_entitlement(p_seller_id bigint)
returns table (
    free_mode boolean,
    effective_plan text,
    product_limit integer,
    ai_enabled boolean,
    ai_daily_limit integer
)
language plpgsql
stable
security definer
set search_path = public, pg_temp
as $$
declare
    v_flag public.platform_flags%rowtype;
    v_plan text;
    v_expires_at timestamp without time zone;
    v_status text;
    v_active boolean;
    v_is_active boolean;
    v_free boolean;
    v_effective_plan text;
    v_limit integer;
    v_ai boolean;
    v_ai_daily integer;
begin
    if p_seller_id is null then
        raise exception 'NEVO_ERROR:PRODUCT_SELLER_REQUIRED'
            using errcode = 'P0001';
    end if;

    select * into v_flag
      from public.platform_flags
     where flag_key = 'seller_free_mode';
    v_free := coalesce(v_flag.enabled, false);

    select lower(coalesce(s.plan, 'free')), s.plan_expires_at,
           lower(btrim(coalesce(s.status, ''))), s.active is true
      into v_plan, v_expires_at, v_status, v_active
      from public.sellers s
     where s.id = p_seller_id;

    if not found then
        raise exception 'NEVO_ERROR:SELLER_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_plan not in ('free', 'basic', 'pro', 'vip') then
        v_plan := 'free';
    end if;
    if v_plan <> 'free'
       and v_expires_at is not null
       and v_expires_at <= timezone('UTC', now()) then
        v_plan := 'free';
    end if;

    v_effective_plan := v_plan;
    v_is_active := v_status = 'active' and v_active;

    if not v_is_active then
        -- Blocked or inactive sellers never receive capabilities through the
        -- platform free-mode switch.
        v_free := false;
        v_limit := 0;
        v_ai := false;
        v_ai_daily := 0;
    elsif v_free then
        v_limit := null;
        v_ai := true;
        v_ai_daily := coalesce(v_flag.ai_daily_limit_per_seller, 20);
    else
        v_limit := case v_plan
            when 'basic' then 30
            when 'pro' then null
            when 'vip' then null
            else 5
        end;
        v_ai := v_plan in ('pro', 'vip');
        v_ai_daily := case when v_ai then null else 0 end;
    end if;

    return query select v_free, v_effective_plan, v_limit, v_ai, v_ai_daily;
end;
$$;

revoke all on function public.seller_effective_entitlement(bigint) from public, anon, authenticated;
grant execute on function public.seller_effective_entitlement(bigint) to service_role;

comment on function public.seller_effective_entitlement(bigint) is
'DZ free mode: single source of truth for effective seller plan, product limit (NULL = unlimited), AI access and daily AI limit.';

commit;
