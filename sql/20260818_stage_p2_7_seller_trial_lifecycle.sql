-- Stage P2.7 — Seller Subscription Lifecycle
-- Adds durable one-time seller trials without changing public payment checkout.
-- IMPORTANT: this migration is prepared on an isolated branch and must not be
-- applied to production while the Platega bank re-review is pending.

create table if not exists public.seller_trial_settings (
    id text primary key,
    auto_trial_enabled boolean not null default false,
    standard_trial_days integer not null default 14,
    founding_trial_days integer not null default 60,
    trial_plan text not null default 'basic',
    standard_eligible_from timestamptz not null default now(),
    version integer not null default 1,
    updated_at timestamptz not null default now(),
    updated_by_telegram_id text,
    constraint seller_trial_settings_singleton_chk check (id = 'default'),
    constraint seller_trial_settings_standard_days_chk check (
        standard_trial_days between 1 and 90
    ),
    constraint seller_trial_settings_founding_days_chk check (
        founding_trial_days between 1 and 180
    ),
    constraint seller_trial_settings_plan_chk check (
        trial_plan in ('basic', 'pro')
    ),
    constraint seller_trial_settings_version_chk check (version >= 1)
);

insert into public.seller_trial_settings (
    id,
    auto_trial_enabled,
    standard_trial_days,
    founding_trial_days,
    trial_plan,
    standard_eligible_from,
    version
)
values ('default', false, 14, 60, 'basic', now(), 1)
on conflict (id) do nothing;

create table if not exists public.seller_trial_grants (
    id uuid primary key default gen_random_uuid(),
    seller_id bigint references public.sellers(id) on delete set null,
    telegram_id text not null unique,
    trial_kind text not null,
    plan text not null,
    activated_at timestamptz not null,
    expires_at timestamptz not null,
    source text not null,
    revoked_at timestamptz,
    created_at timestamptz not null default now(),
    constraint seller_trial_grants_kind_chk check (
        trial_kind in ('standard', 'founding')
    ),
    constraint seller_trial_grants_plan_chk check (
        plan in ('basic', 'pro')
    ),
    constraint seller_trial_grants_source_chk check (
        source in ('first_publish', 'superadmin')
    ),
    constraint seller_trial_grants_expiry_chk check (
        expires_at > activated_at
    )
);

create index if not exists seller_trial_grants_seller_idx
    on public.seller_trial_grants (seller_id, created_at desc);

create index if not exists seller_trial_grants_expiry_idx
    on public.seller_trial_grants (expires_at desc);

alter table public.seller_trial_settings enable row level security;
alter table public.seller_trial_grants enable row level security;

-- Backend-only tables. No anon/authenticated policies are created.
revoke all on table public.seller_trial_settings from public;
revoke all on table public.seller_trial_settings from anon;
revoke all on table public.seller_trial_settings from authenticated;
revoke all on table public.seller_trial_grants from public;
revoke all on table public.seller_trial_grants from anon;
revoke all on table public.seller_trial_grants from authenticated;

grant select, insert, update, delete on table public.seller_trial_settings to service_role;
grant select, insert, update, delete on table public.seller_trial_grants to service_role;

create or replace function public.dz_activate_seller_trial(
    p_seller_id bigint,
    p_kind text default 'standard',
    p_now timestamptz default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $function$
declare
    seller_snapshot public.sellers%rowtype;
    settings_snapshot public.seller_trial_settings%rowtype;
    existing_grant public.seller_trial_grants%rowtype;
    effective_now timestamptz;
    trial_days integer;
    trial_source text;
    trial_expiry timestamptz;
    active_entitlement_expiry timestamptz;
begin
    if p_seller_id is null or p_seller_id <= 0 then
        return jsonb_build_object(
            'ok', false,
            'code', 'INVALID_SELLER_ID'
        );
    end if;

    if p_kind not in ('standard', 'founding') then
        return jsonb_build_object(
            'ok', false,
            'code', 'INVALID_TRIAL_KIND'
        );
    end if;

    effective_now := coalesce(p_now, now());

    select *
      into settings_snapshot
      from public.seller_trial_settings
     where id = 'default'
     for share;

    if not found then
        return jsonb_build_object(
            'ok', false,
            'code', 'TRIAL_SETTINGS_UNAVAILABLE'
        );
    end if;

    select *
      into seller_snapshot
      from public.sellers
     where id = p_seller_id
     for update;

    if not found then
        return jsonb_build_object(
            'ok', false,
            'code', 'SELLER_NOT_FOUND'
        );
    end if;

    if seller_snapshot.active is not true
       or lower(coalesce(seller_snapshot.status, '')) <> 'active' then
        return jsonb_build_object(
            'ok', false,
            'code', 'SELLER_NOT_ACTIVE'
        );
    end if;

    select *
      into existing_grant
      from public.seller_trial_grants
     where telegram_id = seller_snapshot.telegram_id::text
     limit 1;

    if found then
        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'code', 'TRIAL_ALREADY_GRANTED',
            'grant_id', existing_grant.id,
            'seller_id', existing_grant.seller_id,
            'trial_kind', existing_grant.trial_kind,
            'plan', existing_grant.plan,
            'activated_at', existing_grant.activated_at,
            'expires_at', existing_grant.expires_at
        );
    end if;

    if p_kind = 'standard' then
        if settings_snapshot.auto_trial_enabled is not true then
            return jsonb_build_object(
                'ok', false,
                'code', 'TRIAL_DISABLED'
            );
        end if;

        if seller_snapshot.created_at < settings_snapshot.standard_eligible_from then
            return jsonb_build_object(
                'ok', false,
                'code', 'SELLER_NOT_ELIGIBLE'
            );
        end if;

        trial_days := settings_snapshot.standard_trial_days;
        trial_source := 'first_publish';
    else
        trial_days := settings_snapshot.founding_trial_days;
        trial_source := 'superadmin';
    end if;

    active_entitlement_expiry := null;
    if seller_snapshot.plan_expires_at is not null then
        active_entitlement_expiry := seller_snapshot.plan_expires_at at time zone 'UTC';
    end if;

    if lower(coalesce(seller_snapshot.plan, 'free')) <> 'free'
       and active_entitlement_expiry is not null
       and active_entitlement_expiry > effective_now then
        return jsonb_build_object(
            'ok', false,
            'code', 'EXISTING_ENTITLEMENT_ACTIVE'
        );
    end if;

    if exists (
        select 1
          from public.seller_subscription_orders subscription_order
         where subscription_order.seller_id = seller_snapshot.id
           and subscription_order.telegram_id = seller_snapshot.telegram_id::text
           and subscription_order.status in ('paid', 'applied')
    ) then
        return jsonb_build_object(
            'ok', false,
            'code', 'PAID_ACCESS_HISTORY'
        );
    end if;

    if exists (
        select 1
          from public.subscription_payments legacy_payment
         where legacy_payment.seller_id = seller_snapshot.id
           and legacy_payment.telegram_id = seller_snapshot.telegram_id::text
           and legacy_payment.status = 'applied'
    ) then
        return jsonb_build_object(
            'ok', false,
            'code', 'PAID_ACCESS_HISTORY'
        );
    end if;

    trial_expiry := effective_now + make_interval(days => trial_days);

    insert into public.seller_trial_grants (
        seller_id,
        telegram_id,
        trial_kind,
        plan,
        activated_at,
        expires_at,
        source
    )
    values (
        seller_snapshot.id,
        seller_snapshot.telegram_id::text,
        p_kind,
        settings_snapshot.trial_plan,
        effective_now,
        trial_expiry,
        trial_source
    )
    returning * into existing_grant;

    update public.sellers
       set plan = settings_snapshot.trial_plan,
           plan_expires_at = trial_expiry at time zone 'UTC',
           active = true,
           subscription_expiring_notified_at = null,
           subscription_expired_notified_at = null
     where id = seller_snapshot.id;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'code', 'TRIAL_ACTIVATED',
        'grant_id', existing_grant.id,
        'seller_id', seller_snapshot.id,
        'trial_kind', p_kind,
        'plan', settings_snapshot.trial_plan,
        'days', trial_days,
        'activated_at', effective_now,
        'expires_at', trial_expiry
    );
exception
    when unique_violation then
        select *
          into existing_grant
          from public.seller_trial_grants
         where telegram_id = seller_snapshot.telegram_id::text
         limit 1;

        if found then
            return jsonb_build_object(
                'ok', true,
                'reused', true,
                'code', 'TRIAL_ALREADY_GRANTED',
                'grant_id', existing_grant.id,
                'seller_id', existing_grant.seller_id,
                'trial_kind', existing_grant.trial_kind,
                'plan', existing_grant.plan,
                'activated_at', existing_grant.activated_at,
                'expires_at', existing_grant.expires_at
            );
        end if;
        raise;
end;
$function$;

revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from public;
revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from anon;
revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from authenticated;
grant execute on function public.dz_activate_seller_trial(bigint, text, timestamptz) to service_role;

create or replace function public.dz_activate_standard_trial_on_first_publish()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
declare
    old_published boolean;
    new_published boolean;
    published_count integer;
begin
    new_published := lower(coalesce(new.extra_fields->>'is_published', 'true')) <> 'false';

    if new_published is not true then
        return new;
    end if;

    if tg_op = 'UPDATE' then
        old_published := lower(coalesce(old.extra_fields->>'is_published', 'true')) <> 'false';
        if old_published is true then
            return new;
        end if;
    end if;

    select count(*)
      into published_count
      from public.products product
     where product.seller_id = new.seller_id
       and lower(coalesce(product.extra_fields->>'is_published', 'true')) <> 'false';

    if published_count <> 1 then
        return new;
    end if;

    perform public.dz_activate_seller_trial(
        new.seller_id,
        'standard',
        now()
    );

    return new;
exception
    when others then
        -- Product publication must never be rolled back because optional trial
        -- activation could not be evaluated. The seller remains on Start and a
        -- trusted operator can inspect/grant access from the Control Plane.
        raise warning 'DZ trial activation skipped';
        return new;
end;
$function$;

revoke all on function public.dz_activate_standard_trial_on_first_publish() from public;
revoke all on function public.dz_activate_standard_trial_on_first_publish() from anon;
revoke all on function public.dz_activate_standard_trial_on_first_publish() from authenticated;

drop trigger if exists dz_products_first_publish_trial on public.products;

create trigger dz_products_first_publish_trial
after insert or update of extra_fields, seller_id
on public.products
for each row
execute function public.dz_activate_standard_trial_on_first_publish();
