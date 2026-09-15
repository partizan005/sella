begin;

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
    seller_telegram_id_value text;
begin
    select * into request_snapshot
    from public.return_requests request
    where request.id = p_return_request_id
      and request.buyer_telegram_id = p_buyer_telegram_id
    for update;
    if not found then
        raise exception 'DZ_ERROR:RETURN_REQUEST_NOT_FOUND';
    end if;

    select nullif(btrim(coalesce(seller.telegram_id::text, '')), '')
    into seller_telegram_id_value
    from public.sellers seller
    where seller.id = request_snapshot.seller_id;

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
        notification_value := jsonb_build_object(
            'target_telegram_id', seller_telegram_id_value,
            'event', 'buyer_request_cancelled',
            'request_type', request_snapshot.request_type,
            'order_id', request_snapshot.order_id,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        );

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
        notification_value := jsonb_build_object(
            'target_telegram_id', seller_telegram_id_value,
            'event', 'buyer_return_handed_over',
            'request_type', request_snapshot.request_type,
            'order_id', request_snapshot.order_id,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        );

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
            'target_telegram_id', seller_telegram_id_value,
            'event', 'buyer_refund_confirmed',
            'request_type', request_snapshot.request_type,
            'order_id', request_snapshot.order_id,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        );

    elsif p_action = 'report_refund_problem' then
        if request_snapshot.request_type <> 'return'
           or request_snapshot.refund_status <> 'seller_marked_refunded' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set refund_status = 'disputed', updated_at = now()
        where id = request_snapshot.id;
        notification_value := jsonb_build_object(
            'target_telegram_id', seller_telegram_id_value,
            'event', 'buyer_refund_problem',
            'request_type', request_snapshot.request_type,
            'order_id', request_snapshot.order_id,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        );

    elsif p_action = 'confirm_exchange_received' then
        if request_snapshot.request_type <> 'exchange'
           or request_snapshot.status <> 'exchange_in_transit' then
            raise exception 'DZ_ERROR:RETURN_ACTION_NOT_ALLOWED';
        end if;
        update public.return_requests
        set status = 'completed', completed_at = coalesce(completed_at, now()), updated_at = now()
        where id = request_snapshot.id;
        notification_value := jsonb_build_object(
            'target_telegram_id', seller_telegram_id_value,
            'event', 'buyer_exchange_received',
            'request_type', request_snapshot.request_type,
            'order_id', request_snapshot.order_id,
            'contact_buyer_telegram_id', p_buyer_telegram_id
        );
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

revoke all on function public.dz_buyer_return_action(text, uuid, text)
from public, anon, authenticated;
grant execute on function public.dz_buyer_return_action(text, uuid, text)
to service_role;

commit;
