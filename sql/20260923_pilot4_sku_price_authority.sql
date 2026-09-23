-- DZ PILOT-4 — SKU Price Authority
-- Optional exact-SKU prices with product.price as the backward-compatible fallback.
-- Canonical DZ wrappers remain the active runtime authority; legacy NEVO routines
-- continue to own the already-verified inventory reservation/replacement mechanics.

begin;

alter table public.product_variants
    add column if not exists price_override bigint;

alter table public.product_variants
    drop constraint if exists product_variants_price_override_check;
alter table public.product_variants
    add constraint product_variants_price_override_check
    check (
        price_override is null
        or (price_override >= 1 and price_override <= 10000000)
    );

alter table public.product_variants
    drop constraint if exists product_variants_unassigned_price_check;
alter table public.product_variants
    add constraint product_variants_unassigned_price_check
    check (not is_unassigned or price_override is null);

create or replace view public.product_variant_catalog with (security_invoker = true) as
select
    exact_variant.id,
    exact_variant.product_id,
    exact_variant.size,
    exact_variant.color,
    case
        when exact_variant.stock_pool_id is not null then coalesce(pool.stock, 0)
        else exact_variant.stock
    end as stock,
    false as is_unassigned,
    exact_variant.stock_pool_id,
    exact_variant.price_override
from public.product_variants exact_variant
left join public.product_variants pool
  on pool.id = exact_variant.stock_pool_id
 and pool.is_unassigned = true
where exact_variant.is_unassigned = false;

revoke all on table public.product_variant_catalog from public, anon, authenticated, service_role;
grant select on table public.product_variant_catalog to service_role;

create or replace function public.dz_replace_product_variants(
    p_product_id text,
    p_seller_id text,
    p_sizes text,
    p_colors text,
    p_variants jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $function$
declare
    result jsonb;
    raw_item jsonb;
    override_text text;
    override_value bigint;
begin
    if coalesce(jsonb_typeof(p_variants), '') <> 'array' then
        raise exception 'DZ_ERROR:INVALID_VARIANTS';
    end if;

    -- Fail closed before touching inventory. The legacy replacement routine owns
    -- stock/canonical option validation; this wrapper adds the exact-SKU price contract.
    for raw_item in
        select value from jsonb_array_elements(p_variants)
    loop
        if jsonb_typeof(raw_item) <> 'object' then
            raise exception 'DZ_ERROR:INVALID_VARIANTS';
        end if;

        override_text := btrim(coalesce(raw_item->>'price_override', ''));
        if override_text <> '' then
            if override_text !~ '^[0-9]+$' then
                raise exception 'DZ_ERROR:INVALID_VARIANT_PRICE';
            end if;
            override_value := override_text::bigint;
            if override_value < 1 or override_value > 10000000 then
                raise exception 'DZ_ERROR:INVALID_VARIANT_PRICE';
            end if;
        end if;
    end loop;

    begin
        result := public.nevo_replace_product_variants(
            p_product_id,
            p_seller_id,
            p_sizes,
            p_colors,
            p_variants
        );
    exception when others then
        if position('NEVO_ERROR:' in sqlerrm) > 0 then
            raise exception using
                message = replace(sqlerrm, 'NEVO_ERROR:', 'DZ_ERROR:'),
                errcode = sqlstate;
        end if;
        raise;
    end;

    -- nevo_replace_product_variants rebuilds exact rows from scratch, therefore
    -- omitted/null overrides naturally remain NULL and inherit products.price.
    for raw_item in
        select value from jsonb_array_elements(p_variants)
    loop
        override_text := btrim(coalesce(raw_item->>'price_override', ''));
        if override_text = '' then
            continue;
        end if;

        override_value := override_text::bigint;
        update public.product_variants
           set price_override = override_value,
               updated_at = now()
         where product_id = p_product_id
           and seller_id = p_seller_id
           and is_unassigned = false
           and size_key = lower(btrim(coalesce(raw_item->>'size', '')))
           and color_key = lower(btrim(coalesce(raw_item->>'color', '')));

        if not found then
            raise exception 'DZ_ERROR:INVALID_VARIANT';
        end if;
    end loop;

    return result;
end;
$function$;

revoke all on function public.dz_replace_product_variants(
    text, text, text, text, jsonb
) from public, anon, authenticated;
grant execute on function public.dz_replace_product_variants(
    text, text, text, text, jsonb
) to service_role;

create or replace function public.dz_create_checkout_reservation(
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
security invoker
set search_path = ''
as $function$
declare
    checkout_result jsonb;
    order_entry jsonb;
    refreshed_orders jsonb := '[]'::jsonb;
    stored_items jsonb;
    refreshed_items jsonb;
    order_item jsonb;
    order_id_value text;
    product_id_value text;
    size_value text;
    color_value text;
    quantity_value integer;
    effective_price bigint;
    order_total numeric;
    grand_total numeric := 0;
begin
    begin
        checkout_result := public.nevo_create_checkout_reservation(
            p_buyer_telegram_id,
            p_checkout_id,
            p_buyer_name,
            p_buyer_phone,
            p_delivery_method,
            p_payment_method,
            p_delivery_address,
            p_items,
            p_reservation_hours
        );
    exception when others then
        if position('NEVO_ERROR:' in sqlerrm) > 0 then
            raise exception using
                message = replace(sqlerrm, 'NEVO_ERROR:', 'DZ_ERROR:'),
                errcode = sqlstate;
        end if;
        raise;
    end;

    -- Idempotent retries must keep the price snapshot from the original checkout,
    -- even if the seller has changed a current SKU price in the meantime.
    if coalesce((checkout_result->>'reused')::boolean, false) then
        return checkout_result;
    end if;

    for order_entry in
        select value
        from jsonb_array_elements(coalesce(checkout_result->'orders', '[]'::jsonb))
    loop
        order_id_value := btrim(coalesce(order_entry->>'order_id', ''));
        if order_id_value = '' then
            raise exception 'DZ_ERROR:ORDER_NOT_FOUND';
        end if;

        select o.items
          into stored_items
          from public.orders o
         where o.id::text = order_id_value
         for update;

        if not found or jsonb_typeof(stored_items) <> 'array' then
            raise exception 'DZ_ERROR:ORDER_NOT_FOUND';
        end if;

        refreshed_items := '[]'::jsonb;
        order_total := 0;

        for order_item in
            select value from jsonb_array_elements(stored_items)
        loop
            product_id_value := btrim(coalesce(order_item->>'id', ''));
            size_value := btrim(coalesce(order_item->>'size', ''));
            color_value := btrim(coalesce(order_item->>'color', ''));

            begin
                quantity_value := (order_item->>'qty')::integer;
            exception when others then
                raise exception 'DZ_ERROR:INVALID_QUANTITY';
            end;
            if quantity_value < 1 or quantity_value > 100 then
                raise exception 'DZ_ERROR:INVALID_QUANTITY';
            end if;

            select coalesce(v.price_override, p.price)::bigint
              into effective_price
              from public.products p
              join public.product_variants v
                on v.product_id = p.id::text
               and v.size_key = lower(size_value)
               and v.color_key = lower(color_value)
               and v.is_unassigned = false
             where p.id::text = product_id_value
             limit 1;

            if not found then
                raise exception 'DZ_ERROR:INVALID_VARIANT:%', product_id_value;
            end if;
            if effective_price < 0 or effective_price > 10000000 then
                raise exception 'DZ_ERROR:INVALID_VARIANT_PRICE:%', product_id_value;
            end if;

            refreshed_items := refreshed_items || jsonb_build_array(
                jsonb_set(order_item, '{price}', to_jsonb(effective_price), true)
            );
            order_total := order_total + (effective_price * quantity_value);
        end loop;

        update public.orders
           set items = refreshed_items,
               total = order_total
         where id::text = order_id_value;

        order_entry := jsonb_set(order_entry, '{items}', refreshed_items, true);
        order_entry := jsonb_set(order_entry, '{total}', to_jsonb(order_total), true);
        refreshed_orders := refreshed_orders || jsonb_build_array(order_entry);
        grand_total := grand_total + order_total;
    end loop;

    checkout_result := jsonb_set(checkout_result, '{orders}', refreshed_orders, true);
    checkout_result := jsonb_set(checkout_result, '{total}', to_jsonb(grand_total), true);
    return checkout_result;
end;
$function$;

revoke all on function public.dz_create_checkout_reservation(
    text, text, text, text, text, text, text, jsonb, integer
) from public, anon, authenticated;
grant execute on function public.dz_create_checkout_reservation(
    text, text, text, text, text, text, text, jsonb, integer
) to service_role;

notify pgrst, 'reload schema';

commit;
