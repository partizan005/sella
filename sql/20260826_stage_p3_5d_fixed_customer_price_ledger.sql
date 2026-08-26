-- Stage P3.5D — Fixed customer price / method-aware Platega checkout.
-- Applied to production Supabase on 2026-08-26 after explicit approval.

begin;

alter table public.seller_payment_transactions
    add column if not exists payment_method text,
    add column if not exists provider_method_code integer,
    add column if not exists customer_charge_amount numeric(18,2),
    add column if not exists provider_fee_percent numeric(6,3);

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_payment_method_check;
alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_payment_method_check
    check (payment_method is null or payment_method in ('sbp','card','crypto'));

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_provider_method_code_check;
alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_provider_method_code_check
    check (provider_method_code is null or provider_method_code > 0);

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_customer_charge_amount_check;
alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_customer_charge_amount_check
    check (customer_charge_amount is null or customer_charge_amount > 0);

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_provider_fee_percent_check;
alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_provider_fee_percent_check
    check (provider_fee_percent is null or (provider_fee_percent >= 0 and provider_fee_percent <= 100));

create or replace function public.dz_attach_platega_transaction(
    p_order_id uuid,
    p_external_transaction_id text,
    p_amount numeric,
    p_currency text,
    p_payment_method text,
    p_provider_method_code integer,
    p_customer_charge_amount numeric,
    p_provider_fee_percent numeric,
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
    normalized_method text;
    normalized_provider_amount numeric(18,2);
    normalized_customer_amount numeric(18,2);
    normalized_fee numeric(6,3);
    expected_customer_amount numeric(18,2);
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
    normalized_provider_amount := round(p_amount::numeric, 2);

    normalized_currency := upper(btrim(coalesce(p_currency, '')));
    if char_length(normalized_currency) < 3 or char_length(normalized_currency) > 8 then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_CURRENCY';
    end if;

    normalized_method := lower(btrim(coalesce(p_payment_method, '')));
    if normalized_method not in ('sbp', 'card', 'crypto') then
        raise exception 'DZ_ERROR:INVALID_PAYMENT_METHOD';
    end if;

    if p_provider_method_code is null or p_provider_method_code <= 0 then
        raise exception 'DZ_ERROR:INVALID_PROVIDER_METHOD_CODE';
    end if;

    if p_customer_charge_amount is null or p_customer_charge_amount <= 0 then
        raise exception 'DZ_ERROR:INVALID_CUSTOMER_CHARGE_AMOUNT';
    end if;
    normalized_customer_amount := round(p_customer_charge_amount::numeric, 2);

    if p_provider_fee_percent is null
       or p_provider_fee_percent < 0
       or p_provider_fee_percent > 100 then
        raise exception 'DZ_ERROR:INVALID_PROVIDER_FEE_PERCENT';
    end if;
    normalized_fee := round(p_provider_fee_percent::numeric, 3);
    expected_customer_amount := round(
        normalized_provider_amount * (1 + normalized_fee / 100),
        2
    );

    if expected_customer_amount <> normalized_customer_amount then
        raise exception 'DZ_ERROR:CUSTOMER_CHARGE_MISMATCH';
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

    if upper(order_snapshot.price_currency) <> normalized_currency then
        raise exception 'DZ_ERROR:PAYMENT_CURRENCY_MISMATCH';
    end if;

    if normalized_customer_amount < order_snapshot.price_amount then
        raise exception 'DZ_ERROR:CUSTOMER_CHARGE_BELOW_PRODUCT_PRICE';
    end if;

    if normalized_method in ('sbp', 'card') then
        if normalized_customer_amount <> order_snapshot.price_amount
           or normalized_provider_amount > order_snapshot.price_amount then
            raise exception 'DZ_ERROR:FIXED_PRICE_METHOD_MISMATCH';
        end if;
    elsif normalized_method = 'crypto' then
        if normalized_provider_amount <> order_snapshot.price_amount then
            raise exception 'DZ_ERROR:CRYPTO_PROVIDER_AMOUNT_MISMATCH';
        end if;
    end if;

    insert into public.seller_payment_transactions (
        order_id,
        provider,
        external_transaction_id,
        amount,
        currency,
        status,
        payment_method,
        provider_method_code,
        customer_charge_amount,
        provider_fee_percent,
        metadata
    ) values (
        order_snapshot.id,
        'platega',
        normalized_external_id,
        normalized_provider_amount,
        normalized_currency,
        'pending',
        normalized_method,
        p_provider_method_code,
        normalized_customer_amount,
        normalized_fee,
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
        'status', 'pending',
        'payment_method', normalized_method,
        'provider_amount', normalized_provider_amount,
        'customer_charge_amount', normalized_customer_amount
    );
end;
$function$;

revoke all on function public.dz_attach_platega_transaction(
    uuid, text, numeric, text, text, integer, numeric, numeric, jsonb
) from public;
revoke all on function public.dz_attach_platega_transaction(
    uuid, text, numeric, text, text, integer, numeric, numeric, jsonb
) from anon;
revoke all on function public.dz_attach_platega_transaction(
    uuid, text, numeric, text, text, integer, numeric, numeric, jsonb
) from authenticated;
grant execute on function public.dz_attach_platega_transaction(
    uuid, text, numeric, text, text, integer, numeric, numeric, jsonb
) to service_role;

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
           and upper(payment.currency) = upper(order_snapshot.price_currency)
           and (
                (
                    payment.payment_method is null
                    and payment.customer_charge_amount is null
                    and payment.amount = order_snapshot.price_amount
                )
                or
                (
                    payment.payment_method in ('sbp', 'card')
                    and payment.provider_method_code is not null
                    and payment.provider_fee_percent is not null
                    and payment.amount > 0
                    and payment.amount <= order_snapshot.price_amount
                    and payment.customer_charge_amount = order_snapshot.price_amount
                    and round(
                        payment.amount * (1 + payment.provider_fee_percent / 100),
                        2
                    ) = payment.customer_charge_amount
                )
                or
                (
                    payment.payment_method = 'crypto'
                    and payment.provider_method_code is not null
                    and payment.provider_fee_percent is not null
                    and payment.amount = order_snapshot.price_amount
                    and payment.customer_charge_amount >= order_snapshot.price_amount
                    and round(
                        payment.amount * (1 + payment.provider_fee_percent / 100),
                        2
                    ) = payment.customer_charge_amount
                )
           )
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

    if payment_snapshot.amount <> round(p_amount::numeric, 2) then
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
