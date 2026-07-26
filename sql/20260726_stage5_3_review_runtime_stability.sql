-- NEVO Stage 5.3 — review identity compatibility and stable verified-review writes.
-- Run once before deploying API 3C.13.3.

begin;

-- Telegram identifiers are identities, not arithmetic values. Older NEVO schemas
-- stored this column as bigint, while the verified RPC receives a validated text id.
-- Normalizing to text removes the PostgreSQL assignment mismatch without changing values.
alter table public.reviews
    alter column buyer_telegram_id type text
    using buyer_telegram_id::text;

alter table public.reviews
    alter column product_name type text
    using product_name::text;

alter table public.reviews
    alter column comment type text
    using comment::text;

-- Legacy order_id is retained only for history. Stage 5 uses source_order_id.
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
    end if;
end
$$;

alter table public.reviews
    alter column created_at set default now(),
    alter column updated_at set default now();

update public.reviews
set buyer_telegram_id = trim(buyer_telegram_id),
    updated_at = coalesce(updated_at, created_at, now())
where true;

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
set row_security = off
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
exception
    when others then
        if sqlerrm like 'NEVO_ERROR:%' then
            raise;
        end if;
        raise exception 'NEVO_ERROR:REVIEW_STORAGE'
            using detail = sqlstate, hint = left(sqlerrm, 200);
end;
$$;

revoke all on function public.nevo_save_verified_review(text, text, text, integer, text)
    from public, anon, authenticated;
grant execute on function public.nevo_save_verified_review(text, text, text, integer, text)
    to service_role;

commit;
