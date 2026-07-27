begin;

-- Stage 5.3.3
-- Replace the combined purchase-verification SELECT with explicit step-by-step
-- checks. This avoids a verified order being rejected even when buyer, seller,
-- status and item checks are all individually true.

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
    normalized_buyer_id text;
    normalized_order_id text;
    normalized_product_id text;
    normalized_status text;
    normalized_comment text;
    reviewer_name text;
    saved_review record;
    was_created boolean := false;
    resolved_order_id text;
    has_order_item boolean := false;
begin
    normalized_buyer_id := nullif(btrim(coalesce(p_buyer_telegram_id, '')), '');
    normalized_order_id := nullif(btrim(coalesce(p_order_id, '')), '');
    normalized_product_id := nullif(btrim(coalesce(p_product_id, '')), '');

    if normalized_buyer_id is null
       or normalized_order_id is null
       or normalized_product_id is null then
        raise exception 'NEVO_ERROR:INVALID_REVIEW_TARGET';
    end if;

    if p_stars < 1 or p_stars > 5 then
        raise exception 'NEVO_ERROR:INVALID_STARS';
    end if;

    normalized_comment := nullif(left(btrim(coalesce(p_comment, '')), 2000), '');

    select p.*
    into product_row
    from public.products p
    where p.id::text = normalized_product_id
    limit 1
    for share;

    if not found then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_IN_ORDER';
    end if;

    -- Resolve only the order identity and its seller first. The remaining
    -- purchase requirements are checked explicitly below.
    select o.*
    into order_row
    from public.orders o
    where (
        o.id::text = normalized_order_id
        or o.checkout_id::text = normalized_order_id
    )
      and o.seller_id::text = product_row.seller_id::text
    order by
        case when o.id::text = normalized_order_id then 0 else 1 end,
        o.created_at desc nulls last
    limit 1
    for share;

    if not found then
        raise exception 'NEVO_ERROR:PURCHASE_REQUIRED';
    end if;

    if btrim(coalesce(order_row.buyer_telegram_id::text, ''))
       is distinct from normalized_buyer_id then
        raise exception 'NEVO_ERROR:PURCHASE_REQUIRED';
    end if;

    normalized_status := regexp_replace(
        lower(coalesce(order_row.status, '')),
        '[^a-zа-яё]+',
        '',
        'g'
    );

    if normalized_status not in ('done', 'completed', 'выполнен') then
        raise exception 'NEVO_ERROR:PURCHASE_REQUIRED';
    end if;

    select exists (
        select 1
        from jsonb_array_elements(coalesce(order_row.items::jsonb, '[]'::jsonb)) as item
        where item->>'id' = normalized_product_id
           or item->>'product_id' = normalized_product_id
           or (
               coalesce(item->>'id', item->>'product_id', '') = ''
               and btrim(coalesce(item->>'name', '')) = btrim(coalesce(product_row.name, ''))
           )
    )
    into has_order_item;

    if not has_order_item then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_IN_ORDER';
    end if;

    resolved_order_id := order_row.id::text;

    reviewer_name := coalesce(
        nullif(left(split_part(btrim(coalesce(order_row.buyer_name, '')), ' ', 1), 40), ''),
        'Покупатель NEVO'
    );

    perform pg_advisory_xact_lock(
        hashtextextended(
            normalized_buyer_id || ':' || resolved_order_id || ':' || normalized_product_id,
            0
        )
    );

    select r.id
    into saved_review
    from public.reviews r
    where r.buyer_telegram_id::text = normalized_buyer_id
      and r.source_order_id = resolved_order_id
      and r.product_id = normalized_product_id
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
            normalized_buyer_id,
            p_stars,
            normalized_comment,
            normalized_product_id,
            product_row.seller_id::text,
            resolved_order_id,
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
        'product_id', normalized_product_id,
        'seller_id', product_row.seller_id::text,
        'order_id', resolved_order_id,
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
