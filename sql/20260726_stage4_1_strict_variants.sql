-- NEVO security audit — Stage 4.1
-- Fix strict product variants after Stage 4: every declared size must have an
-- explicit quantity, selected colors must match the seller list, and the
-- PostgreSQL transaction remains the final source of truth.
-- Run after 20260726_stage4_atomic_reservations.sql and before API 3C.11.1.

begin;

-- Canonicalize every already-declared size. A missing/blank/invalid quantity
-- becomes zero, so old products cannot accidentally use the general stock.
update public.products p
set size_stock = (
    select coalesce(
        jsonb_object_agg(
            trim(size_item),
            to_jsonb(
                case
                    when coalesce(p.size_stock->>trim(size_item), '') ~ '^[0-9]+$'
                        then greatest(0, (p.size_stock->>trim(size_item))::integer)
                    else 0
                end
            )
        ),
        '{}'::jsonb
    )
    from regexp_split_to_table(coalesce(p.sizes, ''), '\s*,\s*') size_item
    where trim(size_item) <> ''
)
where trim(coalesce(p.sizes, '')) <> '';

create or replace function public.nevo_csv_canonical(
    csv_value text,
    expected_value text
)
returns text
language sql
immutable
as $$
    select trim(item)
    from regexp_split_to_table(coalesce(csv_value, ''), '\s*,\s*') item
    where lower(trim(item)) = lower(trim(coalesce(expected_value, '')))
      and trim(item) <> ''
    limit 1;
$$;

create or replace function public.nevo_create_checkout_reservation(
    p_buyer_telegram_id text,
    p_checkout_id text,
    p_buyer_name text,
    p_buyer_phone text,
    p_delivery_method text,
    p_payment_method text,
    p_delivery_address text,
    p_items jsonb,
    p_reservation_hours integer default 24
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    normalized_items jsonb;
    verified_items jsonb := '[]'::jsonb;
    existing_orders jsonb;
    current_item jsonb;
    product_snapshot jsonb;
    seller_snapshot jsonb;
    seller_id_value text;
    product_id_value text;
    size_value text;
    color_value text;
    quantity_value integer;
    price_value numeric;
    stock_before_value integer;
    stock_after_value integer;
    stock_scope_value text;
    size_stock_value jsonb;
    order_items jsonb;
    order_total numeric;
    order_id_value text;
    order_address text;
    orders_result jsonb := '[]'::jsonb;
    reservation_until timestamptz;
    grand_total numeric := 0;
    item_for_order jsonb;
    buyer_id_for_order public.orders.buyer_telegram_id%type;
    seller_id_for_order public.orders.seller_id%type;
begin
    if coalesce(trim(p_buyer_telegram_id), '') = '' then
        raise exception 'NEVO_ERROR:AUTH_REQUIRED';
    end if;
    if coalesce(trim(p_checkout_id), '') = '' or length(p_checkout_id) > 100 then
        raise exception 'NEVO_ERROR:INVALID_CHECKOUT_ID';
    end if;
    if p_delivery_method not in ('pickup', 'ozon', 'cdek') then
        raise exception 'NEVO_ERROR:INVALID_DELIVERY_METHOD';
    end if;
    if p_payment_method not in ('online', 'on_delivery', 'ask_seller') then
        raise exception 'NEVO_ERROR:INVALID_PAYMENT_METHOD';
    end if;
    if jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
        raise exception 'NEVO_ERROR:INVALID_ITEMS';
    end if;
    if jsonb_array_length(p_items) > 50 then
        raise exception 'NEVO_ERROR:INVALID_ITEMS';
    end if;

    begin
        select converted.buyer_telegram_id
        into buyer_id_for_order
        from jsonb_populate_record(
            null::public.orders,
            jsonb_build_object('buyer_telegram_id', p_buyer_telegram_id)
        ) converted;
    exception when others then
        raise exception 'NEVO_ERROR:AUTH_REQUIRED';
    end;
    if exists (
        select 1
        from jsonb_array_elements(p_items) item
        where jsonb_typeof(item) <> 'object'
           or trim(coalesce(item->>'id', '')) = ''
           or coalesce(item->>'qty', '') !~ '^[0-9]+$'
    ) then
        raise exception 'NEVO_ERROR:INVALID_ITEMS';
    end if;

    select coalesce(
        jsonb_agg(
            jsonb_build_object(
                'id', product_id,
                'size', nullif(size_value_normalized, ''),
                'color', nullif(color_value_normalized, ''),
                'qty', total_qty
            )
            order by product_id, size_value_normalized, color_value_normalized
        ),
        '[]'::jsonb
    )
    into normalized_items
    from (
        select
            trim(item->>'id') as product_id,
            left(trim(coalesce(item->>'size', '')), 30) as size_value_normalized,
            left(trim(coalesce(item->>'color', '')), 30) as color_value_normalized,
            sum((item->>'qty')::integer)::integer as total_qty
        from jsonb_array_elements(p_items) item
        where trim(coalesce(item->>'id', '')) <> ''
          and coalesce(item->>'qty', '') ~ '^[0-9]+$'
        group by
            trim(item->>'id'),
            left(trim(coalesce(item->>'size', '')), 30),
            left(trim(coalesce(item->>'color', '')), 30)
    ) grouped_items;

    if jsonb_array_length(normalized_items) = 0
       or jsonb_array_length(normalized_items) > 50 then
        raise exception 'NEVO_ERROR:INVALID_ITEMS';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(normalized_items) item
        where (item->>'qty')::integer < 1
           or (item->>'qty')::integer > 100
    ) then
        raise exception 'NEVO_ERROR:INVALID_QUANTITY';
    end if;

    select coalesce(
        jsonb_agg(
            jsonb_build_object(
                'order_id', o.id,
                'seller_id', o.seller_id,
                'items', o.items,
                'total', o.total,
                'reservation_expires_at', o.reservation_expires_at,
                'inventory_state', o.inventory_state
            ) order by o.created_at, o.id
        ),
        '[]'::jsonb
    )
    into existing_orders
    from public.orders o
    where o.checkout_id::text = p_checkout_id
      and o.buyer_telegram_id::text = p_buyer_telegram_id;

    if jsonb_array_length(existing_orders) > 0 then
        select coalesce(sum((item->>'total')::numeric), 0)
        into grand_total
        from jsonb_array_elements(existing_orders) item;

        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'checkout_id', p_checkout_id,
            'orders', existing_orders,
            'total', grand_total
        );
    end if;

    if exists (
        select 1
        from public.orders o
        where o.checkout_id::text = p_checkout_id
          and o.buyer_telegram_id::text <> p_buyer_telegram_id
    ) then
        raise exception 'NEVO_ERROR:CHECKOUT_ID_CONFLICT';
    end if;

    reservation_until := now() + make_interval(hours => greatest(1, least(p_reservation_hours, 72)));

    -- Lock all involved products in a stable order before reading or modifying stock.
    perform 1
    from public.products p
    where p.id::text in (
        select item->>'id'
        from jsonb_array_elements(normalized_items) item
    )
    order by p.id::text
    for update;

    for current_item in
        select item
        from jsonb_array_elements(normalized_items) item
    loop
        product_id_value := current_item->>'id';
        size_value := coalesce(current_item->>'size', '');
        color_value := coalesce(current_item->>'color', '');
        quantity_value := (current_item->>'qty')::integer;

        select to_jsonb(p)
        into product_snapshot
        from public.products p
        where p.id::text = product_id_value
        limit 1;

        if product_snapshot is null then
            raise exception 'NEVO_ERROR:PRODUCT_NOT_FOUND:%', product_id_value;
        end if;

        if coalesce(product_snapshot->'extra_fields'->>'is_published', 'true') = 'false' then
            raise exception 'NEVO_ERROR:PRODUCT_UNAVAILABLE:%', product_id_value;
        end if;

        seller_id_value := trim(coalesce(product_snapshot->>'seller_id', ''));
        if seller_id_value = '' then
            raise exception 'NEVO_ERROR:SELLER_NOT_FOUND:%', product_id_value;
        end if;

        select to_jsonb(s)
        into seller_snapshot
        from public.sellers s
        where s.id::text = seller_id_value
        limit 1;

        if seller_snapshot is null then
            raise exception 'NEVO_ERROR:SELLER_NOT_FOUND:%', seller_id_value;
        end if;
        if lower(coalesce(seller_snapshot->>'active', 'false')) <> 'true'
           or lower(coalesce(seller_snapshot->>'status', 'active')) not in ('', 'active') then
            raise exception 'NEVO_ERROR:SELLER_INACTIVE:%', seller_id_value;
        end if;

        begin
            price_value := (product_snapshot->>'price')::numeric;
        exception when others then
            raise exception 'NEVO_ERROR:INVALID_PRODUCT_PRICE:%', product_id_value;
        end;
        if price_value < 0 or price_value > 10000000 then
            raise exception 'NEVO_ERROR:INVALID_PRODUCT_PRICE:%', product_id_value;
        end if;

        if trim(coalesce(product_snapshot->>'sizes', '')) <> '' then
            size_value := coalesce(
                public.nevo_csv_canonical(product_snapshot->>'sizes', size_value),
                ''
            );
            if trim(size_value) = '' then
                raise exception 'NEVO_ERROR:INVALID_SIZE:%', product_id_value;
            end if;
        elsif trim(size_value) <> '' then
            raise exception 'NEVO_ERROR:INVALID_SIZE:%', product_id_value;
        end if;

        if trim(coalesce(product_snapshot->>'colors', '')) <> '' then
            color_value := coalesce(
                public.nevo_csv_canonical(product_snapshot->>'colors', color_value),
                ''
            );
            if trim(color_value) = '' then
                raise exception 'NEVO_ERROR:INVALID_COLOR:%', product_id_value;
            end if;
        elsif trim(color_value) <> '' then
            raise exception 'NEVO_ERROR:INVALID_COLOR:%', product_id_value;
        end if;

        size_stock_value := product_snapshot->'size_stock';
        if trim(coalesce(product_snapshot->>'sizes', '')) <> '' then
            -- A declared size never falls back to the product-wide stock. Missing
            -- quantity means zero and the variant is unavailable.
            if jsonb_typeof(size_stock_value) <> 'object'
               or trim(size_value) = ''
               or not (size_stock_value ? size_value) then
                raise exception 'NEVO_ERROR:INVALID_SIZE:%', product_id_value;
            end if;
            begin
                stock_before_value := coalesce((size_stock_value->>size_value)::integer, 0);
            exception when others then
                stock_before_value := 0;
            end;
            stock_scope_value := 'size';
        else
            begin
                stock_before_value := coalesce((product_snapshot->>'stock')::integer, 0);
            exception when others then
                stock_before_value := 0;
            end;
            stock_scope_value := 'total';
        end if;

        if stock_before_value < quantity_value then
            raise exception 'NEVO_ERROR:INSUFFICIENT_STOCK:%:%', product_id_value, stock_before_value;
        end if;

        stock_after_value := stock_before_value - quantity_value;

        if stock_scope_value = 'size' then
            update public.products
            set size_stock = jsonb_set(
                coalesce(size_stock, '{}'::jsonb),
                array[size_value],
                to_jsonb(stock_after_value),
                true
            )
            where id::text = product_id_value;
        else
            update public.products
            set stock = stock_after_value
            where id::text = product_id_value;
        end if;

        verified_items := verified_items || jsonb_build_array(
            jsonb_build_object(
                'id', product_snapshot->'id',
                'name', product_snapshot->>'name',
                'qty', quantity_value,
                'price', price_value,
                'size', nullif(size_value, ''),
                'color', nullif(color_value, ''),
                'seller_id', seller_id_value,
                'photo', nullif(product_snapshot->>'photo', ''),
                '_stock_scope', stock_scope_value,
                '_stock_before', stock_before_value,
                '_stock_after', stock_after_value
            )
        );
    end loop;

    for seller_id_value in
        select distinct item->>'seller_id'
        from jsonb_array_elements(verified_items) item
        order by 1
    loop
        select to_jsonb(s)
        into seller_snapshot
        from public.sellers s
        where s.id::text = seller_id_value
        limit 1;

        if p_delivery_method = 'pickup' then
            if trim(coalesce(seller_snapshot->>'pickup_address', '')) = '' then
                raise exception 'NEVO_ERROR:PICKUP_UNAVAILABLE:%', seller_id_value;
            end if;
            order_address := concat_ws(
                ', ',
                nullif(trim(coalesce(seller_snapshot->>'pickup_city', '')), ''),
                trim(seller_snapshot->>'pickup_address')
            );
        else
            order_address := coalesce(p_delivery_address, '');
        end if;

        select
            coalesce(jsonb_agg(
                item - 'seller_id' - '_stock_scope' - '_stock_before' - '_stock_after'
                order by item->>'id', coalesce(item->>'size', ''), coalesce(item->>'color', '')
            ), '[]'::jsonb),
            coalesce(sum((item->>'price')::numeric * (item->>'qty')::integer), 0)
        into order_items, order_total
        from jsonb_array_elements(verified_items) item
        where item->>'seller_id' = seller_id_value;

        order_id_value := 'NV-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10));

        begin
            select converted.seller_id
            into seller_id_for_order
            from jsonb_populate_record(
                null::public.orders,
                jsonb_build_object('seller_id', seller_id_value)
            ) converted;
        exception when others then
            raise exception 'NEVO_ERROR:SELLER_NOT_FOUND:%', seller_id_value;
        end;

        insert into public.orders (
            id,
            buyer_telegram_id,
            buyer_name,
            buyer_phone,
            buyer_address,
            delivery_method,
            payment_method,
            items,
            total,
            status,
            seller_id,
            checkout_id,
            reservation_expires_at,
            inventory_state,
            inventory_cycle
        ) values (
            order_id_value,
            buyer_id_for_order,
            p_buyer_name,
            p_buyer_phone,
            order_address,
            p_delivery_method,
            p_payment_method,
            order_items,
            order_total,
            'pending',
            seller_id_for_order,
            p_checkout_id,
            reservation_until,
            'reserved',
            1
        );

        for item_for_order in
            select item
            from jsonb_array_elements(verified_items) item
            where item->>'seller_id' = seller_id_value
        loop
            insert into public.inventory_movements (
                movement_key,
                checkout_id,
                order_id,
                seller_id,
                product_id,
                variant_size,
                variant_color,
                stock_scope,
                movement_type,
                quantity_delta,
                stock_before,
                stock_after,
                reason
            ) values (
                concat_ws(':', order_id_value, item_for_order->>'id', coalesce(item_for_order->>'size', ''), coalesce(item_for_order->>'color', ''), 'reserve'),
                p_checkout_id,
                order_id_value,
                seller_id_value,
                item_for_order->>'id',
                nullif(item_for_order->>'size', ''),
                nullif(item_for_order->>'color', ''),
                item_for_order->>'_stock_scope',
                'reserve',
                -((item_for_order->>'qty')::integer),
                (item_for_order->>'_stock_before')::integer,
                (item_for_order->>'_stock_after')::integer,
                'checkout_reserved'
            );
        end loop;

        grand_total := grand_total + order_total;
        orders_result := orders_result || jsonb_build_array(
            jsonb_build_object(
                'order_id', order_id_value,
                'seller_id', seller_id_value,
                'items', order_items,
                'total', order_total,
                'reservation_expires_at', reservation_until,
                'inventory_state', 'reserved'
            )
        );
    end loop;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'checkout_id', p_checkout_id,
        'reservation_expires_at', reservation_until,
        'orders', orders_result,
        'total', grand_total
    );
end;
$$;

revoke all on function public.nevo_csv_canonical(text, text)
    from public, anon, authenticated;
revoke all on function public.nevo_create_checkout_reservation(
    text, text, text, text, text, text, text, jsonb, integer
) from public, anon, authenticated;

grant execute on function public.nevo_create_checkout_reservation(
    text, text, text, text, text, text, text, jsonb, integer
) to service_role;

commit;
