begin;

-- Remove only the accidentally installed Stage 7 limiter objects.
-- These contain request counters only; marketplace data is not touched.
drop function if exists public.nevo_consume_rate_limit(text, text, integer, integer, integer);
drop function if exists public.nevo_cleanup_rate_limits(integer);
drop table if exists public.api_rate_limits;

-- Install the limiter expected by API 3C.15.0.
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
    p_key_hash text,
    p_limit integer,
    p_window_seconds integer
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    now_at timestamptz := clock_timestamp();
    effective_limit integer := greatest(1, least(coalesce(p_limit, 1), 100000));
    effective_window integer := greatest(1, least(coalesce(p_window_seconds, 60), 86400));
    current_count integer;
    current_expiry timestamptz;
    is_allowed boolean;
begin
    if p_key_hash is null or p_key_hash !~ '^[0-9a-f]{64}$' then
        raise exception 'NEVO_ERROR:INVALID_RATE_KEY';
    end if;

    insert into public.nevo_rate_limits as rl (
        key_hash,
        window_started_at,
        request_count,
        expires_at
    ) values (
        p_key_hash,
        now_at,
        1,
        now_at + make_interval(secs => effective_window)
    )
    on conflict (key_hash) do update
    set
        window_started_at = case
            when rl.expires_at <= now_at then now_at
            else rl.window_started_at
        end,
        request_count = case
            when rl.expires_at <= now_at then 1
            else rl.request_count + 1
        end,
        expires_at = case
            when rl.expires_at <= now_at
                then now_at + make_interval(secs => effective_window)
            else rl.expires_at
        end
    returning request_count, expires_at
    into current_count, current_expiry;

    is_allowed := current_count <= effective_limit;

    if random() < 0.01 then
        delete from public.nevo_rate_limits
        where key_hash in (
            select key_hash
            from public.nevo_rate_limits
            where expires_at < now_at - interval '1 day'
            order by expires_at
            limit 500
        );
    end if;

    return jsonb_build_object(
        'allowed', is_allowed,
        'limit', effective_limit,
        'remaining', greatest(effective_limit - current_count, 0),
        'retry_after', case
            when is_allowed then 0
            else greatest(1, ceil(extract(epoch from (current_expiry - now_at)))::integer)
        end,
        'reset_at', current_expiry
    );
end;
$$;

revoke all on function public.nevo_consume_rate_limit(text, integer, integer)
    from public, anon, authenticated;
grant execute on function public.nevo_consume_rate_limit(text, integer, integer)
    to service_role;

comment on table public.nevo_rate_limits is
    'Backend-only hashed fixed-window counters for cross-process API throttling.';
comment on function public.nevo_consume_rate_limit(text, integer, integer) is
    'Atomically consumes one hashed API rate-limit token. Service-role only.';

commit;
