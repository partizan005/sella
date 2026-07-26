-- NEVO security audit — Stage 5
-- Verified reviews linked to buyer + completed order + product + seller.
-- Run immediately before deploying API 3C.13.0. Review screens may be briefly unavailable during the migration window.

begin;

create extension if not exists pgcrypto;

alter table public.products
    add column if not exists rating_avg numeric(3,2) not null default 0,
    add column if not exists reviews_count integer not null default 0;

alter table public.sellers
    add column if not exists rating_avg numeric(3,2) not null default 0,
    add column if not exists reviews_count integer not null default 0;

alter table public.reviews
    add column if not exists product_id text,
    add column if not exists seller_id text,
    add column if not exists source_order_id text,
    add column if not exists author_name text,
    add column if not exists verified_purchase boolean not null default false,
    add column if not exists is_visible boolean not null default true,
    add column if not exists updated_at timestamptz;

-- Legacy schemas sometimes made order_id mandatory. Stage 5 uses source_order_id.
do $$
begin
    if exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'reviews'
          and column_name = 'order_id'
    ) then
        execute 'alter table public.reviews alter column order_id drop not null';
        execute $sql$
            update public.reviews
            set source_order_id = coalesce(source_order_id, order_id::text)
            where order_id is not null
        $sql$;
    end if;
end
$$;

update public.reviews
set updated_at = coalesce(updated_at, created_at, now()),
    author_name = nullif(left(trim(coalesce(author_name, '')), 80), ''),
    comment = nullif(left(trim(coalesce(comment, '')), 2000), '')
where true;

-- Only malformed ratings are removed. Valid legacy reviews are preserved.
delete from public.reviews
where stars is null or stars < 1 or stars > 5;

-- A legacy name is linked only when it identifies exactly one current product.
with unique_products as (
    select
        lower(trim(name)) as name_key,
        min(id::text) as product_id,
        min(seller_id::text) as seller_id
    from public.products
    where trim(coalesce(name, '')) <> ''
    group by lower(trim(name))
    having count(*) = 1
)
update public.reviews r
set product_id = coalesce(r.product_id, p.product_id),
    seller_id = coalesce(r.seller_id, p.seller_id)
from unique_products p
where r.product_id is null
  and lower(trim(coalesce(r.product_name, ''))) = p.name_key;

-- A legacy review becomes verified only when its exact buyer/order/product chain is provable.
update public.reviews r
set verified_purchase = true,
    seller_id = p.seller_id::text,
    author_name = coalesce(
        nullif(left(split_part(trim(coalesce(o.buyer_name, '')), ' ', 1), 40), ''),
        'Покупатель NEVO'
    )
from public.orders o,
     public.products p
where p.id::text = r.product_id
  and r.source_order_id = o.id::text
  and o.buyer_telegram_id::text = r.buyer_telegram_id::text
  and o.seller_id::text = p.seller_id::text
  and o.status in ('✔️ Выполнен', 'done', 'Выполнен')
  and exists (
      select 1
      from jsonb_array_elements(coalesce(o.items::jsonb, '[]'::jsonb)) item
      where item->>'id' = r.product_id
         or (
             coalesce(item->>'id', '') = ''
             and trim(coalesce(item->>'name', '')) = trim(coalesce(p.name, ''))
         )
  );

-- Remove legacy "one review per product name" uniqueness. Stage 5 keys reviews by exact order + product.
do $$
declare
    constraint_row record;
    index_row record;
begin
    for constraint_row in
        select c.conname
        from pg_constraint c
        where c.conrelid = 'public.reviews'::regclass
          and c.contype = 'u'
          and pg_get_constraintdef(c.oid) ilike '%buyer_telegram_id%'
          and pg_get_constraintdef(c.oid) ilike '%product_name%'
    loop
        execute format('alter table public.reviews drop constraint if exists %I', constraint_row.conname);
    end loop;

    for index_row in
        select indexname
        from pg_indexes
        where schemaname = 'public'
          and tablename = 'reviews'
          and indexdef ilike '%unique%'
          and indexdef ilike '%buyer_telegram_id%'
          and indexdef ilike '%product_name%'
    loop
        execute format('drop index if exists public.%I', index_row.indexname);
    end loop;
end
$$;

-- Remove only exact duplicate verified records before enforcing uniqueness.
delete from public.reviews older
using public.reviews newer
where older.ctid < newer.ctid
  and older.verified_purchase = true
  and newer.verified_purchase = true
  and older.buyer_telegram_id::text = newer.buyer_telegram_id::text
  and older.source_order_id = newer.source_order_id
  and older.product_id = newer.product_id;

alter table public.reviews
    drop constraint if exists reviews_stars_range_check,
    drop constraint if exists reviews_verified_chain_check,
    drop constraint if exists reviews_comment_length_check,
    drop constraint if exists reviews_author_name_length_check;

alter table public.reviews
    add constraint reviews_stars_range_check
        check (stars between 1 and 5),
    add constraint reviews_verified_chain_check
        check (
            verified_purchase = false
            or (
                product_id is not null
                and seller_id is not null
                and source_order_id is not null
                and buyer_telegram_id is not null
            )
        ),
    add constraint reviews_comment_length_check
        check (comment is null or char_length(comment) <= 2000),
    add constraint reviews_author_name_length_check
        check (author_name is null or char_length(author_name) <= 80);

create unique index if not exists reviews_verified_order_product_uidx
    on public.reviews (buyer_telegram_id, source_order_id, product_id)
    where verified_purchase = true;

create index if not exists reviews_public_product_idx
    on public.reviews (product_id, created_at desc)
    where verified_purchase = true and is_visible = true;

create index if not exists reviews_public_seller_idx
    on public.reviews (seller_id, created_at desc)
    where verified_purchase = true and is_visible = true;

create or replace function public.nevo_recalculate_review_aggregates(
    p_product_id text,
    p_seller_id text
)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
    product_average numeric(3,2) := 0;
    product_count integer := 0;
    seller_average numeric(3,2) := 0;
    seller_count integer := 0;
begin
    if nullif(trim(coalesce(p_product_id, '')), '') is not null then
        select
            coalesce(round(avg(r.stars)::numeric, 2), 0)::numeric(3,2),
            count(*)::integer
        into product_average, product_count
        from public.reviews r
        where r.product_id = p_product_id
          and r.verified_purchase = true
          and r.is_visible = true;

        update public.products
        set rating_avg = product_average,
            reviews_count = product_count
        where id::text = p_product_id;
    end if;

    if nullif(trim(coalesce(p_seller_id, '')), '') is not null then
        select
            coalesce(round(avg(r.stars)::numeric, 2), 0)::numeric(3,2),
            count(*)::integer
        into seller_average, seller_count
        from public.reviews r
        where r.seller_id = p_seller_id
          and r.verified_purchase = true
          and r.is_visible = true;

        update public.sellers
        set rating_avg = seller_average,
            reviews_count = seller_count
        where id::text = p_seller_id;
    end if;
end;
$$;

create or replace function public.nevo_reviews_aggregate_trigger()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if tg_op = 'DELETE' then
        perform public.nevo_recalculate_review_aggregates(old.product_id, old.seller_id);
        return old;
    end if;

    perform public.nevo_recalculate_review_aggregates(new.product_id, new.seller_id);

    if tg_op = 'UPDATE'
       and (old.product_id is distinct from new.product_id
            or old.seller_id is distinct from new.seller_id) then
        perform public.nevo_recalculate_review_aggregates(old.product_id, old.seller_id);
    end if;

    return new;
end;
$$;

drop trigger if exists reviews_recalculate_aggregates on public.reviews;
create trigger reviews_recalculate_aggregates
after insert or update or delete on public.reviews
for each row execute function public.nevo_reviews_aggregate_trigger();

create or replace function public.nevo_save_verified_review(
    p_buyer_telegram_id text,
    p_order_id text,
    p_product_id text,
    p_stars integer,
    p_comment text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    order_row public.orders%rowtype;
    product_row public.products%rowtype;
    normalized_comment text;
    reviewer_name text;
    saved_review record;
    was_created boolean := false;
begin
    if nullif(trim(coalesce(p_buyer_telegram_id, '')), '') is null
       or nullif(trim(coalesce(p_order_id, '')), '') is null
       or nullif(trim(coalesce(p_product_id, '')), '') is null then
        raise exception 'NEVO_ERROR:INVALID_REVIEW_TARGET';
    end if;

    if p_stars < 1 or p_stars > 5 then
        raise exception 'NEVO_ERROR:INVALID_STARS';
    end if;

    normalized_comment := nullif(left(trim(coalesce(p_comment, '')), 2000), '');

    select o.*
    into order_row
    from public.orders o
    where o.id::text = p_order_id
    for share;

    if not found
       or order_row.buyer_telegram_id::text <> p_buyer_telegram_id
       or order_row.status not in ('✔️ Выполнен', 'done', 'Выполнен') then
        raise exception 'NEVO_ERROR:PURCHASE_REQUIRED';
    end if;

    select p.*
    into product_row
    from public.products p
    where p.id::text = p_product_id
    for share;

    if not found or order_row.seller_id::text <> product_row.seller_id::text then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_IN_ORDER';
    end if;

    if not exists (
        select 1
        from jsonb_array_elements(coalesce(order_row.items::jsonb, '[]'::jsonb)) item
        where item->>'id' = p_product_id
           or (
               coalesce(item->>'id', '') = ''
               and trim(coalesce(item->>'name', '')) = trim(coalesce(product_row.name, ''))
           )
    ) then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_IN_ORDER';
    end if;

    reviewer_name := coalesce(
        nullif(left(split_part(trim(coalesce(order_row.buyer_name, '')), ' ', 1), 40), ''),
        'Покупатель NEVO'
    );

    perform pg_advisory_xact_lock(
        hashtextextended(
            p_buyer_telegram_id || ':' || p_order_id || ':' || p_product_id,
            0
        )
    );

    select r.id
    into saved_review
    from public.reviews r
    where r.buyer_telegram_id::text = p_buyer_telegram_id
      and r.source_order_id = p_order_id
      and r.product_id = p_product_id
      and r.verified_purchase = true
    limit 1
    for update;

    if found then
        update public.reviews
        set stars = p_stars,
            comment = normalized_comment,
            author_name = reviewer_name,
            seller_id = product_row.seller_id::text,
            product_name = product_row.name,
            is_visible = true,
            updated_at = now()
        where id = saved_review.id
        returning id, created_at, updated_at
        into saved_review;
    else
        was_created := true;
        insert into public.reviews (
            product_name,
            buyer_telegram_id,
            stars,
            comment,
            product_id,
            seller_id,
            source_order_id,
            author_name,
            verified_purchase,
            is_visible,
            updated_at
        ) values (
            product_row.name,
            p_buyer_telegram_id,
            p_stars,
            normalized_comment,
            p_product_id,
            product_row.seller_id::text,
            p_order_id,
            reviewer_name,
            true,
            true,
            now()
        )
        returning id, created_at, updated_at
        into saved_review;
    end if;

    return jsonb_build_object(
        'ok', true,
        'created', was_created,
        'review_id', saved_review.id::text,
        'product_id', p_product_id,
        'seller_id', product_row.seller_id::text,
        'order_id', p_order_id,
        'stars', p_stars,
        'comment', normalized_comment,
        'author_name', reviewer_name,
        'created_at', saved_review.created_at,
        'updated_at', saved_review.updated_at
    );
end;
$$;

create or replace function public.nevo_delete_verified_review(
    p_buyer_telegram_id text,
    p_review_id text
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    deleted_review record;
begin
    delete from public.reviews r
    where r.id::text = p_review_id
      and r.buyer_telegram_id::text = p_buyer_telegram_id
      and r.verified_purchase = true
    returning r.id, r.product_id, r.seller_id
    into deleted_review;

    if not found then
        raise exception 'NEVO_ERROR:REVIEW_NOT_FOUND';
    end if;

    return jsonb_build_object(
        'ok', true,
        'review_id', deleted_review.id::text,
        'product_id', deleted_review.product_id,
        'seller_id', deleted_review.seller_id
    );
end;
$$;

-- Rebuild official ratings from verified visible reviews only.
update public.products set rating_avg = 0, reviews_count = 0;
update public.sellers set rating_avg = 0, reviews_count = 0;

do $$
declare
    target record;
begin
    for target in
        select distinct product_id, seller_id
        from public.reviews
        where verified_purchase = true
          and product_id is not null
          and seller_id is not null
    loop
        perform public.nevo_recalculate_review_aggregates(target.product_id, target.seller_id);
    end loop;
end
$$;

alter table public.reviews enable row level security;

do $$
declare
    policy_row record;
begin
    for policy_row in
        select schemaname, tablename, policyname
        from pg_policies
        where schemaname = 'public'
          and tablename = 'reviews'
    loop
        execute format(
            'drop policy if exists %I on %I.%I',
            policy_row.policyname,
            policy_row.schemaname,
            policy_row.tablename
        );
    end loop;
end
$$;

revoke all on table public.reviews from anon, authenticated;
grant select, insert, update, delete on table public.reviews to service_role;

revoke all on function public.nevo_save_verified_review(text, text, text, integer, text) from public, anon, authenticated;
revoke all on function public.nevo_delete_verified_review(text, text) from public, anon, authenticated;
revoke all on function public.nevo_recalculate_review_aggregates(text, text) from public, anon, authenticated;
grant execute on function public.nevo_save_verified_review(text, text, text, integer, text) to service_role;
grant execute on function public.nevo_delete_verified_review(text, text) to service_role;
grant execute on function public.nevo_recalculate_review_aggregates(text, text) to service_role;

commit;
