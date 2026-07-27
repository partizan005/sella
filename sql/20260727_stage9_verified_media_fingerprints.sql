-- NEVO security audit — Stage 9
-- Verified media fingerprints for bounded uploads and Gemini image integrity.
-- Apply before deploying API 3C.17.0.

begin;

alter table public.media_assets
    add column if not exists sha256 text,
    add column if not exists width integer,
    add column if not exists height integer,
    add column if not exists duration_seconds numeric(10,3);

alter table public.media_assets
    drop constraint if exists media_assets_sha256_chk,
    add constraint media_assets_sha256_chk
        check (sha256 is null or sha256 ~ '^[0-9a-f]{64}$'),
    drop constraint if exists media_assets_dimensions_chk,
    add constraint media_assets_dimensions_chk
        check (
            (width is null and height is null)
            or (width between 1 and 12000 and height between 1 and 12000)
        ),
    drop constraint if exists media_assets_duration_chk,
    add constraint media_assets_duration_chk
        check (
            duration_seconds is null
            or duration_seconds > 0
        ),
    drop constraint if exists media_assets_verified_shape_chk,
    add constraint media_assets_verified_shape_chk
        check (
            sha256 is null
            or (
                case kind
                    when 'product_image' then
                        mime_type = 'image/jpeg'
                        and width = 900
                        and height = 1200
                        and duration_seconds is null
                    when 'shop_logo' then
                        mime_type = 'image/png'
                        and width = 800
                        and height = 800
                        and duration_seconds is null
                    when 'product_video' then
                        mime_type = 'video/mp4'
                        and width is null
                        and height is null
                        and duration_seconds is not null
                        and duration_seconds <= 30.5
                    else false
                end
            )
        );

-- Keep browser roles unable to alter the server-side registry.
alter table public.media_assets enable row level security;
revoke all on table public.media_assets from public, anon, authenticated;
grant select, insert, update, delete on table public.media_assets to service_role;

-- Defence in depth at Storage level. Existing files are not rewritten.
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

comment on column public.media_assets.sha256 is
    'SHA-256 of bytes accepted by the backend after type, size and shape validation.';
comment on column public.media_assets.width is
    'Verified image width. Null for video and legacy rows.';
comment on column public.media_assets.height is
    'Verified image height. Null for video and legacy rows.';
comment on column public.media_assets.duration_seconds is
    'Verified MP4 duration. Null for images and legacy rows.';

commit;
