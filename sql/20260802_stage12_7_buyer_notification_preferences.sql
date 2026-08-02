begin;

create table if not exists public.buyer_notification_preferences (
    telegram_id text primary key,
    order_updates_enabled boolean not null default true,
    updated_at timestamptz not null default timezone('utc', now()),
    constraint buyer_notification_preferences_telegram_id_format
        check (telegram_id ~ '^[0-9]{1,20}$')
);

alter table public.buyer_notification_preferences enable row level security;

revoke all on table public.buyer_notification_preferences from public;
revoke all on table public.buyer_notification_preferences from anon;
revoke all on table public.buyer_notification_preferences from authenticated;
grant select, insert, update on table public.buyer_notification_preferences to service_role;

comment on table public.buyer_notification_preferences is
    'Service-only buyer preference for automated Telegram order and marketplace notifications.';
comment on column public.buyer_notification_preferences.order_updates_enabled is
    'False means NEVO must suppress automated buyer notifications; direct bot replies remain available.';

commit;
