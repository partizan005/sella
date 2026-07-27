begin;

-- NEVO Stage 7 canonical distributed rate limiter for API 3C.15.0.
-- This migration touches only service rate-limit counters and RPC functions.

-- Remove incompatible diagnostic overloads before installing the canonical API.
drop function if exists public.nevo_consume_rate_limit(text, integer, integer);
drop function if exists public.nevo_consume_rate_limit(text, text, integer, integer, integer);
drop function if exists public.nevo_cleanup_rate_limits(integer);

create table if not exists public.api_rate_limits (
    scope text not null,
    subject_hash text not null,
    window_started_at timestamptz not null,
    window_seconds integer not null check (window_seconds between 1 and 86400),
    request_count integer not null check (request_count >= 0),
    expires_at timestamptz not null,
    primary key (scope, subject_hash, window_started_at, window_seconds)
);

alter table public.api_rate_limits enable row level security;
revoke all on table public.api_rate_limits from public, anon, authenticated;

create index if not exists api_rate_limits_expires_idx
    on public.api_rate_limits (expires_at);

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
    v_now timestamptz := clock_timestamp();
    v_scope text := lower(btrim(coalesce(p_scope, '')));
    v_subject_hash text := lower(btrim(coalesce(p_subject_hash, '')));
    v_limit integer := greatest(1, least(coalesce(p_limit, 1), 100000));
    v_window_seconds integer := greatest(1, least(coalesce(p_window_seconds, 60), 86400));
    v_cost integer;
    v_window_started_at timestamptz;
    v_expires_at timestamptz;
    v_request_count integer;
    v_allowed boolean;
begin
    if v_scope !~ '^[a-z0-9._-]{1,80}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_SCOPE';
    end if;

    if v_subject_hash !~ '^[0-9a-f]{64}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_SUBJECT';
    end if;

    v_cost := greatest(1, least(coalesce(p_cost, 1), v_limit));
    v_window_started_at := to_timestamp(
        floor(extract(epoch from v_now) / v_window_seconds) * v_window_seconds
    );
    v_expires_at := v_window_started_at + make_interval(secs => v_window_seconds);

    insert into public.api_rate_limits as rl (
        scope,
        subject_hash,
        window_started_at,
        window_seconds,
        request_count,
        expires_at
    ) values (
        v_scope,
        v_subject_hash,
        v_window_started_at,
        v_window_seconds,
        v_cost,
        v_expires_at
    )
    on conflict (scope, subject_hash, window_started_at, window_seconds)
    do update
    set
        request_count = least(
            rl.request_count + v_cost,
            v_limit + v_cost
        ),
        expires_at = greatest(rl.expires_at, excluded.expires_at)
    returning request_count, expires_at
    into v_request_count, v_expires_at;

    v_allowed := v_request_count <= v_limit;

    return jsonb_build_object(
        'ok', true,
        'allowed', v_allowed,
        'scope', v_scope,
        'limit', v_limit,
        'cost', v_cost,
        'remaining', greatest(v_limit - v_request_count, 0),
        'retry_after', case
            when v_allowed then 0
            else greatest(
                1,
                ceil(extract(epoch from (v_expires_at - v_now)))::integer
            )
        end,
        'reset_at', v_expires_at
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
    v_max_age_hours integer := greatest(1, least(coalesce(p_max_age_hours, 48), 8760));
    v_deleted_count integer := 0;
begin
    delete from public.api_rate_limits
    where expires_at < clock_timestamp() - make_interval(hours => v_max_age_hours);

    get diagnostics v_deleted_count = row_count;
    return v_deleted_count;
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

comment on table public.api_rate_limits is
    'Stage 7: service-only distributed fixed-window API limiter; raw identities are never stored.';
comment on function public.nevo_consume_rate_limit(text, text, integer, integer, integer) is
    'Stage 7: atomically consumes a scoped distributed rate-limit allowance for API 3C.15.0.';
comment on function public.nevo_cleanup_rate_limits(integer) is
    'Stage 7: removes expired rate-limit buckets older than the configured retention period.';

-- Remove the temporary diagnostic table used during repair; it contains only counters.
drop table if exists public.nevo_rate_limits;

commit;
