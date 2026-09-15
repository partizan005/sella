begin;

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
                            when target_variant.stock_pool_id is not null then coalesce(target_pool.stock, 0)
                            else target_variant.stock
                        end,
                        'source_variant_exists', source_variant.id is not null
                    )
                    order by item.order_item_index
                )
                from public.return_request_items item
                left join public.product_variants target_variant
                  on target_variant.product_id = item.product_id
                 and target_variant.size_key = lower(btrim(coalesce(item.exchange_size, '')))
                 and target_variant.color_key = lower(btrim(coalesce(item.exchange_color, '')))
                 and target_variant.is_unassigned = false
                left join public.product_variants target_pool
                  on target_pool.id = target_variant.stock_pool_id
                 and target_pool.is_unassigned = true
                left join public.product_variants source_variant
                  on source_variant.product_id = item.product_id
                 and source_variant.size_key = lower(btrim(coalesce(item.source_size, '')))
                 and source_variant.color_key = lower(btrim(coalesce(item.source_color, '')))
                 and source_variant.is_unassigned = false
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

revoke all on function public.dz_list_seller_returns(text, integer, integer)
from public, anon, authenticated;
grant execute on function public.dz_list_seller_returns(text, integer, integer)
to service_role;

commit;
