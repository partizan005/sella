-- NEVO Stage 5.1 — per-item reviews + safe legacy shared stock pools.
-- Run once after Stage 5. This restores availability for legacy multi-color products
-- without duplicating their physical stock across colors.

begin;

alter table public.product_variants
    add column if not exists stock_pool_id uuid;

create index if not exists product_variants_stock_pool_idx
    on public.product_variants (stock_pool_id)
    where stock_pool_id is not null;

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conname = 'product_variants_stock_pool_fk'
          and conrelid = 'public.product_variants'::regclass
    ) then
        alter table public.product_variants
            add constraint product_variants_stock_pool_fk
            foreign key (stock_pool_id)
            references public.product_variants(id)
            on delete set null;
    end if;
end
$$;

-- Link every exact legacy color row to the one physical shared pool for its size.
update public.product_variants exact_variant
set stock_pool_id = pool.id,
    updated_at = now()
from public.product_variants pool
where exact_variant.product_id = pool.product_id
  and exact_variant.is_unassigned = false
  and pool.is_unassigned = true
  and pool.color_key = ''
  and exact_variant.size_key = pool.size_key
  and exact_variant.stock_pool_id is null;

create or replace function public.nevo_refresh_product_inventory(p_product_id text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    product_sizes text;
    exact_total integer := 0;
    unassigned_total integer := 0;
    size_totals jsonb;
    status_value text;
begin
    select p.sizes
    into product_sizes
    from public.products p
    where p.id::text = p_product_id
    for update;

    if not found then
        raise exception 'NEVO_ERROR:PRODUCT_NOT_FOUND:%', p_product_id;
    end if;

    -- Count every physical stock source exactly once. Exact SKU rows linked to
    -- one legacy pool are presentation rows and must not multiply the stock.
    select coalesce(sum(source_stock), 0)::integer
    into exact_total
    from (
        select v.id as source_id, v.stock as source_stock
        from public.product_variants v
        where v.product_id = p_product_id
          and v.is_unassigned = false
          and v.stock_pool_id is null
        union all
        select pool.id as source_id, pool.stock as source_stock
        from public.product_variants pool
        where pool.product_id = p_product_id
          and pool.is_unassigned = true
          and exists (
              select 1
              from public.product_variants exact_variant
              where exact_variant.stock_pool_id = pool.id
                and exact_variant.is_unassigned = false
          )
    ) stock_sources;

    select coalesce(sum(v.stock), 0)::integer
    into unassigned_total
    from public.product_variants v
    where v.product_id = p_product_id
      and v.is_unassigned = true;

    status_value := case
        when exists (
            select 1
            from public.product_variants v
            where v.product_id = p_product_id
              and v.is_unassigned = true
        ) then 'needs_setup'
        else 'ready'
    end;

    if trim(coalesce(product_sizes, '')) <> '' then
        -- Build one canonical row per declared size first. PostgreSQL does not
        -- allow a correlated subquery to reference the raw, ungrouped size_item
        -- from the same grouped SELECT, so stock is resolved through LATERAL.
        select coalesce(
            jsonb_object_agg(
                size_option.option_size,
                to_jsonb(coalesce(stock_total.option_stock, 0))
                order by size_option.option_order
            ),
            '{}'::jsonb
        )
        into size_totals
        from (
            select
                trim(s.size_item) as option_size,
                lower(trim(s.size_item)) as option_key,
                min(s.size_ord) as option_order
            from regexp_split_to_table(product_sizes, '\s*,\s*')
                with ordinality as s(size_item, size_ord)
            where trim(s.size_item) <> ''
            group by lower(trim(s.size_item)), trim(s.size_item)
        ) size_option
        left join lateral (
            select coalesce(sum(size_sources.source_stock), 0)::integer as option_stock
            from (
                select exact_variant.id as source_id,
                       exact_variant.stock as source_stock
                from public.product_variants exact_variant
                where exact_variant.product_id = p_product_id
                  and exact_variant.is_unassigned = false
                  and exact_variant.stock_pool_id is null
                  and exact_variant.size_key = size_option.option_key

                union all

                select pool.id as source_id,
                       pool.stock as source_stock
                from public.product_variants pool
                where pool.product_id = p_product_id
                  and pool.is_unassigned = true
                  and pool.size_key = size_option.option_key
                  and exists (
                      select 1
                      from public.product_variants exact_variant
                      where exact_variant.stock_pool_id = pool.id
                        and exact_variant.is_unassigned = false
                        and exact_variant.size_key = size_option.option_key
                  )
            ) size_sources
        ) stock_total on true;

        update public.products
        set stock = 0,
            size_stock = coalesce(size_totals, '{}'::jsonb),
            variant_inventory_status = status_value
        where id::text = p_product_id;
    else
        update public.products
        set stock = exact_total,
            size_stock = null,
            variant_inventory_status = status_value
        where id::text = p_product_id;
    end if;

    return jsonb_build_object(
        'ok', true,
        'product_id', p_product_id,
        'available_stock', exact_total,
        'unassigned_stock', unassigned_total,
        'status', status_value
    );
end;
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
    variant_snapshot public.product_variants%rowtype;
    stock_source_snapshot public.product_variants%rowtype;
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

        select *
        into variant_snapshot
        from public.product_variants v
        where v.product_id = product_id_value
          and v.size_key = lower(trim(coalesce(size_value, '')))
          and v.color_key = lower(trim(coalesce(color_value, '')))
          and v.is_unassigned = false
        for update;

        if not found then
            raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
        end if;

        if variant_snapshot.stock_pool_id is not null then
            select *
            into stock_source_snapshot
            from public.product_variants pool
            where pool.id = variant_snapshot.stock_pool_id
              and pool.product_id = product_id_value
              and pool.is_unassigned = true
            for update;
            if not found then
                raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
            end if;
        else
            stock_source_snapshot := variant_snapshot;
        end if;

        stock_before_value := greatest(0, coalesce(stock_source_snapshot.stock, 0));
        stock_scope_value := 'variant';

        if stock_before_value < quantity_value then
            raise exception 'NEVO_ERROR:INSUFFICIENT_STOCK:%:%', product_id_value, stock_before_value;
        end if;

        stock_after_value := stock_before_value - quantity_value;

        update public.product_variants
        set stock = stock_after_value,
            updated_at = now()
        where id = stock_source_snapshot.id;

        perform public.nevo_refresh_product_inventory(product_id_value);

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

create or replace function public.nevo_transition_order_status(
    p_order_id text,
    p_seller_id text,
    p_new_status text
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    order_snapshot public.orders%rowtype;
    current_item jsonb;
    product_id_value text;
    size_value text;
    color_value text;
    quantity_value integer;
    stock_before_value integer;
    stock_after_value integer;
    stock_scope_value text;
    variant_snapshot public.product_variants%rowtype;
    stock_source_snapshot public.product_variants%rowtype;
    old_cancelled boolean;
    new_cancelled boolean;
    should_confirm boolean;
begin
    select *
    into order_snapshot
    from public.orders
    where id = p_order_id
      and seller_id::text = p_seller_id
    for update;

    if not found then
        raise exception 'NEVO_ERROR:ORDER_NOT_FOUND';
    end if;

    if order_snapshot.status = p_new_status then
        return jsonb_build_object(
            'ok', true,
            'unchanged', true,
            'status', p_new_status,
            'inventory_state', order_snapshot.inventory_state
        );
    end if;

    old_cancelled := public.nevo_status_is_cancelled(order_snapshot.status);
    new_cancelled := public.nevo_status_is_cancelled(p_new_status);
    should_confirm := public.nevo_status_confirms_reservation(p_new_status);

    if not old_cancelled and new_cancelled
       and order_snapshot.inventory_state in ('legacy', 'reserved', 'confirmed') then
        for current_item in
            select item
            from jsonb_array_elements(coalesce(order_snapshot.items, '[]'::jsonb)) item
            order by item->>'id', coalesce(item->>'size', ''), coalesce(item->>'color', '')
        loop
            product_id_value := current_item->>'id';
            size_value := coalesce(current_item->>'size', '');
            color_value := coalesce(current_item->>'color', '');
            quantity_value := greatest(0, coalesce((current_item->>'qty')::integer, 0));

            if quantity_value = 0 then
                continue;
            end if;

            select *
            into variant_snapshot
            from public.product_variants v
            where v.product_id = product_id_value
              and v.size_key = lower(trim(coalesce(size_value, '')))
              and v.color_key = lower(trim(coalesce(color_value, '')))
              and v.is_unassigned = false
            for update;

            if not found and (trim(size_value) = '' or trim(color_value) = '') then
                -- Compatibility for an old active order that was created before
                -- size/color became mandatory. Its returned stock remains
                -- unassigned and therefore cannot be sold until the seller
                -- distributes it through the exact SKU editor.
                insert into public.product_variants (
                    product_id, seller_id, size, color, stock, is_unassigned
                ) values (
                    product_id_value,
                    order_snapshot.seller_id::text,
                    nullif(size_value, ''),
                    null,
                    0,
                    true
                ) on conflict do nothing;

                select *
                into variant_snapshot
                from public.product_variants v
                where v.product_id = product_id_value
                  and v.size_key = lower(trim(coalesce(size_value, '')))
                  and v.color_key = ''
                  and v.is_unassigned = true
                for update;
            end if;

            if not found then
                raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
            end if;

            if variant_snapshot.stock_pool_id is not null then
                select *
                into stock_source_snapshot
                from public.product_variants pool
                where pool.id = variant_snapshot.stock_pool_id
                  and pool.product_id = product_id_value
                  and pool.is_unassigned = true
                for update;
                if not found then
                    raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
                end if;
            else
                stock_source_snapshot := variant_snapshot;
            end if;

            stock_scope_value := 'variant';
            stock_before_value := greatest(0, coalesce(stock_source_snapshot.stock, 0));
            stock_after_value := stock_before_value + quantity_value;

            update public.product_variants
            set stock = stock_after_value,
                updated_at = now()
            where id = stock_source_snapshot.id;

            perform public.nevo_refresh_product_inventory(product_id_value);

            insert into public.inventory_movements (
                movement_key, checkout_id, order_id, seller_id, product_id,
                variant_size, variant_color, stock_scope, movement_type,
                quantity_delta, stock_before, stock_after, reason
            ) values (
                concat_ws(':', order_snapshot.id, product_id_value, size_value, color_value, 'release', coalesce(order_snapshot.inventory_cycle, 1)),
                order_snapshot.checkout_id,
                order_snapshot.id,
                order_snapshot.seller_id::text,
                product_id_value,
                nullif(size_value, ''),
                nullif(color_value, ''),
                stock_scope_value,
                'release',
                quantity_value,
                stock_before_value,
                stock_after_value,
                'seller_cancelled'
            ) on conflict (movement_key) do nothing;
        end loop;

        update public.orders
        set
            status = p_new_status,
            inventory_state = 'released',
            inventory_released_at = now(),
            inventory_release_reason = 'seller_cancelled'
        where id = order_snapshot.id;

    elsif old_cancelled and not new_cancelled
       and order_snapshot.inventory_state in ('released', 'expired') then
        -- Re-reserve atomically. If any item is unavailable, the whole function rolls back.
        perform 1
        from public.products p
        where p.id::text in (
            select item->>'id'
            from jsonb_array_elements(coalesce(order_snapshot.items, '[]'::jsonb)) item
        )
        order by p.id::text
        for update;

        for current_item in
            select item
            from jsonb_array_elements(coalesce(order_snapshot.items, '[]'::jsonb)) item
            order by item->>'id', coalesce(item->>'size', ''), coalesce(item->>'color', '')
        loop
            product_id_value := current_item->>'id';
            size_value := coalesce(current_item->>'size', '');
            color_value := coalesce(current_item->>'color', '');
            quantity_value := greatest(0, coalesce((current_item->>'qty')::integer, 0));

            select *
            into variant_snapshot
            from public.product_variants v
            where v.product_id = product_id_value
              and v.size_key = lower(trim(coalesce(size_value, '')))
              and v.color_key = lower(trim(coalesce(color_value, '')))
              and v.is_unassigned = false
            for update;

            if not found and (trim(size_value) = '' or trim(color_value) = '') then
                -- Compatibility for an old active order that was created before
                -- size/color became mandatory. Its returned stock remains
                -- unassigned and therefore cannot be sold until the seller
                -- distributes it through the exact SKU editor.
                insert into public.product_variants (
                    product_id, seller_id, size, color, stock, is_unassigned
                ) values (
                    product_id_value,
                    order_snapshot.seller_id::text,
                    nullif(size_value, ''),
                    null,
                    0,
                    true
                ) on conflict do nothing;

                select *
                into variant_snapshot
                from public.product_variants v
                where v.product_id = product_id_value
                  and v.size_key = lower(trim(coalesce(size_value, '')))
                  and v.color_key = ''
                  and v.is_unassigned = true
                for update;
            end if;

            if not found then
                raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
            end if;

            if variant_snapshot.stock_pool_id is not null then
                select *
                into stock_source_snapshot
                from public.product_variants pool
                where pool.id = variant_snapshot.stock_pool_id
                  and pool.product_id = product_id_value
                  and pool.is_unassigned = true
                for update;
                if not found then
                    raise exception 'NEVO_ERROR:INVALID_VARIANT:%', product_id_value;
                end if;
            else
                stock_source_snapshot := variant_snapshot;
            end if;

            stock_scope_value := 'variant';
            stock_before_value := greatest(0, coalesce(stock_source_snapshot.stock, 0));

            if stock_before_value < quantity_value then
                raise exception 'NEVO_ERROR:INSUFFICIENT_STOCK:%:%', product_id_value, stock_before_value;
            end if;
            stock_after_value := stock_before_value - quantity_value;

            update public.product_variants
            set stock = stock_after_value,
                updated_at = now()
            where id = stock_source_snapshot.id;

            perform public.nevo_refresh_product_inventory(product_id_value);

            insert into public.inventory_movements (
                movement_key, checkout_id, order_id, seller_id, product_id,
                variant_size, variant_color, stock_scope, movement_type,
                quantity_delta, stock_before, stock_after, reason
            ) values (
                concat_ws(':', order_snapshot.id, product_id_value, size_value, color_value, 're-reserve', coalesce(order_snapshot.inventory_cycle, 1) + 1),
                order_snapshot.checkout_id,
                order_snapshot.id,
                order_snapshot.seller_id::text,
                product_id_value,
                nullif(size_value, ''),
                nullif(color_value, ''),
                stock_scope_value,
                're_reserve',
                -quantity_value,
                stock_before_value,
                stock_after_value,
                'seller_reopened'
            );
        end loop;

        update public.orders
        set
            status = p_new_status,
            inventory_state = case when should_confirm then 'confirmed' else 'reserved' end,
            reservation_expires_at = case
                when should_confirm then reservation_expires_at
                else now() + interval '24 hours'
            end,
            reservation_confirmed_at = case when should_confirm then now() else null end,
            inventory_released_at = null,
            inventory_release_reason = null,
            inventory_cycle = coalesce(inventory_cycle, 1) + 1
        where id = order_snapshot.id;

    else
        update public.orders
        set
            status = p_new_status,
            inventory_state = case
                when inventory_state = 'reserved' and should_confirm then 'confirmed'
                else inventory_state
            end,
            reservation_confirmed_at = case
                when inventory_state = 'reserved' and should_confirm then now()
                else reservation_confirmed_at
            end
        where id = order_snapshot.id;

        if order_snapshot.inventory_state = 'reserved' and should_confirm then
            insert into public.inventory_movements (
                movement_key, checkout_id, order_id, seller_id, product_id,
                variant_size, variant_color, stock_scope, movement_type,
                quantity_delta, reason
            )
            select
                concat_ws(':', order_snapshot.id, item->>'id', coalesce(item->>'size', ''), coalesce(item->>'color', ''), 'confirm', coalesce(order_snapshot.inventory_cycle, 1)),
                order_snapshot.checkout_id,
                order_snapshot.id,
                order_snapshot.seller_id::text,
                item->>'id',
                nullif(item->>'size', ''),
                nullif(item->>'color', ''),
                'variant',
                'confirm',
                0,
                'seller_confirmed'
            from jsonb_array_elements(coalesce(order_snapshot.items, '[]'::jsonb)) item
            on conflict (movement_key) do nothing;
        end if;
    end if;

    return (
        select jsonb_build_object(
            'ok', true,
            'status', o.status,
            'inventory_state', o.inventory_state,
            'reservation_expires_at', o.reservation_expires_at,
            'reservation_confirmed_at', o.reservation_confirmed_at,
            'inventory_released_at', o.inventory_released_at
        )
        from public.orders o
        where o.id = order_snapshot.id
    );
end;
$$;

-- Public buyers see only exact selectable variants. For legacy products the stock
-- value is resolved from the hidden shared pool; seller/internal columns are omitted.
drop view if exists public.product_variant_catalog;
create view public.product_variant_catalog
with (security_barrier = true)
as
select
    exact_variant.id,
    exact_variant.product_id,
    exact_variant.size,
    exact_variant.color,
    case
        when exact_variant.stock_pool_id is not null then coalesce(pool.stock, 0)
        else exact_variant.stock
    end::integer as stock,
    false::boolean as is_unassigned,
    exact_variant.stock_pool_id
from public.product_variants exact_variant
left join public.product_variants pool
  on pool.id = exact_variant.stock_pool_id
 and pool.is_unassigned = true
where exact_variant.is_unassigned = false;

revoke all on table public.product_variants from anon, authenticated;
drop policy if exists product_variants_public_read on public.product_variants;
revoke all on public.product_variant_catalog from public;
grant select on public.product_variant_catalog to anon, authenticated, service_role;
grant select, insert, update, delete on table public.product_variants to service_role;

do $$
declare
    product_row record;
begin
    for product_row in
        select distinct product_id
        from public.product_variants
    loop
        perform public.nevo_refresh_product_inventory(product_row.product_id);
    end loop;
end
$$;

revoke all on function public.nevo_refresh_product_inventory(text) from public, anon, authenticated;
revoke all on function public.nevo_create_checkout_reservation(text, text, text, text, text, text, text, jsonb, integer) from public, anon, authenticated;
revoke all on function public.nevo_transition_order_status(text, text, text) from public, anon, authenticated;

grant execute on function public.nevo_refresh_product_inventory(text) to service_role;
grant execute on function public.nevo_create_checkout_reservation(text, text, text, text, text, text, text, jsonb, integer) to service_role;
grant execute on function public.nevo_transition_order_status(text, text, text) to service_role;

comment on view public.product_variant_catalog is
    'Sanitized public exact-SKU catalog. Legacy multi-color products resolve availability through one hidden shared stock pool until the seller distributes exact quantities.';

commit;
