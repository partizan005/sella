-- NEVO security audit — Stage 4
-- Atomic checkout, 24-hour inventory reservations and idempotent status changes.
-- Run in Supabase SQL Editor immediately before deploying API 3C.11.0.

begin;

create extension if not exists pgcrypto;

alter table public.orders
    alter column checkout_id type text using checkout_id::text;

alter table public.orders
    add column if not exists reservation_expires_at timestamptz,
    add column if not exists inventory_state text,
    add column if not exists reservation_confirmed_at timestamptz,
    add column if not exists inventory_released_at timestamptz,
    add column if not exists inventory_release_reason text,
    add column if not exists inventory_cycle integer not null default 1;

update public.orders
set inventory_state = case
    when lower(coalesce(status, '')) like '%cancel%'
      or lower(coalesce(status, '')) like '%отмен%'
        then 'released'
    else 'legacy'
end
where inventory_state is null;

alter table public.orders
    alter column inventory_state set default 'legacy';

alter table public.orders
    drop constraint if exists orders_inventory_state_check;

alter table public.orders
    add constraint orders_inventory_state_check
    check (inventory_state in ('legacy', 'reserved', 'confirmed', 'released', 'expired'));

-- Replace any legacy delivery-method check with the current supported values.
do $$
declare
    constraint_row record;
begin
    for constraint_row in
        select c.conname
        from pg_constraint c
        join pg_class t on t.oid = c.conrelid
        join pg_namespace n on n.oid = t.relnamespace
        where n.nspname = 'public'
          and t.relname = 'orders'
          and c.contype = 'c'
          and pg_get_constraintdef(c.oid) ilike '%delivery_method%'
    loop
        execute format(
            'alter table public.orders drop constraint %I',
            constraint_row.conname
        );
    end loop;
end $$;

alter table public.orders
    add constraint orders_delivery_method_check
    check (delivery_method in ('pickup', 'ozon', 'cdek'));

create unique index if not exists orders_checkout_seller_unique_idx
    on public.orders (checkout_id, seller_id)
    where checkout_id is not null;

create index if not exists orders_reservation_expiry_idx
    on public.orders (reservation_expires_at)
    where inventory_state = 'reserved';

create table if not exists public.inventory_movements (
    id uuid primary key default gen_random_uuid(),
    movement_key text not null unique,
    checkout_id text,
    order_id text not null,
    seller_id text not null,
    product_id text not null,
    variant_size text,
    variant_color text,
    stock_scope text not null check (stock_scope in ('total', 'size')),
    movement_type text not null check (
        movement_type in ('reserve', 'release', 're_reserve', 'confirm')
    ),
    quantity_delta integer not null,
    stock_before integer,
    stock_after integer,
    reason text,
    created_at timestamptz not null default now()
);

create index if not exists inventory_movements_order_idx
    on public.inventory_movements (order_id, created_at);

create index if not exists inventory_movements_product_idx
    on public.inventory_movements (product_id, created_at desc);

alter table public.inventory_movements enable row level security;
revoke all on table public.inventory_movements from anon, authenticated;
grant select, insert on table public.inventory_movements to service_role;

create or replace function public.nevo_status_is_cancelled(status_value text)
returns boolean
language sql
immutable
as $$
    select lower(coalesce(status_value, '')) like '%cancel%'
        or lower(coalesce(status_value, '')) like '%отмен%';
$$;

create or replace function public.nevo_status_confirms_reservation(status_value text)
returns boolean
language sql
immutable
as $$
    select coalesce(status_value, '') not in ('', 'pending')
       and not public.nevo_status_is_cancelled(status_value);
$$;

create or replace function public.nevo_csv_contains(csv_value text, expected_value text)
returns boolean
language sql
immutable
as $$
    select exists (
        select 1
        from regexp_split_to_table(coalesce(csv_value, ''), '\s*,\s*') item
        where lower(trim(item)) = lower(trim(coalesce(expected_value, '')))
          and trim(item) <> ''
    );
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
            if trim(size_value) = ''
               or not public.nevo_csv_contains(product_snapshot->>'sizes', size_value) then
                raise exception 'NEVO_ERROR:INVALID_SIZE:%', product_id_value;
            end if;
        elsif trim(size_value) <> '' then
            raise exception 'NEVO_ERROR:INVALID_SIZE:%', product_id_value;
        end if;

        if trim(coalesce(product_snapshot->>'colors', '')) <> '' then
            if trim(color_value) = ''
               or not public.nevo_csv_contains(product_snapshot->>'colors', color_value) then
                raise exception 'NEVO_ERROR:INVALID_COLOR:%', product_id_value;
            end if;
        elsif trim(color_value) <> '' then
            raise exception 'NEVO_ERROR:INVALID_COLOR:%', product_id_value;
        end if;

        size_stock_value := product_snapshot->'size_stock';
        if jsonb_typeof(size_stock_value) = 'object'
           and size_stock_value <> '{}'::jsonb then
            if trim(size_value) = '' or not (size_stock_value ? size_value) then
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
    product_snapshot jsonb;
    product_id_value text;
    size_value text;
    color_value text;
    quantity_value integer;
    stock_before_value integer;
    stock_after_value integer;
    stock_scope_value text;
    size_stock_value jsonb;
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

            select to_jsonb(p)
            into product_snapshot
            from public.products p
            where p.id::text = product_id_value
            for update;

            if product_snapshot is null or quantity_value = 0 then
                continue;
            end if;

            size_stock_value := product_snapshot->'size_stock';
            if jsonb_typeof(size_stock_value) = 'object'
               and trim(size_value) <> ''
               and size_stock_value ? size_value then
                stock_scope_value := 'size';
                stock_before_value := coalesce((size_stock_value->>size_value)::integer, 0);
                stock_after_value := stock_before_value + quantity_value;
                update public.products
                set size_stock = jsonb_set(
                    coalesce(size_stock, '{}'::jsonb),
                    array[size_value],
                    to_jsonb(stock_after_value),
                    true
                )
                where id::text = product_id_value;
            else
                stock_scope_value := 'total';
                stock_before_value := coalesce((product_snapshot->>'stock')::integer, 0);
                stock_after_value := stock_before_value + quantity_value;
                update public.products
                set stock = stock_after_value
                where id::text = product_id_value;
            end if;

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

            select to_jsonb(p)
            into product_snapshot
            from public.products p
            where p.id::text = product_id_value
            limit 1;

            if product_snapshot is null then
                raise exception 'NEVO_ERROR:PRODUCT_NOT_FOUND:%', product_id_value;
            end if;

            size_stock_value := product_snapshot->'size_stock';
            if jsonb_typeof(size_stock_value) = 'object'
               and trim(size_value) <> ''
               and size_stock_value ? size_value then
                stock_scope_value := 'size';
                stock_before_value := coalesce((size_stock_value->>size_value)::integer, 0);
            else
                stock_scope_value := 'total';
                stock_before_value := coalesce((product_snapshot->>'stock')::integer, 0);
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
                case
                    when jsonb_typeof(p.size_stock) = 'object'
                     and coalesce(item->>'size', '') <> ''
                     and p.size_stock ? (item->>'size') then 'size'
                    else 'total'
                end,
                'confirm',
                0,
                'seller_confirmed'
            from jsonb_array_elements(coalesce(order_snapshot.items, '[]'::jsonb)) item
            left join public.products p on p.id::text = item->>'id'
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

create or replace function public.nevo_release_expired_reservations(
    p_limit integer default 100
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    expired_order record;
    transition_result jsonb;
    released_orders jsonb := '[]'::jsonb;
    release_count integer := 0;
begin
    for expired_order in
        select id, seller_id
        from public.orders
        where inventory_state = 'reserved'
          and status = 'pending'
          and reservation_expires_at is not null
          and reservation_expires_at <= now()
        order by reservation_expires_at
        limit greatest(1, least(p_limit, 500))
        for update skip locked
    loop
        transition_result := public.nevo_transition_order_status(
            expired_order.id,
            expired_order.seller_id::text,
            '❌ Отменён'
        );

        update public.orders
        set
            inventory_state = 'expired',
            inventory_release_reason = 'reservation_expired'
        where id = expired_order.id;

        update public.inventory_movements
        set reason = 'reservation_expired'
        where order_id = expired_order.id
          and movement_type = 'release'
          and reason = 'seller_cancelled';

        released_orders := released_orders || jsonb_build_array(expired_order.id);
        release_count := release_count + 1;
    end loop;

    return jsonb_build_object(
        'ok', true,
        'released_count', release_count,
        'order_ids', released_orders
    );
end;
$$;


create or replace function public.nevo_guard_product_active_reservations()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    reserved_variant record;
begin
    if tg_op = 'DELETE' then
        if exists (
            select 1
            from public.orders o
            cross join lateral jsonb_array_elements(coalesce(o.items, '[]'::jsonb)) item
            where o.inventory_state in ('reserved', 'confirmed')
              and item->>'id' = old.id::text
        ) then
            raise exception 'NEVO_ERROR:PRODUCT_HAS_ACTIVE_RESERVATION';
        end if;
        return old;
    end if;

    for reserved_variant in
        select distinct coalesce(item->>'size', '') as variant_size
        from public.orders o
        cross join lateral jsonb_array_elements(coalesce(o.items, '[]'::jsonb)) item
        where o.inventory_state in ('reserved', 'confirmed')
          and item->>'id' = old.id::text
          and coalesce(item->>'size', '') <> ''
    loop
        if jsonb_typeof(new.size_stock) <> 'object'
           or not (new.size_stock ? reserved_variant.variant_size) then
            raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED:%', reserved_variant.variant_size;
        end if;
    end loop;

    return new;
end;
$$;

drop trigger if exists nevo_guard_product_active_reservations_trigger
    on public.products;
create trigger nevo_guard_product_active_reservations_trigger
before update or delete on public.products
for each row execute function public.nevo_guard_product_active_reservations();

revoke all on function public.nevo_guard_product_active_reservations()
    from public, anon, authenticated;

revoke all on function public.nevo_status_is_cancelled(text) from public, anon, authenticated;
revoke all on function public.nevo_status_confirms_reservation(text) from public, anon, authenticated;
revoke all on function public.nevo_csv_contains(text, text) from public, anon, authenticated;
revoke all on function public.nevo_create_checkout_reservation(text, text, text, text, text, text, text, jsonb, integer) from public, anon, authenticated;
revoke all on function public.nevo_transition_order_status(text, text, text) from public, anon, authenticated;
revoke all on function public.nevo_release_expired_reservations(integer) from public, anon, authenticated;

grant execute on function public.nevo_create_checkout_reservation(text, text, text, text, text, text, text, jsonb, integer) to service_role;
grant execute on function public.nevo_transition_order_status(text, text, text) to service_role;
grant execute on function public.nevo_release_expired_reservations(integer) to service_role;

comment on table public.inventory_movements is
    'Immutable server-only journal of NEVO stock reservations, releases and confirmations.';

commit;
