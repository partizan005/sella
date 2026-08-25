-- Stage P3.3 — Platega callback + entitlement authority.
-- REVIEWED CANDIDATE ONLY. Do not apply before the P3 release gate.

begin;

create or replace function public.dz_apply_subscription_order(
    p_order_id uuid,
    p_paid_at timestamptz default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $function$
declare
    order_snapshot public.seller_subscription_orders%rowtype;
    seller_snapshot public.sellers%rowtype;
    effective_paid_at timestamptz;
    base_expiry timestamptz;
    applied_expiry timestamptz;
begin
    if p_order_id is null then
        raise exception 'DZ_ERROR:INVALID_ORDER_ID';
    end if;

    select * into order_snapshot
      from public.seller_subscription_orders
     where id = p_order_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:SUBSCRIPTION_ORDER_NOT_FOUND';
    end if;

    if order_snapshot.status = 'applied' then
        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'order_id', order_snapshot.id,
            'plan', order_snapshot.plan,
            'applied_expires_at', order_snapshot.applied_expires_at
        );
    end if;

    if order_snapshot.status <> 'paid' then
        raise exception 'DZ_ERROR:ORDER_NOT_PAID';
    end if;

    if not exists (
        select 1
          from public.seller_payment_transactions payment
         where payment.order_id = order_snapshot.id
           and payment.provider = order_snapshot.provider
           and payment.status = 'confirmed'
           and payment.amount = order_snapshot.price_amount
           and upper(payment.currency) = upper(order_snapshot.price_currency)
    ) then
        raise exception 'DZ_ERROR:CONFIRMED_PAYMENT_NOT_FOUND';
    end if;

    select * into seller_snapshot
      from public.sellers
     where id = order_snapshot.seller_id
       and telegram_id::text = order_snapshot.telegram_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:SELLER_NOT_FOUND';
    end if;

    if lower(coalesce(seller_snapshot.status, '')) <> 'active'
       or seller_snapshot.active is not true then
        raise exception 'DZ_ERROR:SELLER_NOT_ELIGIBLE';
    end if;

    effective_paid_at := coalesce(p_paid_at, order_snapshot.paid_at, now());
    base_expiry := effective_paid_at;

    if lower(coalesce(seller_snapshot.plan, 'free')) = order_snapshot.plan
       and seller_snapshot.plan_expires_at is not null
       and (seller_snapshot.plan_expires_at at time zone 'UTC') > effective_paid_at then
        base_expiry := seller_snapshot.plan_expires_at at time zone 'UTC';
    end if;

    applied_expiry := base_expiry + make_interval(days => order_snapshot.access_days);

    update public.seller_subscription_orders
       set status = 'applied',
           paid_at = effective_paid_at,
           applied_at = now(),
           applied_expires_at = applied_expiry,
           updated_at = now()
     where id = order_snapshot.id;

    update public.sellers
       set plan = order_snapshot.plan,
           plan_expires_at = applied_expiry at time zone 'UTC',
           active = true,
           subscription_expiring_notified_at = null,
           subscription_expired_notified_at = null
     where id = seller_snapshot.id;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'order_id', order_snapshot.id,
        'plan', order_snapshot.plan,
        'applied_expires_at', applied_expiry
    );
end;
$function$;

revoke all on function public.dz_apply_subscription_order(uuid, timestamptz) from public;
revoke all on function public.dz_apply_subscription_order(uuid, timestamptz) from anon;
revoke all on function public.dz_apply_subscription_order(uuid, timestamptz) from authenticated;
grant execute on function public.dz_apply_subscription_order(uuid, timestamptz) to service_role;

create or replace function public.dz_finalize_platega_transaction(
    p_order_id uuid,
    p_external_transaction_id text,
    p_status text,
    p_amount numeric,
    p_currency text,
    p_paid_at timestamptz default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $function$
declare
    payment_snapshot public.seller_payment_transactions%rowtype;
    order_snapshot public.seller_subscription_orders%rowtype;
    normalized_external_id text;
    normalized_status text;
    normalized_currency text;
    effective_paid_at timestamptz;
    apply_result jsonb;
begin
    if p_order_id is null then
        raise exception 'DZ_ERROR:INVALID_ORDER_ID';
    end if;

    normalized_external_id := nullif(btrim(coalesce(p_external_transaction_id, '')), '');
    if normalized_external_id is null or char_length(normalized_external_id) > 200 then
        raise exception 'DZ_ERROR:INVALID_EXTERNAL_TRANSACTION_ID';
    end if;

    normalized_status := upper(btrim(coalesce(p_status, '')));
    if normalized_status not in ('CONFIRMED', 'CANCELED', 'CHARGEBACKED') then
        raise exception 'DZ_ERROR:UNSUPPORTED_PROVIDER_STATUS';
    end if;

    if p_amount is null or p_amount <= 0 then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_AMOUNT';
    end if;

    normalized_currency := upper(btrim(coalesce(p_currency, '')));
    if char_length(normalized_currency) < 3 or char_length(normalized_currency) > 8 then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_CURRENCY';
    end if;

    select * into payment_snapshot
      from public.seller_payment_transactions
     where provider = 'platega'
       and external_transaction_id = normalized_external_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:PAYMENT_TRANSACTION_NOT_FOUND';
    end if;

    if payment_snapshot.order_id <> p_order_id then
        raise exception 'DZ_ERROR:PAYMENT_ORDER_MISMATCH';
    end if;

    select * into order_snapshot
      from public.seller_subscription_orders
     where id = p_order_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:SUBSCRIPTION_ORDER_NOT_FOUND';
    end if;

    if order_snapshot.provider <> 'platega'
       or payment_snapshot.provider <> 'platega' then
        raise exception 'DZ_ERROR:PROVIDER_MISMATCH';
    end if;

    if payment_snapshot.amount <> p_amount
       or order_snapshot.price_amount <> p_amount then
        raise exception 'DZ_ERROR:PAYMENT_AMOUNT_MISMATCH';
    end if;

    if upper(payment_snapshot.currency) <> normalized_currency
       or upper(order_snapshot.price_currency) <> normalized_currency then
        raise exception 'DZ_ERROR:PAYMENT_CURRENCY_MISMATCH';
    end if;

    if normalized_status = 'CONFIRMED' then
        if payment_snapshot.status = 'chargeback'
           or order_snapshot.status = 'chargeback' then
            raise exception 'DZ_ERROR:PAYMENT_STATUS_REGRESSION';
        end if;

        if payment_snapshot.status not in ('pending', 'confirmed') then
            raise exception 'DZ_ERROR:PAYMENT_STATUS_REGRESSION';
        end if;

        if order_snapshot.status not in ('pending', 'paid', 'applied') then
            raise exception 'DZ_ERROR:ORDER_STATUS_REGRESSION';
        end if;

        effective_paid_at := coalesce(
            p_paid_at,
            payment_snapshot.paid_at,
            order_snapshot.paid_at,
            now()
        );

        update public.seller_payment_transactions
           set status = 'confirmed',
               paid_at = effective_paid_at,
               updated_at = now()
         where id = payment_snapshot.id;

        if order_snapshot.status <> 'applied' then
            update public.seller_subscription_orders
               set status = 'paid',
                   paid_at = effective_paid_at,
                   updated_at = now()
             where id = order_snapshot.id;
        end if;

        if order_snapshot.status = 'applied' then
            return jsonb_build_object(
                'ok', true,
                'reused', true,
                'provider_status', 'CONFIRMED',
                'order_id', order_snapshot.id,
                'applied', true
            );
        end if;

        begin
            apply_result := public.dz_apply_subscription_order(
                order_snapshot.id,
                effective_paid_at
            );
        exception when others then
            if position('DZ_ERROR:SELLER_NOT_ELIGIBLE' in SQLERRM) > 0 then
                return jsonb_build_object(
                    'ok', true,
                    'reused', false,
                    'provider_status', 'CONFIRMED',
                    'order_id', order_snapshot.id,
                    'applied', false,
                    'reason', 'SELLER_NOT_ELIGIBLE'
                );
            end if;
            raise;
        end;

        return jsonb_build_object(
            'ok', true,
            'reused', coalesce((apply_result ->> 'reused')::boolean, false),
            'provider_status', 'CONFIRMED',
            'order_id', order_snapshot.id,
            'applied', true,
            'apply', apply_result
        );
    end if;

    if normalized_status = 'CANCELED' then
        if payment_snapshot.status = 'canceled'
           and order_snapshot.status = 'canceled' then
            return jsonb_build_object(
                'ok', true,
                'reused', true,
                'provider_status', 'CANCELED',
                'order_id', order_snapshot.id,
                'applied', false
            );
        end if;

        if payment_snapshot.status <> 'pending'
           or order_snapshot.status not in ('created', 'pending') then
            raise exception 'DZ_ERROR:PAYMENT_STATUS_REGRESSION';
        end if;

        update public.seller_payment_transactions
           set status = 'canceled',
               updated_at = now()
         where id = payment_snapshot.id;

        update public.seller_subscription_orders
           set status = 'canceled',
               updated_at = now()
         where id = order_snapshot.id;

        return jsonb_build_object(
            'ok', true,
            'reused', false,
            'provider_status', 'CANCELED',
            'order_id', order_snapshot.id,
            'applied', false
        );
    end if;

    if payment_snapshot.status = 'chargeback'
       and order_snapshot.status = 'chargeback' then
        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'provider_status', 'CHARGEBACKED',
            'order_id', order_snapshot.id,
            'applied', false
        );
    end if;

    if payment_snapshot.status not in ('pending', 'confirmed', 'chargeback') then
        raise exception 'DZ_ERROR:PAYMENT_STATUS_REGRESSION';
    end if;

    update public.seller_payment_transactions
       set status = 'chargeback',
           updated_at = now()
     where id = payment_snapshot.id;

    update public.seller_subscription_orders
       set status = 'chargeback',
           updated_at = now()
     where id = order_snapshot.id;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'provider_status', 'CHARGEBACKED',
        'order_id', order_snapshot.id,
        'applied', false
    );
end;
$function$;

revoke all on function public.dz_finalize_platega_transaction(uuid, text, text, numeric, text, timestamptz) from public;
revoke all on function public.dz_finalize_platega_transaction(uuid, text, text, numeric, text, timestamptz) from anon;
revoke all on function public.dz_finalize_platega_transaction(uuid, text, text, numeric, text, timestamptz) from authenticated;
grant execute on function public.dz_finalize_platega_transaction(uuid, text, text, numeric, text, timestamptz) to service_role;

commit;
