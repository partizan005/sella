-- NEVO Stage 13.12.2 - Order State Machine Emergency Fix
-- Replay-safe repository migration.
-- Purpose:
-- 1) replace the corrupted cancellation detector with encoding-independent Unicode escapes;
-- 2) enforce a strict order status state machine at the database boundary;
-- 3) conditionally repair the two historical test cancellations that never released stock.
--
-- The production repair was verified on 2026-08-06.
-- Historical order repair is skipped when those rows do not exist (fresh environments).

begin;

create or replace function public.nevo_order_status_code(status_value text)
returns text
language sql
immutable
as $$
    select case
        when trim(lower(coalesce(status_value, ''))) in ('', 'pending', 'new')
          or position(U&'\043D\043E\0432' in lower(coalesce(status_value, ''))) > 0
            then 'pending'
        when position('cancel' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\043E\0442\043C\0435\043D' in lower(coalesce(status_value, ''))) > 0
            then 'cancelled'
        when position('done' in lower(coalesce(status_value, ''))) > 0
          or position('completed' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\0432\044B\043F\043E\043B\043D' in lower(coalesce(status_value, ''))) > 0
            then 'done'
        when position('ready' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\0433\043E\0442\043E\0432' in lower(coalesce(status_value, ''))) > 0
            then 'ready'
        when position('shipped' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\043E\0442\043F\0440\0430\0432' in lower(coalesce(status_value, ''))) > 0
            then 'shipped'
        when position('assembly' in lower(coalesce(status_value, ''))) > 0
          or position('accepted' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\0441\0431\043E\0440\043A' in lower(coalesce(status_value, ''))) > 0
          or position(U&'\043F\0440\0438\043D\044F\0442' in lower(coalesce(status_value, ''))) > 0
            then 'assembly'
        else 'unknown'
    end;
$$;

create or replace function public.nevo_status_is_cancelled(status_value text)
returns boolean
language sql
immutable
as $$
    select public.nevo_order_status_code(status_value) = 'cancelled';
$$;

create or replace function public.nevo_status_confirms_reservation(status_value text)
returns boolean
language sql
immutable
as $$
    select public.nevo_order_status_code(status_value)
        in ('assembly', 'ready', 'shipped', 'done');
$$;

create or replace function public.nevo_enforce_order_status_transition()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    old_code text;
    new_code text;
    transition_allowed boolean := false;
begin
    if new.status is not distinct from old.status then
        return new;
    end if;

    old_code := public.nevo_order_status_code(old.status);
    new_code := public.nevo_order_status_code(new.status);

    if old_code = 'unknown' or new_code = 'unknown' then
        raise exception 'NEVO_ERROR:UNKNOWN_ORDER_STATUS:%:%', old.status, new.status;
    end if;

    if old_code in ('done', 'cancelled') then
        raise exception 'NEVO_ERROR:ORDER_STATUS_TERMINAL:%', old_code;
    end if;

    transition_allowed := case old_code
        when 'pending' then new_code in ('assembly', 'cancelled')
        when 'assembly' then new_code in ('ready', 'shipped', 'cancelled')
        when 'ready' then new_code in ('done', 'cancelled')
        when 'shipped' then new_code in ('done', 'cancelled')
        else false
    end;

    if not transition_allowed then
        raise exception 'NEVO_ERROR:INVALID_ORDER_STATUS_TRANSITION:%:%', old_code, new_code;
    end if;

    return new;
end;
$$;

drop trigger if exists nevo_orders_status_transition_guard on public.orders;
create trigger nevo_orders_status_transition_guard
before update of status on public.orders
for each row
execute function public.nevo_enforce_order_status_transition();

revoke all on function public.nevo_order_status_code(text)
    from public, anon, authenticated;
revoke all on function public.nevo_status_is_cancelled(text)
    from public, anon, authenticated;
revoke all on function public.nevo_status_confirms_reservation(text)
    from public, anon, authenticated;
revoke all on function public.nevo_enforce_order_status_transition()
    from public, anon, authenticated;

grant execute on function public.nevo_order_status_code(text) to service_role;
grant execute on function public.nevo_status_is_cancelled(text) to service_role;
grant execute on function public.nevo_status_confirms_reservation(text) to service_role;

-- Idempotent repair for the two orders proven by inventory_movements to have
-- reserved one unit each, reached cancelled status, but never created a release.
do $repair$
declare
    target_order_id text;
    order_snapshot public.orders%rowtype;
    current_item jsonb;
    product_id_value text;
    size_value text;
    color_value text;
    quantity_value integer;
    exact_variant_id uuid;
    stock_pool_id_value uuid;
    stock_source_id uuid;
    stock_before_value integer;
    stock_after_value integer;
    movement_id uuid;
    movement_key_value text;
begin
    foreach target_order_id in array array[
        'NV-23ECA67306',
        'NV-04607087F2'
    ]
    loop
        select *
        into order_snapshot
        from public.orders
        where id = target_order_id
        for update;

        if not found then
            -- Fresh/rebuilt environments do not contain these historical rows.
            continue;
        end if;

        if public.nevo_order_status_code(order_snapshot.status) <> 'cancelled' then
            raise exception 'NEVO_ERROR:REPAIR_ORDER_NOT_CANCELLED:%:%',
                target_order_id,
                order_snapshot.status;
        end if;

        if order_snapshot.inventory_state = 'released' then
            continue;
        end if;

        if order_snapshot.inventory_state not in ('reserved', 'confirmed') then
            raise exception 'NEVO_ERROR:REPAIR_INVALID_INVENTORY_STATE:%:%',
                target_order_id,
                order_snapshot.inventory_state;
        end if;

        if not exists (
            select 1
            from public.inventory_movements movement
            where movement.order_id = target_order_id
              and movement.movement_type = 'reserve'
        ) then
            raise exception 'NEVO_ERROR:REPAIR_RESERVE_MOVEMENT_MISSING:%', target_order_id;
        end if;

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

            exact_variant_id := null;
            stock_pool_id_value := null;
            stock_source_id := null;
            movement_id := null;

            select variant.id, variant.stock_pool_id
            into exact_variant_id, stock_pool_id_value
            from public.product_variants variant
            where variant.product_id = product_id_value
              and variant.size_key = lower(trim(coalesce(size_value, '')))
              and variant.color_key = lower(trim(coalesce(color_value, '')))
              and variant.is_unassigned = false
            for update;

            if exact_variant_id is null then
                raise exception 'NEVO_ERROR:REPAIR_VARIANT_NOT_FOUND:%:%:%',
                    product_id_value,
                    size_value,
                    color_value;
            end if;

            stock_source_id := coalesce(stock_pool_id_value, exact_variant_id);

            select greatest(0, coalesce(variant.stock, 0))
            into stock_before_value
            from public.product_variants variant
            where variant.id = stock_source_id
            for update;

            if not found then
                raise exception 'NEVO_ERROR:REPAIR_STOCK_SOURCE_NOT_FOUND:%', stock_source_id;
            end if;

            stock_after_value := stock_before_value + quantity_value;
            movement_key_value := concat_ws(
                ':',
                order_snapshot.id,
                product_id_value,
                size_value,
                color_value,
                'release',
                coalesce(order_snapshot.inventory_cycle, 1)
            );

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
                movement_key_value,
                order_snapshot.checkout_id,
                order_snapshot.id,
                order_snapshot.seller_id::text,
                product_id_value,
                nullif(size_value, ''),
                nullif(color_value, ''),
                'variant',
                'release',
                quantity_value,
                stock_before_value,
                stock_after_value,
                'repair_cancelled_status_encoding'
            )
            on conflict (movement_key) do nothing
            returning id into movement_id;

            if movement_id is not null then
                update public.product_variants
                set stock = stock_after_value,
                    updated_at = now()
                where id = stock_source_id;

                perform public.nevo_refresh_product_inventory(product_id_value);
            end if;
        end loop;

        update public.orders
        set inventory_state = 'released',
            inventory_released_at = coalesce(inventory_released_at, now()),
            inventory_release_reason = 'repair_cancelled_status_encoding'
        where id = order_snapshot.id;
    end loop;
end;
$repair$;

commit;

-- One-result verification block.
with repaired_orders as (
    select
        orders.id,
        orders.status,
        orders.inventory_state,
        orders.inventory_released_at,
        orders.inventory_release_reason,
        count(movements.id) filter (where movements.movement_type = 'reserve') as reserve_count,
        count(movements.id) filter (where movements.movement_type = 'release') as release_count,
        coalesce(sum(movements.quantity_delta), 0) as net_inventory_delta
    from public.orders orders
    left join public.inventory_movements movements
      on movements.order_id = orders.id
    where orders.id in ('NV-23ECA67306', 'NV-04607087F2')
    group by
        orders.id,
        orders.status,
        orders.inventory_state,
        orders.inventory_released_at,
        orders.inventory_release_reason
),
stock_snapshot as (
    select
        exact_variant.product_id,
        exact_variant.size,
        exact_variant.color,
        exact_variant.id as exact_variant_id,
        exact_variant.stock_pool_id,
        exact_variant.stock as exact_variant_stock,
        pool.stock as shared_pool_stock
    from public.product_variants exact_variant
    left join public.product_variants pool
      on pool.id = exact_variant.stock_pool_id
    where exact_variant.product_id = '41'
      and exact_variant.size_key = 's'
      and exact_variant.color_key = lower(U&'\0427\0451\0440\043D\044B\0439')
      and exact_variant.is_unassigned = false
)
select
    public.nevo_status_is_cancelled(U&'\041E\0442\043C\0435\043D\0451\043D') as cancelled_is_recognized,
    public.nevo_status_confirms_reservation(U&'\041E\0442\043C\0435\043D\0451\043D') as cancelled_confirms_reservation,
    to_regprocedure('public.nevo_enforce_order_status_transition()') is not null as transition_guard_installed,
    (select jsonb_agg(to_jsonb(repaired_orders) order by repaired_orders.id) from repaired_orders) as repaired_orders,
    (select to_jsonb(stock_snapshot) from stock_snapshot) as current_stock;
