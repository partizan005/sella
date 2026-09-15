-- DZ LAUNCH-3A.1 — Category taxonomy authority foundation.
-- Additive only: product category values and buyer routing remain unchanged in 3A.1.

begin;

create table if not exists public.marketplace_categories (
    code text primary key,
    title text not null,
    summary text not null default '',
    image_url text not null,
    media_asset_id uuid references public.control_media_assets(id) on delete set null,
    position integer not null default 1000,
    is_visible boolean not null default true,
    is_featured boolean not null default false,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    archived_at timestamptz,
    constraint marketplace_categories_code_check check (
        char_length(code) between 2 and 40
        and code = lower(code)
        and code ~ '^[a-z0-9][a-z0-9_-]*$'
    ),
    constraint marketplace_categories_title_check
        check (char_length(title) between 1 and 80),
    constraint marketplace_categories_summary_check
        check (char_length(summary) <= 180),
    constraint marketplace_categories_image_url_check
        check (image_url ~ '^https://'),
    constraint marketplace_categories_position_check
        check (position between 0 and 10000),
    constraint marketplace_categories_version_check
        check (version > 0),
    constraint marketplace_categories_featured_visible_check
        check (not is_featured or is_visible),
    constraint marketplace_categories_created_by_check
        check (created_by_telegram_id ~ '^[0-9]{1,32}$'),
    constraint marketplace_categories_updated_by_check
        check (updated_by_telegram_id ~ '^[0-9]{1,32}$')
);

create index if not exists marketplace_categories_public_order_idx
    on public.marketplace_categories(position, code)
    where archived_at is null and is_visible = true;

alter table public.marketplace_categories enable row level security;
drop policy if exists marketplace_categories_deny_all on public.marketplace_categories;
create policy marketplace_categories_deny_all
    on public.marketplace_categories
    for all to public
    using (false)
    with check (false);
revoke all on table public.marketplace_categories from public, anon, authenticated;
grant select, insert, update, delete on table public.marketplace_categories to service_role;

-- Existing Home banner image rules remain unchanged. Category images get a
-- separate bounded square-ish profile for the no-deploy taxonomy editor.
alter table public.control_media_assets
    drop constraint if exists control_media_assets_kind_check;
alter table public.control_media_assets
    add constraint control_media_assets_kind_check
    check (kind in ('home_banner', 'category_image'));

alter table public.control_media_assets
    drop constraint if exists control_media_assets_dimensions_check;
alter table public.control_media_assets
    add constraint control_media_assets_dimensions_check check (
        (
            kind = 'home_banner'
            and width between 1200 and 12000
            and height between 500 and 12000
        )
        or
        (
            kind = 'category_image'
            and width between 256 and 6000
            and height between 256 and 6000
            and width <= height * 2
            and height <= width * 2
        )
    );

-- Seed only the five current production category codes. No new taxonomy is
-- introduced in 3A.1 and products.category is deliberately untouched.
insert into public.marketplace_categories (
    code, title, summary, image_url, position, is_visible, is_featured,
    created_by_telegram_id, updated_by_telegram_id
)
values
    (
        'clothes', 'Одежда', 'Мужская · Женская · Верхняя',
        'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2',
        10, true, false, '0', '0'
    ),
    (
        'shoes', 'Обувь', 'Кроссовки · Ботинки · Сандалии',
        'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2',
        20, true, false, '0', '0'
    ),
    (
        'beauty', 'Косметика', 'Уход · Макияж · Для волос',
        'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2',
        30, true, false, '0', '0'
    ),
    (
        'accessories', 'Аксессуары', 'Сумки · Часы · Украшения',
        'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2',
        40, true, false, '0', '0'
    ),
    (
        'perfume', 'Парфюм', 'Женские · Мужские · Унисекс',
        'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2',
        50, true, false, '0', '0'
    )
on conflict (code) do nothing;

comment on table public.marketplace_categories is
    'Trusted DZ presentation taxonomy. Product category strings stay unchanged until LAUNCH-3A.2 generic routing.';
comment on column public.marketplace_categories.code is
    'Stable immutable route-compatible category code managed by trusted backend.';

commit;
