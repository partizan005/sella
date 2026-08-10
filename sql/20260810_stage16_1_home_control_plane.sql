-- Stage 16.1 — NEVO Home Control Plane.
-- Applied to production Supabase as migration: stage16_1_home_control_plane.
-- Public browser roles receive no direct table access. Buyer reads flow only
-- through GET /public/home; superadmin mutations flow through the trusted API.

begin;

create table if not exists public.control_media_assets (
    id uuid primary key default gen_random_uuid(),
    kind text not null,
    bucket text not null default 'products',
    object_path text not null unique,
    public_url text not null,
    mime_type text not null,
    size_bytes bigint not null,
    sha256 text not null,
    width integer not null,
    height integer not null,
    created_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    deleted_at timestamptz,
    constraint control_media_assets_kind_check check (kind = 'home_banner'),
    constraint control_media_assets_bucket_check check (bucket = 'products'),
    constraint control_media_assets_public_url_check check (public_url ~ '^https://'),
    constraint control_media_assets_mime_check check (mime_type in ('image/jpeg', 'image/png')),
    constraint control_media_assets_size_check check (size_bytes > 0 and size_bytes <= 4194304),
    constraint control_media_assets_sha256_check check (sha256 ~ '^[0-9a-f]{64}$'),
    constraint control_media_assets_dimensions_check check (
        width between 1200 and 12000
        and height between 500 and 12000
    )
);

create table if not exists public.home_banners (
    id uuid primary key default gen_random_uuid(),
    kicker text not null default '',
    title text not null,
    subtitle text not null default '',
    image_url text not null,
    media_asset_id uuid references public.control_media_assets(id) on delete set null,
    cta_label text not null default 'Смотреть',
    target_type text not null default 'none',
    target_value text,
    position integer not null default 0,
    is_active boolean not null default true,
    starts_at timestamptz,
    ends_at timestamptz,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    archived_at timestamptz,
    constraint home_banners_kicker_length check (char_length(kicker) <= 80),
    constraint home_banners_title_length check (char_length(title) between 1 and 160),
    constraint home_banners_subtitle_length check (char_length(subtitle) <= 220),
    constraint home_banners_cta_length check (char_length(cta_label) between 1 and 40),
    constraint home_banners_image_url_check check (image_url ~ '^https://'),
    constraint home_banners_target_type_check check (target_type in ('none', 'category', 'product', 'shop')),
    constraint home_banners_target_value_check check (
        (target_type = 'none' and target_value is null)
        or (target_type <> 'none' and nullif(btrim(target_value), '') is not null and char_length(target_value) <= 160)
    ),
    constraint home_banners_position_check check (position between 0 and 10000),
    constraint home_banners_version_check check (version > 0),
    constraint home_banners_schedule_check check (starts_at is null or ends_at is null or starts_at < ends_at)
);

create index if not exists home_banners_public_order_idx
    on public.home_banners(position, created_at, id)
    where archived_at is null and is_active = true;

create index if not exists control_media_assets_live_idx
    on public.control_media_assets(created_at desc)
    where deleted_at is null;

alter table public.control_media_assets enable row level security;
alter table public.home_banners enable row level security;

revoke all privileges on table public.control_media_assets from anon, authenticated;
revoke all privileges on table public.home_banners from anon, authenticated;
grant all privileges on table public.control_media_assets to service_role;
grant all privileges on table public.home_banners to service_role;

insert into public.home_banners (
    kicker, title, subtitle, image_url, cta_label,
    target_type, target_value, position, is_active,
    created_by_telegram_id, updated_by_telegram_id
)
select seed.kicker, seed.title, seed.subtitle, seed.image_url, seed.cta_label,
       seed.target_type, seed.target_value, seed.position, true,
       'system', 'system'
from (
    values
        (
            'Nevo · Одежда',
            'Двигайся красиво. Носи достойно.',
            'Повседневное и акцентное',
            'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/banner/hero-clothes.png',
            'Смотреть', 'category', 'clothes', 10
        ),
        (
            'Nevo · Косметика',
            'Уход и beauty',
            'Средства которым хочется возвращаться',
            'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/banner/hero-beauty.png',
            'Смотреть', 'category', 'beauty', 20
        ),
        (
            'Nevo · Парфюм',
            'Аромат, который остаётся в памяти',
            'Парфюмерия и нишевые ароматы',
            'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/banner/hero-perfume.png',
            'Смотреть', 'category', 'perfume', 30
        )
) as seed(kicker, title, subtitle, image_url, cta_label, target_type, target_value, position)
where not exists (select 1 from public.home_banners);

commit;
