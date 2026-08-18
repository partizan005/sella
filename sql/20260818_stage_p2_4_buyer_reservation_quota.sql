begin;

create or replace function public.nevo_guard_buyer_active_reservation_quota()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_active_checkouts integer := 0;
    v_active_units bigint := 0;
    v_item jsonb;
    v_new_units bigint := 0;
    v_qty bigint;
    v_qty_text text;
    v_same_checkout_exists boolean := false;
begin
    if new.inventory_state is distinct from 'reserved' then
        return new;
    end if;

    if coalesce(trim(new.buyer_telegram_id), '') = ''
       or coalesce(trim(new.checkout_id), '') = ''
       or new.reservation_expires_at is null
       or new.reservation_expires_at <= now() then
        raise exception 'NEVO_ERROR:INVALID_RESERVATION_QUOTA_INPUT'
            using errcode = 'P0001';
    end if;

    if jsonb_typeof(new.items) is distinct from 'array' then
        raise exception 'NEVO_ERROR:INVALID_ITEMS'
            using errcode = 'P0001';
    end if;
    if jsonb_array_length(new.items) = 0 then
        raise exception 'NEVO_ERROR:INVALID_ITEMS'
            using errcode = 'P0001';
    end if;

    for v_item in
        select value
        from jsonb_array_elements(new.items)
    loop
        if jsonb_typeof(v_item) is distinct from 'object' then
            raise exception 'NEVO_ERROR:INVALID_ITEMS'
                using errcode = 'P0001';
        end if;

        v_qty_text := coalesce(v_item ->> 'qty', '');
        if v_qty_text !~ '^[1-9][0-9]{0,2}$' then
            raise exception 'NEVO_ERROR:INVALID_QUANTITY'
                using errcode = 'P0001';
        end if;

        v_qty := v_qty_text::bigint;
        if v_qty > 100 then
            raise exception 'NEVO_ERROR:INVALID_QUANTITY'
                using errcode = 'P0001';
        end if;
        v_new_units := v_new_units + v_qty;
    end loop;

    perform pg_advisory_xact_lock(
        hashtextextended(
            'nevo-buyer-reservation:' || trim(new.buyer_telegram_id),
            0
        )
    );

    select exists (
        select 1
        from public.orders o
        where o.buyer_telegram_id = new.buyer_telegram_id
          and o.checkout_id = new.checkout_id
          and o.inventory_state = 'reserved'
          and o.reservation_expires_at > now()
          and public.nevo_order_status_code(o.status) not in ('done', 'cancelled')
    )
    into v_same_checkout_exists;

    select
        count(distinct o.checkout_id)::integer,
        coalesce(sum(
            case
                when jsonb_typeof(item.value) = 'object'
                 and coalesce(item.value ->> 'qty', '') ~ '^[1-9][0-9]{0,2}$'
                 and (item.value ->> 'qty')::bigint <= 100
                    then (item.value ->> 'qty')::bigint
                else 0
            end
        ), 0)::bigint
    into v_active_checkouts, v_active_units
    from public.orders o
    left join lateral jsonb_array_elements(
        case
            when jsonb_typeof(o.items) = 'array' then o.items
            else '[]'::jsonb
        end
    ) item on true
    where o.buyer_telegram_id = new.buyer_telegram_id
      and o.checkout_id is not null
      and o.inventory_state = 'reserved'
      and o.reservation_expires_at > now()
      and public.nevo_order_status_code(o.status) not in ('done', 'cancelled');

    if not v_same_checkout_exists and v_active_checkouts >= 3 then
        raise exception 'NEVO_ERROR:BUYER_ACTIVE_RESERVATION_LIMIT:3'
            using errcode = 'P0001';
    end if;

    if v_active_units + v_new_units > 50 then
        raise exception 'NEVO_ERROR:BUYER_ACTIVE_RESERVED_UNITS_LIMIT:50'
            using errcode = 'P0001';
    end if;

    return new;
end;
$$;

revoke all on function public.nevo_guard_buyer_active_reservation_quota()
from public;
revoke all on function public.nevo_guard_buyer_active_reservation_quota()
from anon;
revoke all on function public.nevo_guard_buyer_active_reservation_quota()
from authenticated;

drop trigger if exists nevo_guard_buyer_active_reservation_quota_trigger
on public.orders;
create trigger nevo_guard_buyer_active_reservation_quota_trigger
before insert on public.orders
for each row
execute function public.nevo_guard_buyer_active_reservation_quota();

create index if not exists orders_buyer_active_reservation_idx
on public.orders (buyer_telegram_id, checkout_id, reservation_expires_at)
where inventory_state = 'reserved';

comment on function public.nevo_guard_buyer_active_reservation_quota() is
'Stage P2.4: serializes unpaid buyer reservations and caps each buyer at three active checkouts and fifty active units.';

commit;
