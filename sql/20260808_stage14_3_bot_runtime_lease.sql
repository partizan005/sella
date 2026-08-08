begin;

create table if not exists public.nevo_runtime_leases (
    lease_name text primary key,
    owner_id uuid not null,
    acquired_at timestamptz not null,
    heartbeat_at timestamptz not null,
    lease_until timestamptz not null,
    constraint nevo_runtime_leases_name_check
        check (lease_name ~ '^[a-z0-9._-]{1,80}$')
);

alter table public.nevo_runtime_leases
    enable row level security;

revoke all
    on table public.nevo_runtime_leases
    from public, anon, authenticated;

create or replace function public.nevo_claim_runtime_lease(
    p_lease_name text,
    p_owner_id uuid,
    p_ttl_seconds integer
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_now timestamptz := clock_timestamp();
    v_name text := lower(btrim(coalesce(p_lease_name, '')));
    v_ttl integer := greatest(
        30,
        least(coalesce(p_ttl_seconds, 60), 300)
    );
    v_row public.nevo_runtime_leases%rowtype;
begin
    if v_name !~ '^[a-z0-9._-]{1,80}$' then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_NAME';
    end if;

    if p_owner_id is null then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_OWNER';
    end if;

    insert into public.nevo_runtime_leases as lease (
        lease_name,
        owner_id,
        acquired_at,
        heartbeat_at,
        lease_until
    )
    values (
        v_name,
        p_owner_id,
        v_now,
        v_now,
        v_now + make_interval(secs => v_ttl)
    )
    on conflict (lease_name)
    do update
    set
        owner_id = excluded.owner_id,
        acquired_at = case
            when lease.owner_id = excluded.owner_id
                then lease.acquired_at
            else v_now
        end,
        heartbeat_at = v_now,
        lease_until = v_now + make_interval(secs => v_ttl)
    where
        lease.owner_id = excluded.owner_id
        or lease.lease_until <= v_now
    returning *
    into v_row;

    if found then
        return jsonb_build_object(
            'ok', true,
            'acquired', true,
            'lease_name', v_row.lease_name,
            'owner_id', v_row.owner_id,
            'lease_until', v_row.lease_until
        );
    end if;

    select *
    into v_row
    from public.nevo_runtime_leases
    where lease_name = v_name;

    return jsonb_build_object(
        'ok', true,
        'acquired', false,
        'lease_name', v_name,
        'owner_id', v_row.owner_id,
        'lease_until', v_row.lease_until
    );
end;
$$;

create or replace function public.nevo_renew_runtime_lease(
    p_lease_name text,
    p_owner_id uuid,
    p_ttl_seconds integer
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_now timestamptz := clock_timestamp();
    v_name text := lower(btrim(coalesce(p_lease_name, '')));
    v_ttl integer := greatest(
        30,
        least(coalesce(p_ttl_seconds, 60), 300)
    );
    v_row public.nevo_runtime_leases%rowtype;
begin
    if v_name !~ '^[a-z0-9._-]{1,80}$' then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_NAME';
    end if;

    if p_owner_id is null then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_OWNER';
    end if;

    update public.nevo_runtime_leases
    set
        heartbeat_at = v_now,
        lease_until = v_now + make_interval(secs => v_ttl)
    where
        lease_name = v_name
        and owner_id = p_owner_id
    returning *
    into v_row;

    if not found then
        return jsonb_build_object(
            'ok', true,
            'renewed', false,
            'lease_name', v_name
        );
    end if;

    return jsonb_build_object(
        'ok', true,
        'renewed', true,
        'lease_name', v_row.lease_name,
        'owner_id', v_row.owner_id,
        'lease_until', v_row.lease_until
    );
end;
$$;

create or replace function public.nevo_release_runtime_lease(
    p_lease_name text,
    p_owner_id uuid
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_name text := lower(btrim(coalesce(p_lease_name, '')));
    v_deleted integer := 0;
begin
    if v_name !~ '^[a-z0-9._-]{1,80}$' then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_NAME';
    end if;

    if p_owner_id is null then
        raise exception 'NEVO_ERROR:INVALID_RUNTIME_LEASE_OWNER';
    end if;

    delete from public.nevo_runtime_leases
    where
        lease_name = v_name
        and owner_id = p_owner_id;

    get diagnostics v_deleted = row_count;

    return jsonb_build_object(
        'ok', true,
        'released', v_deleted = 1,
        'lease_name', v_name
    );
end;
$$;

revoke all
    on function public.nevo_claim_runtime_lease(text, uuid, integer)
    from public, anon, authenticated;

revoke all
    on function public.nevo_renew_runtime_lease(text, uuid, integer)
    from public, anon, authenticated;

revoke all
    on function public.nevo_release_runtime_lease(text, uuid)
    from public, anon, authenticated;

grant execute
    on function public.nevo_claim_runtime_lease(text, uuid, integer)
    to service_role;

grant execute
    on function public.nevo_renew_runtime_lease(text, uuid, integer)
    to service_role;

grant execute
    on function public.nevo_release_runtime_lease(text, uuid)
    to service_role;

comment on table public.nevo_runtime_leases is
    'NEVO Stage 14.3 service-only process singleton leases.';

commit;
