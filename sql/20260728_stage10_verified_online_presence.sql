begin;

-- NEVO security audit — Stage 10
-- Canonical service-only online presence keyed by verified Telegram user ID.
-- Browser clients never write this table directly: heartbeat identity comes from
-- verified Telegram initData and the backend calls the RPC functions below.

create table if not exists public.online_users (
    user_id text,
    last_seen timestamptz,
    created_at timestamptz
);

alter table public.online_users
    add column if not exists user_id text,
    add column if not exists last_seen timestamptz,
    add column if not exists created_at timestamptz;

-- Normalize deployments where the original user_id was bigint/integer.
do $$
begin
    if exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'online_users'
          and column_name = 'user_id'
          and data_type <> 'text'
    ) then
        execute '
            alter table public.online_users
            alter column user_id type text
            using user_id::text
        ';
    end if;
end;
$$;

-- One early deployment used telegram_id. Preserve any data, then make that
-- legacy column nullable so all new writes can use the canonical user_id.
do $$
begin
    if exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'online_users'
          and column_name = 'telegram_id'
    ) then
        execute '
            update public.online_users
            set user_id = coalesce(
                nullif(btrim(user_id), ''''),
                nullif(btrim(telegram_id::text), '''')
            )
        ';
        execute '
            alter table public.online_users
            alter column telegram_id drop not null
        ';
    end if;
end;
$$;

update public.online_users
set
    user_id = btrim(user_id),
    last_seen = coalesce(last_seen, clock_timestamp()),
    created_at = coalesce(created_at, last_seen, clock_timestamp());

-- Presence accepts only Telegram-style numeric identifiers. Invalid historic
-- rows cannot represent a verified app session and are removed.
delete from public.online_users
where user_id is null
   or user_id !~ '^[0-9]{1,32}$';

-- Keep the newest row for each identity before installing the unique key.
delete from public.online_users older
using public.online_users newer
where older.user_id = newer.user_id
  and (
      older.last_seen < newer.last_seen
      or (older.last_seen = newer.last_seen and older.ctid < newer.ctid)
  );

alter table public.online_users
    alter column user_id set not null,
    alter column last_seen set default clock_timestamp(),
    alter column last_seen set not null,
    alter column created_at set default clock_timestamp(),
    alter column created_at set not null;

create unique index if not exists online_users_user_id_uidx
    on public.online_users (user_id);

create index if not exists online_users_last_seen_idx
    on public.online_users (last_seen desc);

alter table public.online_users enable row level security;
revoke all on table public.online_users from public, anon, authenticated;

create or replace function public.nevo_touch_online_user(
    p_user_id text
)
returns timestamptz
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_user_id text := btrim(coalesce(p_user_id, ''));
    v_last_seen timestamptz := clock_timestamp();
begin
    if v_user_id !~ '^[0-9]{1,32}$' then
        raise exception 'NEVO_ERROR:INVALID_ONLINE_USER';
    end if;

    insert into public.online_users as presence (
        user_id,
        last_seen,
        created_at
    ) values (
        v_user_id,
        v_last_seen,
        v_last_seen
    )
    on conflict (user_id)
    do update
    set last_seen = excluded.last_seen
    returning last_seen into v_last_seen;

    return v_last_seen;
end;
$$;

create or replace function public.nevo_online_user_count(
    p_window_seconds integer
)
returns integer
language plpgsql
security definer
stable
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_window_seconds integer := greatest(
        20,
        least(coalesce(p_window_seconds, 45), 3600)
    );
    v_count integer := 0;
begin
    select count(*)::integer
    into v_count
    from public.online_users
    where last_seen >= clock_timestamp() - make_interval(secs => v_window_seconds);

    return v_count;
end;
$$;

create or replace function public.nevo_cleanup_online_users(
    p_retention_seconds integer
)
returns integer
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    v_retention_seconds integer := greatest(
        300,
        least(coalesce(p_retention_seconds, 86400), 604800)
    );
    v_deleted_count integer := 0;
begin
    delete from public.online_users
    where last_seen < clock_timestamp() - make_interval(secs => v_retention_seconds);

    get diagnostics v_deleted_count = row_count;
    return v_deleted_count;
end;
$$;

revoke all on function public.nevo_touch_online_user(text)
    from public, anon, authenticated;
revoke all on function public.nevo_online_user_count(integer)
    from public, anon, authenticated;
revoke all on function public.nevo_cleanup_online_users(integer)
    from public, anon, authenticated;

grant execute on function public.nevo_touch_online_user(text)
    to service_role;
grant execute on function public.nevo_online_user_count(integer)
    to service_role;
grant execute on function public.nevo_cleanup_online_users(integer)
    to service_role;

comment on table public.online_users is
    'Stage 10: service-only transient presence keyed by verified Telegram user ID.';
comment on function public.nevo_touch_online_user(text) is
    'Stage 10: records one verified Telegram heartbeat without trusting a browser-supplied identity.';
comment on function public.nevo_online_user_count(integer) is
    'Stage 10: returns the active presence count for a bounded recent window.';
comment on function public.nevo_cleanup_online_users(integer) is
    'Stage 10: removes stale transient presence rows after the configured retention window.';

commit;
