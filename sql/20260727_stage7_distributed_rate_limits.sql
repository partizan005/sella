begin;

-- NEVO Stage 7 repair: align PostgreSQL RPCs with API 3C.15.0.
-- This migration touches only rate-limit counters and functions.

-- Remove the incompatible three-argument overload installed during diagnosis.
drop function if exists public.nevo_consume_rate_limit(text, integer, integer);

create table if not exists public.nevo_rate_limits (
    key_hash text primary key,
    window_started_at timestamptz not null,
    request_count integer not null check (request_count >= 0),
    expires_at timestamptz not null
);

alter table public.nevo_rate_limits enable row level security;
revoke all on table public.nevo_rate_limits from public, anon, authenticated;

create index if not exists nevo_rate_limits_expires_idx
    on public.nevo_rate_limits (expires_at);

create or replace function public.nevo_consume_rate_limit(
    p_scope text,
    p_subject_hash text,
    p_limit integer,
    p_window_seconds integer,
    p_cost integer
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    now_at timestamptz := clock_timestamp();
    normalized_scope text := lower(btrim(coalesce(p_scope, '')));
    normalized_subject_hash text := lower(btrim(coalesce(p_subject_hash, '')));
    effective_limit integer := greatest(1, least(coalesce(p_limit, 1), 100000));
    effective_window integer := greatest(1, least(coalesce(p_window_seconds, 60), 86400));
    effective_cost integer;
    bucket_key text;
    current_count integer;
    current_expiry timestamptz;
    is_allowed boolean;
begin
    if normalized_scope !~ '^[a-z0-9._-]{1,80}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_SCOPE';
    end if;

    if normalized_subject_hash !~ '^[0-9a-f]{64}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_SUBJECT';
    end if;

    effective_cost := greatest(1, least(coalesce(p_cost, 1), effective_limit));

    -- The subject is already SHA-256 hashed by the backend. Scope is not personal data.
    bucket_key := normalized_scope || ':' || normalized_subject_hash;

    insert into public.nevo_rate_limits as rl (
        key_hash,
        window_started_at,
        request_count,
        expires_at
    ) values (
        bucket_key,
        now_at,
        effective_cost,
        now_at + make_interval(secs => effective_window)
    )
    on conflict (key_hash) do update
    set
        window_started_at = case
            when rl.expires_at <= now_at then now_at
            else rl.window_started_at
        end,
        request_count = case
            when rl.expires_at <= now_at then effective_cost
            else least(
                rl.request_count + effective_cost,
                effective_limit + effective_cost
            )
        end,
        expires_at = case
            when rl.expires_at <= now_at
                then now_at + make_interval(secs => effective_window)
            else rl.expires_at
        end
    returning request_count, expires_at
    into current_count, current_expiry;

    is_allowed := current_count <= effective_limit;

    return jsonb_build_object(
        'ok', true,
        'allowed', is_allowed,
        'scope', normalized_scope,
        'limit', effective_limit,
        'cost', effective_cost,
        'remaining', greatest(effective_limit - current_count, 0),
        'retry_after', case
            when is_allowed then 0
            else greatest(
                1,
                ceil(extract(epoch from (current_expiry - now_at)))::integer
            )
        end,
        'reset_at', current_expiry
    );
end;
$$;

create or replace function public.nevo_cleanup_rate_limits(
    p_max_age_hours integer
)
returns integer
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    effective_hours integer := greatest(1, least(coalesce(p_max_age_hours, 48), 8760));
    deleted_count integer := 0;
begin
    delete from public.nevo_rate_limits
    where expires_at < clock_timestamp() - make_interval(hours => effective_hours);

    get diagnostics deleted_count = row_count;
    return deleted_count;
end;
$$;

revoke all on function public.nevo_consume_rate_limit(text, text, integer, integer, integer)
    from public, anon, authenticated;
revoke all on function public.nevo_cleanup_rate_limits(integer)
    from public, anon, authenticated;

grant execute on function public.nevo_consume_rate_limit(text, text, integer, integer, integer)
    to service_role;
grant execute on function public.nevo_cleanup_rate_limits(integer)
    to service_role;

comment on table public.nevo_rate_limits is
    'Stage 7: service-only distributed fixed-window API limiter; raw identities are never stored.';
comment on function public.nevo_consume_rate_limit(text, text, integer, integer, integer) is
    'Stage 7: atomically consumes a scoped distributed rate-limit allowance for API 3C.15.0.';
comment on function public.nevo_cleanup_rate_limits(integer) is
    'Stage 7: removes expired rate-limit buckets older than the configured retention period.';

commit;
