-- NEVO Stage 7 — distributed API rate limits and trusted identity keys
-- Safe to run once before deploying API 3C.15.0.
-- No sellers, products, orders, reviews, or media are changed.

begin;

create table if not exists public.api_rate_limits (
    scope text not null,
    subject_hash text not null,
    window_started_at timestamptz not null,
    window_seconds integer not null,
    request_count bigint not null default 0,
    updated_at timestamptz not null default clock_timestamp(),
    primary key (scope, subject_hash, window_started_at, window_seconds),
    constraint api_rate_limits_scope_chk
        check (char_length(scope) between 1 and 80),
    constraint api_rate_limits_subject_hash_chk
        check (subject_hash ~ '^[0-9a-f]{64}$'),
    constraint api_rate_limits_window_seconds_chk
        check (window_seconds between 1 and 86400),
    constraint api_rate_limits_request_count_chk
        check (request_count >= 0)
);

create index if not exists api_rate_limits_updated_at_idx
    on public.api_rate_limits (updated_at);

alter table public.api_rate_limits enable row level security;

-- No browser policy is created. The table is service-only and stores only a
-- keyed HMAC-SHA256 digest of the Telegram/user/IP subject, never the raw identifier.
revoke all on table public.api_rate_limits from public, anon, authenticated;
grant select, insert, update, delete on table public.api_rate_limits to service_role;

create or replace function public.nevo_consume_rate_limit(
    p_scope text,
    p_subject_hash text,
    p_limit integer,
    p_window_seconds integer,
    p_cost integer default 1
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_scope text := lower(btrim(coalesce(p_scope, '')));
    v_subject_hash text := lower(btrim(coalesce(p_subject_hash, '')));
    v_now timestamptz := clock_timestamp();
    v_window_started_at timestamptz;
    v_count bigint;
    v_retry_after integer;
    v_allowed boolean;
begin
    if v_scope = '' or char_length(v_scope) > 80 then
        raise exception 'NEVO_ERROR:INVALID_RATE_SCOPE';
    end if;
    if v_subject_hash !~ '^[0-9a-f]{64}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_SUBJECT_HASH';
    end if;
    if p_limit is null or p_limit < 1 or p_limit > 100000 then
        raise exception 'NEVO_ERROR:INVALID_RATE_LIMIT';
    end if;
    if p_window_seconds is null or p_window_seconds < 1 or p_window_seconds > 86400 then
        raise exception 'NEVO_ERROR:INVALID_RATE_WINDOW';
    end if;
    if p_cost is null or p_cost < 1 or p_cost > p_limit then
        raise exception 'NEVO_ERROR:INVALID_RATE_COST';
    end if;

    v_window_started_at := to_timestamp(
        floor(extract(epoch from v_now) / p_window_seconds) * p_window_seconds
    );

    insert into public.api_rate_limits as limits (
        scope,
        subject_hash,
        window_started_at,
        window_seconds,
        request_count,
        updated_at
    )
    values (
        v_scope,
        v_subject_hash,
        v_window_started_at,
        p_window_seconds,
        p_cost,
        v_now
    )
    on conflict (scope, subject_hash, window_started_at, window_seconds)
    do update set
        request_count = limits.request_count + excluded.request_count,
        updated_at = excluded.updated_at
    returning request_count into v_count;

    v_allowed := v_count <= p_limit;
    v_retry_after := greatest(
        1,
        ceil(
            extract(epoch from (
                v_window_started_at
                + make_interval(secs => p_window_seconds)
                - v_now
            ))
        )::integer
    );

    return jsonb_build_object(
        'ok', true,
        'allowed', v_allowed,
        'scope', v_scope,
        'limit', p_limit,
        'count', v_count,
        'remaining', greatest(0, p_limit - v_count),
        'window_seconds', p_window_seconds,
        'retry_after', v_retry_after
    );
end;
$$;

create or replace function public.nevo_cleanup_rate_limits(
    p_max_age_hours integer default 48
)
returns integer
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_deleted integer;
begin
    if p_max_age_hours is null or p_max_age_hours < 1 or p_max_age_hours > 720 then
        raise exception 'NEVO_ERROR:INVALID_RATE_RETENTION';
    end if;

    delete from public.api_rate_limits
    where updated_at < clock_timestamp() - make_interval(hours => p_max_age_hours);

    get diagnostics v_deleted = row_count;
    return v_deleted;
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
    'Stage 7: atomically consumes a distributed rate-limit allowance across all API processes.';

commit;
