-- RECONCILIATION NOTE (2026-09-18):
-- Live production already contains the LAUNCH-1 shipment table/function/trigger.
-- This file restores repository provenance and clean-environment ordering only.
-- Do NOT reapply this SQL to current production. LAUNCH-2 later extends
-- public.shipments with return_request_id and return/exchange indexes.
-- The live Supabase migration ledger currently has no LAUNCH-1 history row;
-- this Stage intentionally performs no schema or migration-history mutation.
--
-- LAUNCH-1 — Ozon Fulfillment Bridge.
-- Orders remain the commerce authority. Ozon outbound shipment snapshots are
-- projected atomically from trusted order status transitions in PostgreSQL.
-- Browser roles receive no direct access to shipment rows.

begin;

create table public.shipments (
    id uuid primary key default gen_random_uuid(),
    order_id text not null references public.orders(id) on delete restrict,
    direction text not null,
    provider text not null,
    recipient_name text not null,
    recipient_phone text not null,
    recipient_address text not null,
    declared_value bigint not null,
    provider_reference text,
    status text not null default 'draft',
    created_by_telegram_id text,
    handed_over_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint shipments_direction_check
        check (direction in ('outbound','return_to_seller','exchange_to_buyer')),
    constraint shipments_provider_check
        check (provider in ('ozon','manual')),
    constraint shipments_status_check
        check (status in ('draft','handed_over','completed','cancelled')),
    constraint shipments_recipient_name_check
        check (char_length(btrim(recipient_name)) between 1 and 120),
    constraint shipments_recipient_phone_check
        check (char_length(btrim(recipient_phone)) between 1 and 30),
    constraint shipments_recipient_address_check
        check (char_length(btrim(recipient_address)) between 1 and 300),
    constraint shipments_declared_value_check
        check (declared_value >= 0),
    constraint shipments_provider_reference_check
        check (provider_reference is null or char_length(btrim(provider_reference)) between 1 and 160),
    constraint shipments_handover_state_check
        check (status not in ('handed_over','completed') or handed_over_at is not null),
    constraint shipments_completed_state_check
        check (status <> 'completed' or completed_at is not null),
    constraint shipments_completed_order_check
        check (completed_at is null or handed_over_at is not null)
);

create index shipments_order_id_idx on public.shipments(order_id);
create unique index shipments_one_outbound_per_order_idx
    on public.shipments(order_id, direction)
    where direction = 'outbound';

alter table public.shipments enable row level security;
create policy shipments_deny_all
    on public.shipments
    for all
    to public
    using (false)
    with check (false);

revoke all on table public.shipments from anon, authenticated;
grant select, insert, update, delete on table public.shipments to service_role;

create or replace function public.dz_sync_ozon_outbound_shipment()
returns trigger
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
    new_code text;
begin
    if new.delivery_method is distinct from 'ozon' then
        return new;
    end if;

    new_code := public.nevo_order_status_code(new.status);

    if new_code = 'shipped' then
        if coalesce(btrim(new.buyer_name), '') = ''
           or coalesce(btrim(new.buyer_phone), '') = ''
           or coalesce(btrim(new.buyer_address), '') = ''
           or new.total is null
           or new.total < 0 then
            raise exception 'DZ_ERROR:SHIPMENT_RECIPIENT_REQUIRED';
        end if;

        insert into public.shipments (
            order_id,
            direction,
            provider,
            recipient_name,
            recipient_phone,
            recipient_address,
            declared_value,
            status,
            handed_over_at,
            updated_at
        ) values (
            new.id,
            'outbound',
            'ozon',
            btrim(new.buyer_name),
            btrim(new.buyer_phone),
            btrim(new.buyer_address),
            new.total::bigint,
            'handed_over',
            now(),
            now()
        )
        on conflict (order_id, direction) where direction = 'outbound'
        do update set
            provider = 'ozon',
            recipient_name = excluded.recipient_name,
            recipient_phone = excluded.recipient_phone,
            recipient_address = excluded.recipient_address,
            declared_value = excluded.declared_value,
            status = 'handed_over',
            handed_over_at = coalesce(public.shipments.handed_over_at, excluded.handed_over_at),
            completed_at = null,
            updated_at = now();

    elsif new_code = 'done' then
        update public.shipments
        set status = 'completed',
            handed_over_at = coalesce(handed_over_at, now()),
            completed_at = coalesce(completed_at, now()),
            updated_at = now()
        where order_id = new.id
          and direction = 'outbound';

    elsif new_code = 'cancelled' then
        update public.shipments
        set status = 'cancelled',
            completed_at = null,
            updated_at = now()
        where order_id = new.id
          and direction = 'outbound';
    end if;

    return new;
end;
$function$;

revoke all on function public.dz_sync_ozon_outbound_shipment() from public, anon, authenticated;
grant execute on function public.dz_sync_ozon_outbound_shipment() to service_role;

drop trigger if exists dz_orders_sync_ozon_outbound_shipment on public.orders;
create trigger dz_orders_sync_ozon_outbound_shipment
after update of status on public.orders
for each row
when (old.status is distinct from new.status)
execute function public.dz_sync_ozon_outbound_shipment();

commit;
