begin;

-- Stage 5.3.1
-- Resolve a review target by either the exact seller order id (NV-...)
-- or the shared checkout_id shown by a grouped multi-shop checkout.
-- The function still requires the authenticated buyer, completed status,
-- matching seller, and the exact product inside that order.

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
    resolved_order_id text;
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

    select p.*
    into product_row
    from public.products p
    where p.id::text = p_product_id
    for share;

    if not found then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_IN_ORDER';
    end if;

    select o.*
    into order_row
    from public.orders o
    where o.buyer_telegram_id::text = p_buyer_telegram_id
      and (
          o.id::text = p_order_id
          or o.checkout_id::text = p_order_id
      )
      and o.seller_id::text = product_row.seller_id::text
      and lower(trim(coalesce(o.status, ''))) in (
          'done',
          'completed',
          'выполнен',
          '✔ выполнен',
          '✔️ выполнен',
          '✅ выполнен',
          '☑ выполнен',
          '☑️ выполнен'
      )
      and exists (
          select 1
          from jsonb_array_elements(coalesce(o.items::jsonb, '[]'::jsonb)) item
          where item->>'id' = p_product_id
             or item->>'product_id' = p_product_id
             or (
                 coalesce(item->>'id', item->>'product_id', '') = ''
                 and trim(coalesce(item->>'name', '')) = trim(coalesce(product_row.name, ''))
             )
      )
    order by
        case when o.id::text = p_order_id then 0 else 1 end,
        o.created_at desc nulls last
    limit 1
    for share;

    if not found then
        raise exception 'NEVO_ERROR:PURCHASE_REQUIRED';
    end if;

    resolved_order_id := order_row.id::text;

    reviewer_name := coalesce(
        nullif(left(split_part(trim(coalesce(order_row.buyer_name, '')), ' ', 1), 40), ''),
        'Покупатель NEVO'
    );

    perform pg_advisory_xact_lock(
        hashtextextended(
            p_buyer_telegram_id || ':' || resolved_order_id || ':' || p_product_id,
            0
        )
    );

    select r.id
    into saved_review
    from public.reviews r
    where r.buyer_telegram_id::text = p_buyer_telegram_id
      and r.source_order_id = resolved_order_id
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
        'product_id', p_product_id,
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
