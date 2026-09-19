-- DZ SUPERADMIN-2C — Home Promo Control.
-- Adds server-authoritative, no-deploy configuration for the Home discount block.
-- The displayed maximum discount remains derived from live product prices.

begin;

create table if not exists public.home_promo_settings (
    id text primary key,
    is_enabled boolean not null default true,
    eyebrow text not null default 'Выгодно сейчас',
    headline_prefix text not null default 'Скидки до',
    subtitle text not null default 'На товары со сниженной ценой',
    cta_label text not null default 'Смотреть',
    min_discount_percent smallint not null default 1,
    min_product_count smallint not null default 2,
    product_limit smallint not null default 8,
    starts_at timestamptz,
    ends_at timestamptz,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint home_promo_settings_singleton_check
        check (id = 'discounts'),
    constraint home_promo_settings_eyebrow_check
        check (char_length(eyebrow) between 0 and 80 and eyebrow = btrim(eyebrow)),
    constraint home_promo_settings_headline_prefix_check
        check (char_length(headline_prefix) between 1 and 80 and headline_prefix = btrim(headline_prefix)),
    constraint home_promo_settings_subtitle_check
        check (char_length(subtitle) between 0 and 220 and subtitle = btrim(subtitle)),
    constraint home_promo_settings_cta_label_check
        check (char_length(cta_label) between 1 and 40 and cta_label = btrim(cta_label)),
    constraint home_promo_settings_min_discount_check
        check (min_discount_percent between 1 and 99),
    constraint home_promo_settings_min_product_count_check
        check (min_product_count between 1 and 50),
    constraint home_promo_settings_product_limit_check
        check (product_limit between 1 and 20),
    constraint home_promo_settings_version_check
        check (version >= 1),
    constraint home_promo_settings_window_check
        check (ends_at is null or starts_at is null or ends_at > starts_at),
    constraint home_promo_settings_created_by_check
        check (created_by_telegram_id ~ '^[0-9]{1,32}$'),
    constraint home_promo_settings_updated_by_check
        check (updated_by_telegram_id ~ '^[0-9]{1,32}$')
);

alter table public.home_promo_settings enable row level security;

drop policy if exists home_promo_settings_deny_all on public.home_promo_settings;
create policy home_promo_settings_deny_all
    on public.home_promo_settings
    for all to public
    using (false)
    with check (false);

revoke all on table public.home_promo_settings from public, anon, authenticated;
revoke delete on table public.home_promo_settings from service_role;
grant select, insert, update on table public.home_promo_settings to service_role;

insert into public.home_promo_settings (
    id,
    is_enabled,
    eyebrow,
    headline_prefix,
    subtitle,
    cta_label,
    min_discount_percent,
    min_product_count,
    product_limit,
    created_by_telegram_id,
    updated_by_telegram_id
)
values (
    'discounts',
    true,
    'Выгодно сейчас',
    'Скидки до',
    'На товары со сниженной ценой',
    'Смотреть',
    1,
    2,
    8,
    '0',
    '0'
)
on conflict (id) do nothing;

comment on table public.home_promo_settings is
    'Server-only DZ Home discount merchandising authority. Displayed discount percentage is computed from live product prices.';
comment on column public.home_promo_settings.headline_prefix is
    'Text before the server/client-computed maximum real discount percentage; the percentage itself is never stored here.';

commit;
