-- Stage 16.5.6 — terminal orders must not permanently lock current product variants.
-- Applied to production Supabase before code rollout and then verified.

create or replace function public.nevo_replace_product_variants(p_product_id text, p_seller_id text, p_sizes text, p_colors text, p_variants jsonb)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
    size_values text[];
    color_values text[];
    size_value text;
    color_value text;
    canonical_size text;
    canonical_color text;
    raw_item jsonb;
    normalized_variants jsonb := '[]'::jsonb;
    stock_value integer;
    expected_count integer;
    active_item record;
    seller_value text;
begin
    select p.seller_id::text into seller_value from public.products p where p.id::text = p_product_id for update;
    if not found or seller_value <> p_seller_id then raise exception 'NEVO_ERROR:PRODUCT_NOT_FOUND:%', p_product_id; end if;

    select coalesce(array_agg(trim(item) order by ord), array[]::text[]) into size_values
    from regexp_split_to_table(coalesce(p_sizes, ''), '\s*,\s*') with ordinality t(item, ord) where trim(item) <> '';
    select coalesce(array_agg(trim(item) order by ord), array[]::text[]) into color_values
    from regexp_split_to_table(coalesce(p_colors, ''), '\s*,\s*') with ordinality t(item, ord) where trim(item) <> '';

    expected_count := greatest(coalesce(array_length(size_values, 1), 0), 1) * greatest(coalesce(array_length(color_values, 1), 0), 1);
    if expected_count > 200 then raise exception 'NEVO_ERROR:TOO_MANY_VARIANTS'; end if;
    if coalesce(jsonb_typeof(p_variants), '') <> 'array' or jsonb_array_length(p_variants) > 200 then raise exception 'NEVO_ERROR:INVALID_VARIANTS'; end if;

    for active_item in
        select distinct coalesce(item->>'size', '') as variant_size, coalesce(item->>'color', '') as variant_color
        from public.orders o
        cross join lateral jsonb_array_elements(coalesce(o.items, '[]'::jsonb)) item
        where o.inventory_state in ('reserved', 'confirmed')
          and public.nevo_order_status_code(o.status) not in ('done', 'cancelled')
          and item->>'id' = p_product_id
    loop
        if trim(active_item.variant_size) <> '' then
            if not public.nevo_csv_contains(p_sizes, active_item.variant_size) then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        elsif coalesce(array_length(size_values, 1), 0) > 0 then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        if trim(active_item.variant_color) <> '' then
            if not public.nevo_csv_contains(p_colors, active_item.variant_color) then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        elsif coalesce(array_length(color_values, 1), 0) > 0 then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
    end loop;

    for raw_item in select value from jsonb_array_elements(p_variants) loop
        if jsonb_typeof(raw_item) <> 'object' or coalesce(raw_item->>'stock', '') !~ '^[0-9]+$' then raise exception 'NEVO_ERROR:INVALID_VARIANTS'; end if;
        size_value := trim(coalesce(raw_item->>'size', '')); color_value := trim(coalesce(raw_item->>'color', ''));
        canonical_size := null; canonical_color := null;
        if coalesce(array_length(size_values, 1), 0) > 0 then
            canonical_size := public.nevo_csv_canonical(p_sizes, size_value);
            if canonical_size is null then raise exception 'NEVO_ERROR:INVALID_SIZE'; end if;
        elsif size_value <> '' then raise exception 'NEVO_ERROR:INVALID_SIZE'; end if;
        if coalesce(array_length(color_values, 1), 0) > 0 then
            canonical_color := public.nevo_csv_canonical(p_colors, color_value);
            if canonical_color is null then raise exception 'NEVO_ERROR:INVALID_COLOR'; end if;
        elsif color_value <> '' then raise exception 'NEVO_ERROR:INVALID_COLOR'; end if;
        stock_value := (raw_item->>'stock')::integer;
        if stock_value < 0 or stock_value > 1000000 then raise exception 'NEVO_ERROR:INVALID_VARIANTS'; end if;
        if exists (select 1 from jsonb_array_elements(normalized_variants) item where lower(trim(coalesce(item->>'size', ''))) = lower(trim(coalesce(canonical_size, ''))) and lower(trim(coalesce(item->>'color', ''))) = lower(trim(coalesce(canonical_color, '')))) then raise exception 'NEVO_ERROR:DUPLICATE_VARIANT'; end if;
        normalized_variants := normalized_variants || jsonb_build_array(jsonb_build_object('size', canonical_size, 'color', canonical_color, 'stock', stock_value));
    end loop;

    delete from public.product_variants where product_id = p_product_id;
    for size_value in select item from unnest(case when cardinality(size_values) = 0 then array[null::text] else size_values end) as t(item) loop
        for color_value in select item from unnest(case when cardinality(color_values) = 0 then array[null::text] else color_values end) as t(item) loop
            select coalesce((item->>'stock')::integer, 0) into stock_value from jsonb_array_elements(normalized_variants) item
            where lower(trim(coalesce(item->>'size', ''))) = lower(trim(coalesce(size_value, ''))) and lower(trim(coalesce(item->>'color', ''))) = lower(trim(coalesce(color_value, ''))) limit 1;
            stock_value := coalesce(stock_value, 0);
            insert into public.product_variants (product_id, seller_id, size, color, stock, is_unassigned) values (p_product_id, p_seller_id, size_value, color_value, stock_value, false);
        end loop;
    end loop;
    update public.products set sizes = nullif(trim(coalesce(p_sizes, '')), ''), colors = nullif(trim(coalesce(p_colors, '')), '') where id::text = p_product_id and seller_id::text = p_seller_id;
    return public.nevo_refresh_product_inventory(p_product_id);
end;
$function$;

create or replace function public.nevo_guard_product_active_reservations()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $function$
declare reserved_variant record;
begin
    if tg_op = 'DELETE' then
        if exists (
            select 1 from public.orders o cross join lateral jsonb_array_elements(coalesce(o.items, '[]'::jsonb)) item
            where o.inventory_state in ('reserved', 'confirmed')
              and public.nevo_order_status_code(o.status) not in ('done', 'cancelled')
              and item->>'id' = old.id::text
        ) then raise exception 'NEVO_ERROR:PRODUCT_HAS_ACTIVE_RESERVATION'; end if;
        delete from public.product_variants where product_id = old.id::text; return old;
    end if;
    for reserved_variant in
        select distinct coalesce(item->>'size', '') as variant_size, coalesce(item->>'color', '') as variant_color
        from public.orders o cross join lateral jsonb_array_elements(coalesce(o.items, '[]'::jsonb)) item
        where o.inventory_state in ('reserved', 'confirmed')
          and public.nevo_order_status_code(o.status) not in ('done', 'cancelled')
          and item->>'id' = old.id::text
    loop
        if trim(reserved_variant.variant_size) <> '' then
            if not public.nevo_csv_contains(new.sizes, reserved_variant.variant_size) then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        elsif trim(coalesce(new.sizes, '')) <> '' then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        if trim(reserved_variant.variant_color) <> '' then
            if not public.nevo_csv_contains(new.colors, reserved_variant.variant_color) then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
        elsif trim(coalesce(new.colors, '')) <> '' then raise exception 'NEVO_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED'; end if;
    end loop;
    return new;
end;
$function$;

update public.orders
set inventory_state = 'confirmed'
where inventory_state = 'reserved'
  and public.nevo_order_status_code(status) = 'done';
