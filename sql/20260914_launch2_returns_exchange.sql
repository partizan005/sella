-- LAUNCH-2 — Returns & Exchange.
-- Orders stay terminal commerce records. Return lifecycle, quantity authority,
-- exchange reservation and restock decisions are isolated in this domain.
-- Repository migration only: do not apply to live Supabase without a separate GO.

begin;

create extension if not exists pgcrypto;

alter table public.orders
    add column if not exists completed_at timestamptz;

create table public.return_requests (
    id uuid primary key default gen_random_uuid(),
    idempotency_key uuid not null,
    order_id text not null references public.orders(id) on delete restrict,
    seller_id bigint not null references public.sellers(id) on delete restrict,
    buyer_telegram_id text not null,
    request_type text not null,
    reason_code text not null,
    reason_text text,
    status text not null default 'requested',
    refund_status text not null default 'not_required',
    seller_note text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    approved_at timestamptz,
    rejected_at timestamptz,
    received_at timestamptz,
    completed_at timestamptz,
    cancelled_at timestamptz,
    refund_marked_at timestamptz,
    refund_confirmed_at timestamptz,
    constraint return_requests_idempotency_unique
        unique (buyer_telegram_id, idempotency_key),
    constraint return_requests_type_check
        check (request_type in ('return', 'exchange')),
    constraint return_requests_status_check
        check (status in (
            'requested', 'approved', 'rejected', 'return_in_transit',
            'received', 'exchange_preparing', 'exchange_in_transit',
            'completed', 'cancelled'
        )),
    constraint return_requests_refund_status_check
        check (refund_status in (
            'not_required', 'pending', 'seller_marked_refunded',
            'buyer_confirmed', 'disputed'
        )),
    constraint return_requests_reason_code_check
        check (char_length(btrim(reason_code)) between 1 and 80),
    constraint return_requests_reason_text_check
        check (reason_text is null or char_length(reason_text) <= 1000),
    constraint return_requests_seller_note_check
        check (seller_note is null or char_length(seller_note) <= 1000)
);

create table public.return_request_items (
    id uuid primary key default gen_random_uuid(),
    return_request_id uuid not null
        references public.return_requests(id) on delete restrict,
    order_item_index integer not null,
    product_id text not null,
    product_name text not null,
    source_size text,
    source_color text,
    quantity integer not null,
    unit_price numeric(14, 2) not null,
    photo text,
    exchange_size text,
    exchange_color text,
    restock_disposition text not null default 'pending',
    exchange_reserved_at timestamptz,
    exchange_released_at timestamptz,
    exchange_fulfilled_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint return_request_items_request_order_item_unique
        unique (return_request_id, order_item_index),
    constraint return_request_items_order_item_index_check
        check (order_item_index >= 0),
    constraint return_request_items_quantity_check
        check (quantity > 0),
    constraint return_request_items_unit_price_check
        check (unit_price >= 0),
    constraint return_request_items_disposition_check
        check (restock_disposition in ('pending', 'restock', 'non_sellable')),
    constraint return_request_items_exchange_size_check
        check (exchange_size is null or char_length(btrim(exchange_size)) between 1 and 80),
    constraint return_request_items_exchange_color_check
        check (exchange_color is null or char_length(btrim(exchange_color)) between 1 and 80)
);

create index return_requests_buyer_created_idx
    on public.return_requests(buyer_telegram_id, created_at desc);
create index return_requests_seller_status_idx
    on public.return_requests(seller_id, status, created_at desc);
create index return_requests_order_idx
    on public.return_requests(order_id, created_at desc);
create index return_request_items_product_idx
    on public.return_request_items(product_id, source_size, source_color);

alter table public.return_requests enable row level security;
create policy return_requests_deny_all
    on public.return_requests for all to public
    using (false) with check (false);
revoke all on table public.return_requests from anon, authenticated;
grant select, insert, update on table public.return_requests to service_role;

alter table public.return_request_items enable row level security;
create policy return_request_items_deny_all
    on public.return_request_items for all to public
    using (false) with check (false);
revoke all on table public.return_request_items from anon, authenticated;
grant select, insert, update on table public.return_request_items to service_role;

alter table public.shipments
    add column if not exists return_request_id uuid;
alter table public.shipments
    add constraint shipments_return_request_id_fkey
    foreign key (return_request_id)
    references public.return_requests(id)
    on delete restrict;
create unique index shipments_return_request_direction_idx
    on public.shipments(return_request_id, direction)
    where return_request_id is not null;

create or replace function public.dz_set_order_completed_at()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
begin
    if public.nevo_order_status_code(new.status) = 'done'
       and public.nevo_order_status_code(old.status) is distinct from 'done' then
        new.completed_at := coalesce(old.completed_at, now());
    else
        new.completed_at := old.completed_at;
    end if;
    return new;
end;
$function$;

drop trigger if exists dz_orders_set_completed_at on public.orders;
create trigger dz_orders_set_completed_at
before update of status on public.orders
for each row
when (old.status is distinct from new.status)
execute function public.dz_set_order_completed_at();

-- One return-domain inventory owner. It follows the current exact-SKU/shared-pool
-- model and serializes the deterministic movement key before changing stock.
create or replace function public.dz_apply_return_inventory_movement(
    p_movement_key text,
    p_order_id text,
    p_seller_id text,
    p_product_id text,
    p_variant_size text,
    p_variant_color text,
    p_movement_type text,
    p_quantity_delta integer,
    p_reason text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
declare
    variant_snapshot public.product_variants%rowtype;
    stock_source_snapshot public.product_variants%rowtype;
    existing_movement public.inventory_movements%rowtype;
    stock_before_value integer;
    stock_after_value integer;
begin
    if nullif(btrim(coalesce(p_movement_key, '')), '') is null
       or p_movement_type not in ('reserve', 'release')
       or p_quantity_delta is null
       or p_quantity_delta = 0 then
        raise exception 'DZ_ERROR:RETURN_INVENTORY_MOVEMENT_INVALID';
    end if;

    perform pg_advisory_xact_lock(
        hashtextextended('dz:return:inventory:' || p_movement_key, 0)
    );
    select * into existing_movement
    from public.inventory_movements movement
    where movement.movement_key = p_movement_key;
    if found then
        return jsonb_build_object(
            'ok', true,
            'applied', false,
            'stock_before', existing_movement.stock_before,
            'stock_after', existing_movement.stock_after
        );
    end if;

    select * into variant_snapshot
    from public.product_variants variant
    where variant.product_id = p_product_id
      and variant.size_key = lower(btrim(coalesce(p_variant_size, '')))
      and variant.color_key = lower(btrim(coalesce(p_variant_color, '')))
      and variant.is_unassigned = false
    for update;
    if not found then
        if p_quantity_delta < 0 then
            raise exception 'DZ_ERROR:EXCHANGE_VARIANT_UNAVAILABLE';
        end if;
        raise exception 'DZ_ERROR:RETURN_VARIANT_NOT_FOUND';
    end if;

    if variant_snapshot.stock_pool_id is not null then
        select * into stock_source_snapshot
        from public.product_variants pool
        where pool.id = variant_snapshot.stock_pool_id
          and pool.product_id = p_product_id
          and pool.is_unassigned = true
        for update;
        if not found then
            raise exception 'DZ_ERROR:RETURN_VARIANT_NOT_FOUND';
        end if;
    else
        stock_source_snapshot := variant_snapshot;
    end if;

    stock_before_value := greatest(0, coalesce(stock_source_snapshot.stock, 0));
    stock_after_value := stock_before_value + p_quantity_delta;
    if stock_after_value < 0 then
        raise exception 'DZ_ERROR:EXCHANGE_VARIANT_UNAVAILABLE';
    end if;

    update public.product_variants
    set stock = stock_after_value, updated_at = now()
    where id = stock_source_snapshot.id;
    perform public.nevo_refresh_product_inventory(p_product_id);

    insert into public.inventory_movements (
        movement_key, checkout_id, order_id, seller_id, product_id,
        variant_size, variant_color, stock_scope, movement_type,
        quantity_delta, stock_before, stock_after, reason
    ) values (
        p_movement_key, null, p_order_id, p_seller_id, p_product_id,
        nullif(btrim(coalesce(p_variant_size, '')), ''),
        nullif(btrim(coalesce(p_variant_color, '')), ''),
        'variant', p_movement_type, p_quantity_delta,
        stock_before_value, stock_after_value, p_reason
    );

    return jsonb_build_object(
        'ok', true,
        'applied', true,
        'stock_before', stock_before_value,
        'stock_after', stock_after_value
    );
end;
$function$;

create or replace function public.dz_list_buyer_returns(
    p_buyer_telegram_id text,
    p_limit integer default 50,
    p_offset integer default 0
)
returns jsonb
language sql
security definer
set search_path = public, pg_temp
as $function$
    select coalesce(jsonb_agg(payload order by payload->>'created_at' desc), '[]'::jsonb)
    from (
        select jsonb_build_object(
            'id', request.id,
            'order_id', request.order_id,
            'request_type', request.request_type,
            'reason_code', request.reason_code,
            'reason_text', request.reason_text,
            'status', request.status,
            'refund_status', request.refund_status,
            'seller_note', request.seller_note,
            'seller_telegram_id', (
                select seller.telegram_id::text from public.sellers seller
                where seller.id = request.seller_id
            ),
            'shop_name', (
                select seller.shop_name from public.sellers seller
                where seller.id = request.seller_id
            ),
            'created_at', request.created_at,
            'updated_at', request.updated_at,
            'items', coalesce((
                select jsonb_agg(to_jsonb(item) - 'return_request_id' order by item.order_item_index)
                from public.return_request_items item
                where item.return_request_id = request.id
            ), '[]'::jsonb)
        ) as payload
        from public.return_requests request
        where request.buyer_telegram_id = p_buyer_telegram_id
        order by request.created_at desc
        limit greatest(1, least(coalesce(p_limit, 50), 100))
        offset greatest(0, coalesce(p_offset, 0))
    ) rows_for_buyer;
$function$;

create or replace function public.dz_list_seller_returns(
    p_seller_id text,
    p_limit integer default 50,
    p_offset integer default 0
)
returns jsonb
language sql
security definer
set search_path = public, pg_temp
as $function$
    select coalesce(jsonb_agg(payload order by payload->>'created_at' desc), '[]'::jsonb)
    from (
        select jsonb_build_object(
            'id', request.id,
            'order_id', request.order_id,
            'buyer_telegram_id', request.buyer_telegram_id,
            'request_type', request.request_type,
            'reason_code', request.reason_code,
            'reason_text', request.reason_text,
            'status', request.status,
            'refund_status', request.refund_status,
            'seller_note', request.seller_note,
            'created_at', request.created_at,
            'updated_at', request.updated_at,
            'items', coalesce((
                select jsonb_agg(
                    (to_jsonb(item) - 'return_request_id') || jsonb_build_object(
                        'target_stock', case
                            when variant.stock_pool_id is not null then coalesce(pool.stock, 0)
                            else variant.stock
                        end
                    )
                    order by item.order_item_index
                )
                from public.return_request_items item
                left join public.product_variants variant
                  on variant.product_id = item.product_id
                 and variant.size_key = lower(btrim(coalesce(item.exchange_size, '')))
                 and variant.color_key = lower(btrim(coalesce(item.exchange_color, '')))
                 and variant.is_unassigned = false
                left join public.product_variants pool
                  on pool.id = variant.stock_pool_id
                 and pool.is_unassigned = true
                where item.return_request_id = request.id
            ), '[]'::jsonb)
        ) as payload
        from public.return_requests request
        where request.seller_id::text = p_seller_id
        order by request.created_at desc
        limit greatest(1, least(coalesce(p_limit, 50), 100))
        offset greatest(0, coalesce(p_offset, 0))
    ) rows_for_seller;
$function$;

create or replace function public.dz_create_return_request(
    p_buyer_telegram_id text,
    p_order_id text,
    p_order_item_index integer,
    p_quantity integer,
    p_request_type text,
    p_reason_code text,
    p_reason_text text,
    p_idempotency_key uuid,
    p_exchange_size text default null,
    p_exchange_color text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
declare
    order_snapshot public.orders%rowtype;
    existing_request public.return_requests%rowtype;
    existing_item public.return_request_items%rowtype;
    item_snapshot jsonb;
    purchased_quantity integer;
    quantity_already_requested integer;
    product_id_value text;
    product_name_value text;
    source_size_value text;
    source_color_value text;
    unit_price_value numeric(14, 2);
    photo_value text;
    request_id_value uuid;
    seller_telegram_id_value text;
begin
    if nullif(btrim(coalesce(p_buyer_telegram_id, '')), '') is null then
        raise exception 'DZ_ERROR:AUTH_REQUIRED';
    end if;
    if p_quantity is null or p_quantity <= 0 then
        raise exception 'DZ_ERROR:RETURN_QUANTITY_EXCEEDED';
    end if;
    if p_request_type not in ('return', 'exchange') then
        raise exception 'DZ_ERROR:RETURN_TYPE_INVALID';
    end if;

    perform pg_advisory_xact_lock(
        hashtextextended(
            'dz:return:create:' || p_buyer_telegram_id || ':' || p_idempotency_key::text,
            0
        )
    );

    select * into order_snapshot
    from public.orders
    where id = p_order_id
    for update;

    if not found or order_snapshot.buyer_telegram_id::text <> p_buyer_telegram_id then
        raise exception 'DZ_ERROR:ORDER_NOT_FOUND';
    end if;
    if public.nevo_order_status_code(order_snapshot.status) <> 'done' then
        raise exception 'DZ_ERROR:RETURN_ORDER_NOT_DONE';
    end if;

    select * into existing_request
    from public.return_requests request
    where request.buyer_telegram_id = p_buyer_telegram_id
      and request.idempotency_key = p_idempotency_key;
    if found then
        select * into existing_item
        from public.return_request_items item
        where item.return_request_id = existing_request.id
        order by item.order_item_index
        limit 1;
        if existing_request.order_id <> p_order_id
           or existing_request.request_type <> p_request_type
           or existing_request.reason_code <> btrim(p_reason_code)
           or coalesce(existing_request.reason_text, '') <>
              btrim(coalesce(p_reason_text, ''))
           or existing_item.order_item_index <> p_order_item_index
           or existing_item.quantity <> p_quantity
           or lower(btrim(coalesce(existing_item.exchange_size, ''))) <>
              lower(btrim(coalesce(p_exchange_size, '')))
           or lower(btrim(coalesce(existing_item.exchange_color, ''))) <>
              lower(btrim(coalesce(p_exchange_color, ''))) then
            raise exception 'DZ_ERROR:DUPLICATE_IDEMPOTENCY_CONFLICT';
        end if;
        return jsonb_build_object(
            'ok', true,
            'created', false,
            'request_id', existing_request.id,
            'status', existing_request.status
        );
    end if;

    if p_order_item_index is null or p_order_item_index < 0
       or p_order_item_index >= jsonb_array_length(coalesce(order_snapshot.items, '[]'::jsonb)) then
        raise exception 'DZ_ERROR:RETURN_ITEM_NOT_FOUND';
    end if;
    item_snapshot := order_snapshot.items -> p_order_item_index;
    product_id_value := nullif(btrim(coalesce(item_snapshot->>'id', '')), '');
    product_name_value := btrim(coalesce(item_snapshot->>'name', 'Товар'));
    source_size_value := nullif(btrim(coalesce(item_snapshot->>'size', '')), '');
    source_color_value := nullif(btrim(coalesce(item_snapshot->>'color', '')), '');
    photo_value := nullif(btrim(coalesce(item_snapshot->>'photo', '')), '');
    begin
        purchased_quantity := (item_snapshot->>'qty')::integer;
        unit_price_value := (item_snapshot->>'price')::numeric;
    exception when others then
        raise exception 'DZ_ERROR:RETURN_ITEM_NOT_FOUND';
    end;
    if product_id_value is null or purchased_quantity <= 0 or unit_price_value < 0 then
        raise exception 'DZ_ERROR:RETURN_ITEM_NOT_FOUND';
    end if;

    select coalesce(sum(item.quantity), 0)::integer
    into quantity_already_requested
    from public.return_request_items item
    join public.return_requests request on request.id = item.return_request_id
    where request.order_id = order_snapshot.id
      and item.order_item_index = p_order_item_index
      and request.status not in ('rejected', 'cancelled');

    if purchased_quantity - quantity_already_requested < p_quantity then
        raise exception 'DZ_ERROR:RETURN_QUANTITY_EXCEEDED';
    end if;

    if p_request_type = 'exchange' then
        if nullif(btrim(coalesce(p_exchange_size, '')), '') is null
           and nullif(btrim(coalesce(p_exchange_color, '')), '') is null then
            raise exception 'DZ_ERROR:EXCHANGE_VARIANT_REQUIRED';
        end if;
        if lower(btrim(coalesce(source_size_value, ''))) = lower(btrim(coalesce(p_exchange_size, '')))
           and lower(btrim(coalesce(source_color_value, ''))) = lower(btrim(coalesce(p_exchange_color, ''))) then
            raise exception 'DZ_ERROR:EXCHANGE_SAME_VARIANT';
        end if;
        if not exists (
            select 1
            from public.product_variant_catalog variant
        where variant.product_id = product_id_value
              and lower(btrim(coalesce(variant.size, ''))) = lower(btrim(coalesce(p_exchange_size, '')))
              and lower(btrim(coalesce(variant.color, ''))) = lower(btrim(coalesce(p_exchange_color, '')))
              and variant.stock > 0
        ) then
            raise exception 'DZ_ERROR:EXCHANGE_VARIANT_UNAVAILABLE';
        end if;
    end if;

    insert into public.return_requests (
        idempotency_key, order_id, seller_id, buyer_telegram_id,
        request_type, reason_code, reason_text, refund_status
    ) values (
        p_idempotency_key, order_snapshot.id, order_snapshot.seller_id,
        p_buyer_telegram_id, p_request_type, btrim(p_reason_code),
        nullif(btrim(coalesce(p_reason_text, '')), ''),
        case when p_request_type = 'return' then 'pending' else 'not_required' end
    ) returning id into request_id_value;

    insert into public.return_request_items (
        return_request_id, order_item_index, product_id, product_name,
        source_size, source_color, quantity, unit_price, photo,
        exchange_size, exchange_color
    ) values (
        request_id_value, p_order_item_index, product_id_value,
        product_name_value, source_size_value, source_color_value,
        p_quantity, unit_price_value, photo_value,
        case when p_request_type = 'exchange' then nullif(btrim(coalesce(p_exchange_size, '')), '') end,
        case when p_request_type = 'exchange' then nullif(btrim(coalesce(p_exchange_color, '')), '') end
    );

    select nullif(btrim(coalesce(seller.telegram_id::text, '')), '')
    into seller_telegram_id_value
    from public.sellers seller
    where seller.id = order_snapshot.seller_id;

    return jsonb_build_object(
        'ok', true,
        'created', true,
        'request_id', request_id_value,
        'status', 'requested',
        'notification', jsonb_build_object(
            'target_telegram_id', seller_telegram_id_value,
            'event', case when p_request_type = 'exchange'
                then 'new_exchange_request' else 'new_return_request' end,
            'request_type', p_request_type,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        )
    );
end;
$function$;

create or replace function public.dz_buyer_return_action(
    p_buyer_telegram_id text,
    p_return_request_id uuid,
    p_action text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
declare
    request_snapshot public.return_requests%rowtype;
    item_snapshot public.return_request_items%rowtype;
    notification_value jsonb;
begin
    select * into request_snapshot
    from public.return_requests request
    where request.id = p_return_request_id
      and request.buyer_telegram_id = p_buyer_telegram_id
    for update;
    if not found then
        raise exception 'DZ_ERROR:RETURN_REQUEST_NOT_FOUND';
    end if;

    if p_action = 'cancel_requested' then
        if request_snapshot.status not in ('requested', 'approved') then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        if request_snapshot.request_type = 'exchange' then
            for item_snapshot in
                select * from public.return_request_items item
                where item.return_request_id = request_snapshot.id
                order by item.id
                for update
            loop
                if item_snapshot.exchange_reserved_at is not null
                   and item_snapshot.exchange_released_at is null
                   and item_snapshot.exchange_fulfilled_at is null then
                    perform public.dz_apply_return_inventory_movement(
                        concat_ws(':', 'return', request_snapshot.id, item_snapshot.id, 'exchange-release'),
                        request_snapshot.order_id, request_snapshot.seller_id::text,
                        item_snapshot.product_id, item_snapshot.exchange_size,
                        item_snapshot.exchange_color, 'release', item_snapshot.quantity,
                        'exchange_target_released'
                    );
                    update public.return_request_items
                    set exchange_released_at = coalesce(exchange_released_at, now()),
                        updated_at = now()
                    where id = item_snapshot.id;
                end if;
            end loop;
        end if;
        update public.return_requests
        set status = 'cancelled', cancelled_at = coalesce(cancelled_at, now()), updated_at = now()
        where id = request_snapshot.id;

    elsif p_action = 'mark_return_handed_over' then
        if request_snapshot.status <> 'approved' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set status = 'return_in_transit', updated_at = now()
        where id = request_snapshot.id;
        insert into public.shipments (
            order_id, return_request_id, direction, provider,
            recipient_name, recipient_phone, recipient_address,
            declared_value, status, created_by_telegram_id, handed_over_at
        )
        select
            request_snapshot.order_id, request_snapshot.id, 'return_to_seller', 'manual',
            seller.shop_name, seller.phone, seller.pickup_address,
            totals.declared_value, 'handed_over', p_buyer_telegram_id, now()
        from public.sellers seller
        cross join (
            select coalesce(sum(item.unit_price * item.quantity), 0)::bigint as declared_value
            from public.return_request_items item
            where item.return_request_id = request_snapshot.id
        ) totals
        where seller.id = request_snapshot.seller_id
          and nullif(btrim(coalesce(seller.shop_name, '')), '') is not null
          and nullif(btrim(coalesce(seller.phone, '')), '') is not null
          and nullif(btrim(coalesce(seller.pickup_address, '')), '') is not null
        on conflict (return_request_id, direction) where return_request_id is not null
        do nothing;

    elsif p_action = 'confirm_refund_received' then
        if request_snapshot.request_type <> 'return'
           or request_snapshot.refund_status <> 'seller_marked_refunded' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set refund_status = 'buyer_confirmed',
            refund_confirmed_at = coalesce(refund_confirmed_at, now()),
            status = 'completed', completed_at = coalesce(completed_at, now()),
            updated_at = now()
        where id = request_snapshot.id;
        notification_value := jsonb_build_object(
            'target_telegram_id', (
                select seller.telegram_id::text from public.sellers seller
                where seller.id = request_snapshot.seller_id
            ),
            'event', 'buyer_refund_confirmed',
            'request_type', request_snapshot.request_type
        );

    elsif p_action = 'report_refund_problem' then
        if request_snapshot.request_type <> 'return'
           or request_snapshot.refund_status <> 'seller_marked_refunded' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set refund_status = 'disputed', updated_at = now()
        where id = request_snapshot.id;

    elsif p_action = 'confirm_exchange_received' then
        if request_snapshot.request_type <> 'exchange'
           or request_snapshot.status <> 'exchange_in_transit' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set status = 'completed', completed_at = coalesce(completed_at, now()), updated_at = now()
        where id = request_snapshot.id;
    else
        raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
    end if;

    return jsonb_build_object(
        'ok', true,
        'request_id', request_snapshot.id,
        'status', (select status from public.return_requests where id = request_snapshot.id),
        'refund_status', (select refund_status from public.return_requests where id = request_snapshot.id),
        'notification', notification_value
    );
end;
$function$;

create or replace function public.dz_seller_return_action(
    p_seller_id text,
    p_actor_telegram_id text,
    p_return_request_id uuid,
    p_action text,
    p_restock_disposition text default null,
    p_note text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
declare
    request_snapshot public.return_requests%rowtype;
    order_snapshot public.orders%rowtype;
    item_snapshot public.return_request_items%rowtype;
    notification_event text;
begin
    select * into request_snapshot
    from public.return_requests request
    where request.id = p_return_request_id
      and request.seller_id::text = p_seller_id
    for update;
    if not found then
        raise exception 'DZ_ERROR:RETURN_REQUEST_NOT_FOUND';
    end if;

    if p_action = 'approve' then
        if request_snapshot.status <> 'requested' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        if request_snapshot.request_type = 'exchange' then
            for item_snapshot in
                select * from public.return_request_items item
                where item.return_request_id = request_snapshot.id
                order by item.id
                for update
            loop
                perform public.dz_apply_return_inventory_movement(
                    concat_ws(':', 'return', request_snapshot.id, item_snapshot.id, 'exchange-reserve'),
                    request_snapshot.order_id, request_snapshot.seller_id::text,
                    item_snapshot.product_id, item_snapshot.exchange_size,
                    item_snapshot.exchange_color, 'reserve', -item_snapshot.quantity,
                    'exchange_target_reserved'
                );
                update public.return_request_items
                set exchange_reserved_at = coalesce(exchange_reserved_at, now()), updated_at = now()
                where id = item_snapshot.id;
            end loop;
        end if;
        update public.return_requests
        set status = 'approved', approved_at = coalesce(approved_at, now()),
            seller_note = nullif(btrim(coalesce(p_note, '')), ''), updated_at = now()
        where id = request_snapshot.id;
        notification_event := 'approved';

    elsif p_action = 'reject' then
        if request_snapshot.status <> 'requested' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set status = 'rejected', rejected_at = coalesce(rejected_at, now()),
            seller_note = nullif(btrim(coalesce(p_note, '')), ''), updated_at = now()
        where id = request_snapshot.id;
        notification_event := 'rejected';

    elsif p_action = 'mark_received' then
        if request_snapshot.status <> 'return_in_transit' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        if p_restock_disposition not in ('restock', 'non_sellable') then
            raise exception 'DZ_ERROR:RESTOCK_DISPOSITION_REQUIRED';
        end if;
        for item_snapshot in
            select * from public.return_request_items item
            where item.return_request_id = request_snapshot.id
            order by item.id
            for update
        loop
            if p_restock_disposition = 'restock' then
                perform public.dz_apply_return_inventory_movement(
                    concat_ws(':', 'return', request_snapshot.id, item_snapshot.id, 'restock'),
                    request_snapshot.order_id, request_snapshot.seller_id::text,
                    item_snapshot.product_id, item_snapshot.source_size,
                    item_snapshot.source_color, 'release', item_snapshot.quantity,
                    'return_received_restock'
                );
            end if;
            update public.return_request_items
            set restock_disposition = p_restock_disposition, updated_at = now()
            where id = item_snapshot.id;
        end loop;
        update public.return_requests
        set status = 'received', received_at = coalesce(received_at, now()), updated_at = now()
        where id = request_snapshot.id;
        notification_event := 'received';

    elsif p_action = 'mark_refunded' then
        if request_snapshot.request_type <> 'return'
           or request_snapshot.status <> 'received'
           or request_snapshot.refund_status not in ('pending', 'disputed') then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set refund_status = 'seller_marked_refunded',
            refund_marked_at = coalesce(refund_marked_at, now()), updated_at = now()
        where id = request_snapshot.id;
        notification_event := 'refund_marked';

    elsif p_action = 'mark_exchange_preparing' then
        if request_snapshot.request_type <> 'exchange'
           or request_snapshot.status <> 'received' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set status = 'exchange_preparing', updated_at = now()
        where id = request_snapshot.id;

    elsif p_action = 'mark_exchange_handed_over' then
        if request_snapshot.request_type <> 'exchange'
           or request_snapshot.status <> 'exchange_preparing' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        select * into order_snapshot
        from public.orders where id = request_snapshot.order_id;
        update public.return_request_items
        set exchange_fulfilled_at = coalesce(exchange_fulfilled_at, now()), updated_at = now()
        where return_request_id = request_snapshot.id;
        insert into public.inventory_movements (
            movement_key, checkout_id, order_id, seller_id, product_id,
            variant_size, variant_color, stock_scope, movement_type,
            quantity_delta, reason
        )
        select
            concat_ws(':', 'return', request_snapshot.id, item.id, 'exchange-fulfilled'),
            null, request_snapshot.order_id, request_snapshot.seller_id::text,
            item.product_id, item.exchange_size, item.exchange_color,
            'variant', 'confirm', 0, 'exchange_target_fulfilled'
        from public.return_request_items item
        where item.return_request_id = request_snapshot.id
        on conflict (movement_key) do nothing;
        if order_snapshot.id is not null
           and nullif(btrim(coalesce(order_snapshot.buyer_name, '')), '') is not null
           and nullif(btrim(coalesce(order_snapshot.buyer_phone, '')), '') is not null
           and nullif(btrim(coalesce(order_snapshot.buyer_address, '')), '') is not null then
            insert into public.shipments (
                order_id, return_request_id, direction, provider,
                recipient_name, recipient_phone, recipient_address,
                declared_value, status, created_by_telegram_id, handed_over_at
            ) select
                request_snapshot.order_id, request_snapshot.id, 'exchange_to_buyer', 'manual',
                order_snapshot.buyer_name, order_snapshot.buyer_phone,
                order_snapshot.buyer_address,
                coalesce(sum(item.unit_price * item.quantity), 0)::bigint,
                'handed_over', p_actor_telegram_id, now()
            from public.return_request_items item
            where item.return_request_id = request_snapshot.id
            on conflict (return_request_id, direction) where return_request_id is not null
            do nothing;
        end if;
        update public.return_requests
        set status = 'exchange_in_transit', updated_at = now()
        where id = request_snapshot.id;
        notification_event := 'exchange_handed_over';
    else
        raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
    end if;

    return jsonb_build_object(
        'ok', true,
        'request_id', request_snapshot.id,
        'status', (select status from public.return_requests where id = request_snapshot.id),
        'refund_status', (select refund_status from public.return_requests where id = request_snapshot.id),
        'notification', case when notification_event is null then null else jsonb_build_object(
            'target_telegram_id', request_snapshot.buyer_telegram_id,
            'event', notification_event,
            'request_type', request_snapshot.request_type
        ) end
    );
end;
$function$;

revoke all on function public.dz_set_order_completed_at() from public, anon, authenticated;
revoke all on function public.dz_apply_return_inventory_movement(text, text, text, text, text, text, text, integer, text) from public, anon, authenticated;
revoke all on function public.dz_list_buyer_returns(text, integer, integer) from public, anon, authenticated;
revoke all on function public.dz_list_seller_returns(text, integer, integer) from public, anon, authenticated;
revoke all on function public.dz_create_return_request(text, text, integer, integer, text, text, text, uuid, text, text) from public, anon, authenticated;
revoke all on function public.dz_buyer_return_action(text, uuid, text) from public, anon, authenticated;
revoke all on function public.dz_seller_return_action(text, text, uuid, text, text, text) from public, anon, authenticated;

grant execute on function public.dz_list_buyer_returns(text, integer, integer) to service_role;
grant execute on function public.dz_list_seller_returns(text, integer, integer) to service_role;
grant execute on function public.dz_create_return_request(text, text, integer, integer, text, text, text, uuid, text, text) to service_role;
grant execute on function public.dz_buyer_return_action(text, uuid, text) to service_role;
grant execute on function public.dz_seller_return_action(text, text, uuid, text, text, text) to service_role;

comment on table public.return_requests is
    'Server-authoritative return/exchange lifecycle; original orders remain terminal.';
comment on table public.return_request_items is
    'Server snapshots of exact purchased items and optional same-product exchange targets.';

commit;
