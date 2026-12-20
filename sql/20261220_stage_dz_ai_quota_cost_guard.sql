-- DZ free mode — atomic AI quota reservation, idempotent refund and audit.
-- One reservation covers both the seller daily limit and the platform-wide
-- daily budget. Quota is returned only when generation is proven not to have
-- started; ambiguous provider outcomes keep the reservation charged.

begin;

create table if not exists public.seller_ai_daily_usage (
    seller_id bigint not null references public.sellers(id) on delete cascade,
    usage_date date not null,
    used_count integer not null default 0,
    updated_at timestamptz not null default clock_timestamp(),
    primary key (seller_id, usage_date),
    constraint seller_ai_daily_usage_count_chk check (used_count >= 0)
);

create table if not exists public.platform_ai_daily_usage (
    usage_date date primary key,
    used_count integer not null default 0,
    updated_at timestamptz not null default clock_timestamp(),
    constraint platform_ai_daily_usage_count_chk check (used_count >= 0)
);

create table if not exists public.ai_generation_reservations (
    id uuid primary key,
    seller_id bigint not null references public.sellers(id) on delete cascade,
    usage_date date not null,
    input_bytes integer not null default 0,
    max_output_tokens integer not null default 0,
    estimated_cost_units integer not null default 0,
    status text not null default 'reserved',
    seller_quota_counted boolean not null default false,
    global_quota_counted boolean not null default true,
    expires_at timestamptz not null default (clock_timestamp() + interval '15 minutes'),
    created_at timestamptz not null default clock_timestamp(),
    updated_at timestamptz not null default clock_timestamp(),
    consumed_at timestamptz,
    refunded_at timestamptz,
    refunded_by text,
    refund_reason text,
    ambiguous_at timestamptz,
    metadata jsonb not null default '{}'::jsonb,
    constraint ai_generation_reservations_status_chk
        check (status in ('reserved', 'consumed', 'refunded', 'ambiguous')),
    constraint ai_generation_reservations_refunded_by_chk
        check (refunded_by is null or refunded_by = 'system' or refunded_by ~ '^[0-9]{1,32}$'),
    constraint ai_generation_reservations_metadata_chk
        check (jsonb_typeof(metadata) = 'object' and octet_length(metadata::text) <= 2048),
    constraint ai_generation_reservations_input_bytes_chk
        check (input_bytes between 1 and 16384),
    constraint ai_generation_reservations_max_output_tokens_chk
        check (max_output_tokens between 1 and 1024),
    constraint ai_generation_reservations_cost_chk
        check (estimated_cost_units between 0 and 100000)
);

create index if not exists ai_generation_reservations_seller_created_idx
    on public.ai_generation_reservations (seller_id, created_at desc);
create index if not exists ai_generation_reservations_status_idx
    on public.ai_generation_reservations (status, expires_at);

alter table public.seller_ai_daily_usage enable row level security;
alter table public.platform_ai_daily_usage enable row level security;
alter table public.ai_generation_reservations enable row level security;

revoke all on table public.seller_ai_daily_usage from public, anon, authenticated;
revoke all on table public.platform_ai_daily_usage from public, anon, authenticated;
revoke all on table public.ai_generation_reservations from public, anon, authenticated;
revoke all on table public.seller_ai_daily_usage from service_role;
revoke all on table public.platform_ai_daily_usage from service_role;
revoke all on table public.ai_generation_reservations from service_role;
grant select on table public.seller_ai_daily_usage to service_role;
grant select on table public.platform_ai_daily_usage to service_role;
grant select on table public.ai_generation_reservations to service_role;

create or replace function public.dz_ai_quota_reserve(
    p_seller_id bigint,
    p_reservation_id uuid,
    p_input_bytes integer,
    p_max_output_tokens integer
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_flag public.platform_flags%rowtype;
    v_ent record;
    v_existing public.ai_generation_reservations%rowtype;
    v_day date := (clock_timestamp() at time zone 'UTC')::date;
    v_global_limit integer;
    v_seller_limit integer;
    v_global_used integer;
    v_seller_used integer;
    v_seller_counted boolean := false;
    v_cost_units integer;
begin
    if p_seller_id is null then
        raise exception 'NEVO_ERROR:PRODUCT_SELLER_REQUIRED'
            using errcode = 'P0001';
    end if;
    if p_reservation_id is null then
        raise exception 'NEVO_ERROR:AI_RESERVATION_ID_REQUIRED'
            using errcode = 'P0001';
    end if;
    if p_input_bytes is null or p_input_bytes < 1 or p_input_bytes > 16384 then
        raise exception 'NEVO_ERROR:AI_INPUT_TOO_LARGE'
            using errcode = 'P0001';
    end if;
    if p_max_output_tokens is null or p_max_output_tokens < 1 or p_max_output_tokens > 1024 then
        raise exception 'NEVO_ERROR:AI_OUTPUT_LIMIT_INVALID'
            using errcode = 'P0001';
    end if;
    -- One generation never costs more than one text request + one bounded image
    -- read; estimated_cost_units is stored for audit and global cost analysis.
    v_cost_units := ceil(p_input_bytes / 1024.0)::integer + ceil(p_max_output_tokens / 100.0)::integer;

    select * into v_existing
      from public.ai_generation_reservations
     where id = p_reservation_id
       for update;
    if found then
        if v_existing.seller_id <> p_seller_id then
            raise exception 'NEVO_ERROR:AI_RESERVATION_CONFLICT'
                using errcode = 'P0001';
        end if;
        return jsonb_build_object(
            'ok', true,
            'reservation_id', v_existing.id,
            'status', v_existing.status,
            'idempotent', true,
            'usage_date', v_existing.usage_date
        );
    end if;

    select * into v_flag
      from public.platform_flags
     where flag_key = 'seller_free_mode'
       for share;

    select * into v_ent
      from public.seller_effective_entitlement(p_seller_id);

    if not coalesce(v_ent.ai_enabled, false) then
        raise exception 'NEVO_ERROR:AI_DISABLED'
            using errcode = 'P0001';
    end if;

    v_global_limit := coalesce(v_flag.ai_daily_global_limit, 1000);
    v_seller_limit := v_ent.ai_daily_limit;

    if v_global_limit <= 0 then
        raise exception 'NEVO_ERROR:AI_GLOBAL_LIMIT'
            using errcode = 'P0001';
    end if;

    if v_seller_limit is not null and v_seller_limit <= 0 then
        raise exception 'NEVO_ERROR:AI_DAILY_LIMIT'
            using errcode = 'P0001';
    end if;

    if v_seller_limit is not null then
        insert into public.seller_ai_daily_usage (seller_id, usage_date, used_count, updated_at)
        values (p_seller_id, v_day, 1, clock_timestamp())
        on conflict (seller_id, usage_date) do update
           set used_count = public.seller_ai_daily_usage.used_count + 1,
               updated_at = clock_timestamp()
         where public.seller_ai_daily_usage.used_count < v_seller_limit
        returning used_count into v_seller_used;

        if v_seller_used is null then
            raise exception 'NEVO_ERROR:AI_DAILY_LIMIT'
                using errcode = 'P0001';
        end if;
        v_seller_counted := true;
    end if;

    insert into public.platform_ai_daily_usage (usage_date, used_count, updated_at)
    values (v_day, 1, clock_timestamp())
    on conflict (usage_date) do update
       set used_count = public.platform_ai_daily_usage.used_count + 1,
           updated_at = clock_timestamp()
     where public.platform_ai_daily_usage.used_count < v_global_limit
    returning used_count into v_global_used;

    if v_global_used is null then
        raise exception 'NEVO_ERROR:AI_GLOBAL_LIMIT'
            using errcode = 'P0001';
    end if;

    insert into public.ai_generation_reservations (
        id,
        seller_id,
        usage_date,
        input_bytes,
        max_output_tokens,
        estimated_cost_units,
        status,
        seller_quota_counted,
        global_quota_counted,
        expires_at
    )
    values (
        p_reservation_id,
        p_seller_id,
        v_day,
        p_input_bytes,
        p_max_output_tokens,
        v_cost_units,
        'reserved',
        v_seller_counted,
        true,
        clock_timestamp() + interval '15 minutes'
    );

    return jsonb_build_object(
        'ok', true,
        'reservation_id', p_reservation_id,
        'status', 'reserved',
        'idempotent', false,
        'usage_date', v_day,
        'global_used', v_global_used,
        'global_limit', v_global_limit,
        'seller_used', v_seller_used,
        'seller_limit', v_seller_limit
    );
end;
$$;

create or replace function public.dz_ai_quota_commit(p_reservation_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_res public.ai_generation_reservations%rowtype;
begin
    if p_reservation_id is null then
        raise exception 'NEVO_ERROR:AI_RESERVATION_ID_REQUIRED'
            using errcode = 'P0001';
    end if;

    select * into v_res
      from public.ai_generation_reservations
     where id = p_reservation_id
       for update;
    if not found then
        raise exception 'NEVO_ERROR:AI_RESERVATION_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_res.status = 'consumed' then
        return jsonb_build_object(
            'ok', true,
            'changed', false,
            'status', 'consumed'
        );
    end if;
    if v_res.status <> 'reserved' then
        return jsonb_build_object(
            'ok', false,
            'changed', false,
            'status', v_res.status
        );
    end if;

    update public.ai_generation_reservations
       set status = 'consumed',
           consumed_at = clock_timestamp(),
           updated_at = clock_timestamp()
     where id = v_res.id;

    return jsonb_build_object(
        'ok', true,
        'changed', true,
        'status', 'consumed'
    );
end;
$$;

create or replace function public.dz_ai_quota_mark_ambiguous(
    p_reservation_id uuid,
    p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_res public.ai_generation_reservations%rowtype;
    v_reason text := left(nullif(btrim(coalesce(p_reason, '')), ''), 300);
begin
    if p_reservation_id is null then
        raise exception 'NEVO_ERROR:AI_RESERVATION_ID_REQUIRED'
            using errcode = 'P0001';
    end if;

    select * into v_res
      from public.ai_generation_reservations
     where id = p_reservation_id
       for update;
    if not found then
        raise exception 'NEVO_ERROR:AI_RESERVATION_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_res.status <> 'reserved' then
        return jsonb_build_object(
            'ok', true,
            'changed', false,
            'status', v_res.status
        );
    end if;

    update public.ai_generation_reservations
       set status = 'ambiguous',
           ambiguous_at = clock_timestamp(),
           refund_reason = coalesce(v_reason, 'provider_outcome_unknown'),
           updated_at = clock_timestamp()
     where id = v_res.id;

    return jsonb_build_object(
        'ok', true,
        'changed', true,
        'status', 'ambiguous'
    );
end;
$$;

create or replace function public.dz_ai_quota_refund(
    p_reservation_id uuid,
    p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_res public.ai_generation_reservations%rowtype;
    v_reason text := left(nullif(btrim(coalesce(p_reason, '')), ''), 300);
begin
    if p_reservation_id is null then
        raise exception 'NEVO_ERROR:AI_RESERVATION_ID_REQUIRED'
            using errcode = 'P0001';
    end if;

    select * into v_res
      from public.ai_generation_reservations
     where id = p_reservation_id
       for update;
    if not found then
        raise exception 'NEVO_ERROR:AI_RESERVATION_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_res.status = 'refunded' then
        return jsonb_build_object(
            'ok', true,
            'refunded', false,
            'changed', false,
            'idempotent', true,
            'status', 'refunded'
        );
    end if;
    if v_res.status <> 'reserved' then
        return jsonb_build_object(
            'ok', true,
            'refunded', false,
            'changed', false,
            'status', v_res.status,
            'reason', 'not_refundable'
        );
    end if;
    if v_res.expires_at <= clock_timestamp() then
        return jsonb_build_object(
            'ok', true,
            'refunded', false,
            'changed', false,
            'status', v_res.status,
            'reason', 'expired'
        );
    end if;

    if v_res.seller_quota_counted then
        update public.seller_ai_daily_usage
           set used_count = greatest(used_count - 1, 0),
               updated_at = clock_timestamp()
         where seller_id = v_res.seller_id
           and usage_date = v_res.usage_date;
    end if;
    if v_res.global_quota_counted then
        update public.platform_ai_daily_usage
           set used_count = greatest(used_count - 1, 0),
               updated_at = clock_timestamp()
         where usage_date = v_res.usage_date;
    end if;

    update public.ai_generation_reservations
       set status = 'refunded',
           refunded_at = clock_timestamp(),
           refunded_by = 'system',
           refund_reason = coalesce(v_reason, 'pre_provider_error'),
           updated_at = clock_timestamp()
     where id = v_res.id;

    return jsonb_build_object(
        'ok', true,
        'refunded', true,
        'changed', true,
        'status', 'refunded'
    );
end;
$$;

create or replace function public.dz_ai_quota_admin_refund(
    p_reservation_id uuid,
    p_actor_telegram_id text,
    p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_res public.ai_generation_reservations%rowtype;
    v_actor text := nullif(btrim(coalesce(p_actor_telegram_id, '')), '');
    v_reason text := left(nullif(btrim(coalesce(p_reason, '')), ''), 300);
begin
    if v_actor is null or v_actor !~ '^[0-9]{1,32}$' then
        raise exception 'NEVO_ERROR:INVALID_ACTOR'
            using errcode = 'P0001';
    end if;
    if p_reservation_id is null then
        raise exception 'NEVO_ERROR:AI_RESERVATION_ID_REQUIRED'
            using errcode = 'P0001';
    end if;

    select * into v_res
      from public.ai_generation_reservations
     where id = p_reservation_id
       for update;
    if not found then
        raise exception 'NEVO_ERROR:AI_RESERVATION_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_res.status = 'refunded' then
        return jsonb_build_object(
            'ok', true,
            'refunded', false,
            'changed', false,
            'idempotent', true,
            'status', 'refunded'
        );
    end if;
    if v_res.status not in ('reserved', 'ambiguous') then
        return jsonb_build_object(
            'ok', true,
            'refunded', false,
            'changed', false,
            'status', v_res.status,
            'reason', 'not_refundable'
        );
    end if;

    if v_res.seller_quota_counted then
        update public.seller_ai_daily_usage
           set used_count = greatest(used_count - 1, 0),
               updated_at = clock_timestamp()
         where seller_id = v_res.seller_id
           and usage_date = v_res.usage_date;
    end if;
    if v_res.global_quota_counted then
        update public.platform_ai_daily_usage
           set used_count = greatest(used_count - 1, 0),
               updated_at = clock_timestamp()
         where usage_date = v_res.usage_date;
    end if;

    update public.ai_generation_reservations
       set status = 'refunded',
           refunded_at = clock_timestamp(),
           refunded_by = v_actor,
           refund_reason = coalesce(v_reason, 'admin_refund'),
           updated_at = clock_timestamp()
     where id = v_res.id;

    insert into public.audit_logs (
        actor_telegram_id,
        actor_role,
        seller_id,
        action,
        entity_type,
        entity_id,
        outcome,
        request_id,
        metadata
    )
    values (
        v_actor,
        'superadmin',
        v_res.seller_id::text,
        'ai.quota_refunded',
        'ai_generation_reservation',
        v_res.id::text,
        'success',
        gen_random_uuid()::text,
        jsonb_build_object(
            'previous_status', v_res.status,
            'usage_date', v_res.usage_date,
            'reason', v_reason
        )
    );

    return jsonb_build_object(
        'ok', true,
        'refunded', true,
        'changed', true,
        'status', 'refunded',
        'previous_status', v_res.status
    );
end;
$$;

revoke all on function public.dz_ai_quota_reserve(bigint, uuid, integer, integer) from public, anon, authenticated;
revoke all on function public.dz_ai_quota_commit(uuid) from public, anon, authenticated;
revoke all on function public.dz_ai_quota_mark_ambiguous(uuid, text) from public, anon, authenticated;
revoke all on function public.dz_ai_quota_refund(uuid, text) from public, anon, authenticated;
revoke all on function public.dz_ai_quota_admin_refund(uuid, text, text) from public, anon, authenticated;

grant execute on function public.dz_ai_quota_reserve(bigint, uuid, integer, integer) to service_role;
grant execute on function public.dz_ai_quota_commit(uuid) to service_role;
grant execute on function public.dz_ai_quota_mark_ambiguous(uuid, text) to service_role;
grant execute on function public.dz_ai_quota_refund(uuid, text) to service_role;
grant execute on function public.dz_ai_quota_admin_refund(uuid, text, text) to service_role;

comment on function public.dz_ai_quota_reserve(bigint, uuid, integer, integer) is
'DZ free mode: atomically reserves one seller daily AI unit and one platform global AI unit, enforcing bounded input size and output cost.';
comment on function public.dz_ai_quota_refund(uuid, text) is
'DZ free mode: idempotent refund only for a non-expired reserved run proven not to reach generation.';

commit;
