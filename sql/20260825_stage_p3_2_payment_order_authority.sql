-- Stage P3.2 — Payment Order Authority hardening.
-- REVIEWED CANDIDATE ONLY. Do not apply before the P3 release gate.

begin;

alter table public.seller_subscription_orders
    drop constraint if exists seller_subscription_orders_seller_id_fkey;

alter table public.seller_subscription_orders
    add constraint seller_subscription_orders_seller_id_fkey
    foreign key (seller_id)
    references public.sellers(id)
    on delete restrict;

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_order_id_fkey;

alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_order_id_fkey
    foreign key (order_id)
    references public.seller_subscription_orders(id)
    on delete restrict;

create unique index if not exists seller_subscription_orders_platega_open_uidx
    on public.seller_subscription_orders (seller_id, provider, plan)
    where provider = 'platega'
      and status in ('created', 'pending');

revoke delete, truncate on table public.seller_subscription_orders from service_role;
revoke delete, truncate on table public.seller_payment_transactions from service_role;

create or replace function public.dz_attach_platega_transaction(
    p_order_id uuid,
    p_external_transaction_id text,
    p_amount numeric,
    p_currency text,
    p_metadata jsonb default '{}'::jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $function$
declare
    order_snapshot public.seller_subscription_orders%rowtype;
    normalized_external_id text;
    normalized_currency text;
begin
    if p_order_id is null then
        raise exception 'DZ_ERROR:INVALID_ORDER_ID';
    end if;

    normalized_external_id := nullif(btrim(coalesce(p_external_transaction_id, '')), '');
    if normalized_external_id is null or char_length(normalized_external_id) > 200 then
        raise exception 'DZ_ERROR:INVALID_EXTERNAL_TRANSACTION_ID';
    end if;

    if p_amount is null or p_amount <= 0 then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_AMOUNT';
    end if;

    normalized_currency := upper(btrim(coalesce(p_currency, '')));
    if char_length(normalized_currency) < 3 or char_length(normalized_currency) > 8 then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_CURRENCY';
    end if;

    select * into order_snapshot
      from public.seller_subscription_orders
     where id = p_order_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:SUBSCRIPTION_ORDER_NOT_FOUND';
    end if;

    if order_snapshot.provider <> 'platega' then
        raise exception 'DZ_ERROR:PROVIDER_MISMATCH';
    end if;

    if order_snapshot.status <> 'created' then
        raise exception 'DZ_ERROR:ORDER_NOT_CREATED';
    end if;

    if order_snapshot.price_amount <> p_amount then
        raise exception 'DZ_ERROR:PAYMENT_AMOUNT_MISMATCH';
    end if;

    if upper(order_snapshot.price_currency) <> normalized_currency then
        raise exception 'DZ_ERROR:PAYMENT_CURRENCY_MISMATCH';
    end if;

    insert into public.seller_payment_transactions (
        order_id,
        provider,
        external_transaction_id,
        amount,
        currency,
        status,
        metadata
    ) values (
        order_snapshot.id,
        'platega',
        normalized_external_id,
        order_snapshot.price_amount,
        order_snapshot.price_currency,
        'pending',
        coalesce(p_metadata, '{}'::jsonb)
    );

    update public.seller_subscription_orders
       set status = 'pending',
           updated_at = now()
     where id = order_snapshot.id;

    return jsonb_build_object(
        'ok', true,
        'order_id', order_snapshot.id,
        'external_transaction_id', normalized_external_id,
        'status', 'pending'
    );
end;
$function$;

revoke all on function public.dz_attach_platega_transaction(uuid, text, numeric, text, jsonb) from public;
revoke all on function public.dz_attach_platega_transaction(uuid, text, numeric, text, jsonb) from anon;
revoke all on function public.dz_attach_platega_transaction(uuid, text, numeric, text, jsonb) from authenticated;
grant execute on function public.dz_attach_platega_transaction(uuid, text, numeric, text, jsonb) to service_role;

commit;
