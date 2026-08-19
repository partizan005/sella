-- Stage P2.12C — DZ merchandising collections Control Plane.
-- Candidate migration only. Do not apply to production while the Platega hold is active.

create table if not exists public.merchandising_collections (
    id uuid primary key default gen_random_uuid(),
    key text not null,
    surface text not null default 'home',
    title text not null,
    subtitle text not null default '',
    product_ids bigint[] not null default '{}'::bigint[],
    position integer not null default 0,
    is_active boolean not null default true,
    starts_at timestamp with time zone null,
    ends_at timestamp with time zone null,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamp with time zone not null default now(),
    updated_at timestamp with time zone not null default now(),
    archived_at timestamp with time zone null,

    constraint merchandising_collections_key_ck
        check (
            char_length(key) between 2 and 80
            and key = lower(key)
            and key ~ '^[a-z0-9][a-z0-9-]*$'
        ),
    constraint merchandising_collections_surface_ck
        check (surface = 'home'),
    constraint merchandising_collections_title_ck
        check (char_length(title) between 1 and 80),
    constraint merchandising_collections_subtitle_ck
        check (char_length(subtitle) <= 180),
    constraint merchandising_collections_product_ids_ck
        check (cardinality(product_ids) <= 24 and 0 < all(product_ids)),
    constraint merchandising_collections_position_ck
        check (position between 0 and 10000),
    constraint merchandising_collections_version_ck
        check (version > 0),
    constraint merchandising_collections_created_by_ck
        check (created_by_telegram_id ~ '^[0-9]{1,32}$'),
    constraint merchandising_collections_updated_by_ck
        check (updated_by_telegram_id ~ '^[0-9]{1,32}$'),
    constraint merchandising_collections_window_ck
        check (ends_at is null or starts_at is null or ends_at > starts_at)
);

create unique index if not exists merchandising_collections_surface_key_active_uq
    on public.merchandising_collections (surface, key)
    where archived_at is null;

create index if not exists merchandising_collections_home_active_position_idx
    on public.merchandising_collections (surface, is_active, position, created_at)
    where archived_at is null;

alter table public.merchandising_collections enable row level security;

-- No browser role receives a policy. The trusted backend/service role is the
-- only mutation and read authority for this Control Plane table.
revoke all on table public.merchandising_collections from anon, authenticated;
grant select, insert, update, delete on table public.merchandising_collections to service_role;

comment on table public.merchandising_collections is
    'Server-only DZ merchandising collections managed through verified superadmin Control Plane operations.';
comment on column public.merchandising_collections.product_ids is
    'Ordered product IDs. Backend validates existence/publication at save time; buyer intersects them with trusted public catalog authority.';
