-- UI18C — Stores Index + Control Plane merchandising authority.
-- Buyer/browser roles receive no direct table access; reads and mutations flow
-- through the trusted backend. DDL intentionally matches the approved plan.

begin;

create table public.store_merchandising (
    seller_id bigint primary key
        references public.sellers(id) on delete cascade,
    is_visible boolean not null default true,
    is_featured boolean not null default false,
    position integer not null default 1000,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint store_merchandising_position_check
        check (position between 0 and 1000000),
    constraint store_merchandising_version_check
        check (version >= 1),
    constraint store_merchandising_featured_visible_check
        check (not is_featured or is_visible)
);

alter table public.store_merchandising enable row level security;

commit;
