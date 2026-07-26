-- NEVO security audit — Stage 3
-- Backend-only media uploads, ownership registry and storage limits.
-- Run in Supabase SQL Editor after API 3C.10.0 is deployed.

begin;

create table if not exists public.media_assets (
    id uuid primary key default gen_random_uuid(),
    seller_id text not null,
    bucket text not null check (bucket in ('products', 'product-videos')),
    object_path text not null unique,
    kind text not null check (kind in ('product_image', 'product_video', 'shop_logo')),
    mime_type text not null,
    size_bytes bigint not null check (size_bytes > 0),
    created_at timestamptz not null default now(),
    deleted_at timestamptz null
);

create index if not exists media_assets_seller_created_idx
    on public.media_assets (seller_id, created_at desc);

create index if not exists media_assets_active_seller_idx
    on public.media_assets (seller_id)
    where deleted_at is null;

alter table public.media_assets enable row level security;

revoke all on table public.media_assets from anon, authenticated;
grant select, insert, update, delete on table public.media_assets to service_role;

-- Browser clients may still read files from public buckets, but they may no
-- longer create, replace or delete Storage objects with the public key.
revoke insert, update, delete on table storage.objects from anon, authenticated;

-- Defence in depth at the bucket level. Existing objects are not modified.
update storage.buckets
set
    public = true,
    file_size_limit = 4194304,
    allowed_mime_types = array['image/jpeg', 'image/png']::text[]
where id = 'products';

update storage.buckets
set
    public = true,
    file_size_limit = 26214400,
    allowed_mime_types = array['video/mp4']::text[]
where id = 'product-videos';

comment on table public.media_assets is
    'Server-only registry of NEVO media uploaded through verified Telegram sellers.';

commit;
