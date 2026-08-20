-- Stage P2.17A — DZ Control Plane Categories.
-- Candidate migration only. DO NOT apply to production while the Platega hold is active.
-- Existing products.category text codes remain unchanged in this Stage.

begin;

create table if not exists public.marketplace_categories (
    code text primary key,
    title text not null,
    summary text not null default '',
    image_url text not null,
    media_asset_id uuid references public.control_media_assets(id) on delete set null,
    position integer not null default 0,
    is_visible boolean not null default true,
    is_featured boolean not null default false,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    archived_at timestamptz,
    constraint marketplace_categories_code_ck check (
        char_length(code) between 2 and 40
        and code = lower(code)
        and code ~ '^[a-z0-9][a-z0-9_-]*$'
    ),
    constraint marketplace_categories_title_ck check (char_length(title) between 1 and 80),
    constraint marketplace_categories_summary_ck check (char_length(summary) <= 180),
    constraint marketplace_categories_image_url_ck check (image_url ~ '^https://'),
    constraint marketplace_categories_position_ck check (position between 0 and 10000),
    constraint marketplace_categories_version_ck check (version > 0)
);

create index if not exists marketplace_categories_public_order_idx
    on public.marketplace_categories(position, code)
    where archived_at is null and is_visible = true;

alter table public.marketplace_categories enable row level security;
revoke all privileges on table public.marketplace_categories from anon, authenticated;
grant select, insert, update, delete on table public.marketplace_categories to service_role;

-- Reuse the existing Control Plane media registry. Home banner requirements
-- remain unchanged; category images get their own reviewed dimensions.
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

-- Seed only the five codes that already have working buyer routes today.
-- Their metadata is copied from the current canonical buyer configuration;
-- no new taxonomy is invented by this migration.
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
    'Server-only DZ category presentation taxonomy. Product category codes remain products.category text authority until generic routing migration.';
comment on column public.marketplace_categories.code is
    'Stable route-compatible category code. P2.17A does not permit browser creation or renaming of codes.';

commit;
