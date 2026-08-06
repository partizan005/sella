begin;

create table if not exists public.nevo_bot_ui_settings (
    id text primary key,
    emoji_ids jsonb not null default '{}'::jsonb,
    updated_by text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint nevo_bot_ui_settings_emoji_ids_object
        check (jsonb_typeof(emoji_ids) = 'object')
);

alter table public.nevo_bot_ui_settings enable row level security;

revoke all on table public.nevo_bot_ui_settings from public;
revoke all on table public.nevo_bot_ui_settings from anon;
revoke all on table public.nevo_bot_ui_settings from authenticated;
grant select, insert, update, delete on table public.nevo_bot_ui_settings to service_role;

insert into public.nevo_bot_ui_settings (
    id,
    emoji_ids,
    updated_by
)
values (
    'default',
    '{}'::jsonb,
    'stage13_14_1'
)
on conflict (id) do nothing;

comment on table public.nevo_bot_ui_settings is
    'Service-only NEVO bot presentation settings. Stores Telegram Custom Emoji IDs used on bot buttons.';
comment on column public.nevo_bot_ui_settings.emoji_ids is
    'JSON object keyed by semantic slot: brand, open, orders, store, admin, link, support, assembly, shipping, pickup, done, cancel.';

commit;

select
    to_regclass('public.nevo_bot_ui_settings') is not null as table_ready,
    c.relrowsecurity as rls_enabled,
    coalesce(jsonb_typeof(s.emoji_ids), '') = 'object' as emoji_payload_ready
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
left join public.nevo_bot_ui_settings s on s.id = 'default'
where n.nspname = 'public'
  and c.relname = 'nevo_bot_ui_settings';
