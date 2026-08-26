-- Stage P3.6A — Telegram Stars on the provider-neutral DZ subscription ledger.
-- Approved launch prices are created by trusted backend code: Business 9 000 XTR,
-- Pro 18 500 XTR, both one-time 30-day access. This migration does not delete
-- the legacy subscription_payments table/RPC yet; cleanup is deferred to P3.6B
-- after the new runtime is verified in production.

begin;

alter table public.seller_payment_transactions
    drop constraint if exists seller_payment_transactions_payment_method_check;

alter table public.seller_payment_transactions
    add constraint seller_payment_transactions_payment_method_check
    check (
        payment_method is null
        or payment_method in ('sbp', 'card', 'crypto', 'stars')
    );

create unique index if not exists seller_subscription_orders_telegram_stars_open_uidx
    on public.seller_subscription_orders (seller_id, provider, plan)
    where provider = 'telegram_stars'
      and status in ('created', 'pending');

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
                    order_snapshot.provider = 'telegram_stars'
                    and payment.payment_method = 'stars'
                    and payment.provider_method_code is null
                    and coalesce(payment.provider_fee_percent, 0) = 0
                    and payment.amount = order_snapshot.price_amount
                    and payment.customer_charge_amount = order_snapshot.price_amount
                    and upper(order_snapshot.price_currency) = 'XTR'
                )
                or
                (
                    order_snapshot.provider = 'platega'
                    and payment.payment_method is null
                    and payment.customer_charge_amount is null
                    and payment.amount = order_snapshot.price_amount
                )
                or
                (
                    order_snapshot.provider = 'platega'
                    and payment.payment_method in ('sbp', 'card')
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
                    order_snapshot.provider = 'platega'
                    and payment.payment_method = 'crypto'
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

create or replace function public.dz_finalize_telegram_stars_payment(
    p_order_id uuid,
    p_telegram_id text,
    p_telegram_payment_charge_id text,
    p_provider_payment_charge_id text,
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
    order_snapshot public.seller_subscription_orders%rowtype;
    payment_snapshot public.seller_payment_transactions%rowtype;
    normalized_telegram_id text := btrim(coalesce(p_telegram_id, ''));
    normalized_charge_id text := btrim(coalesce(p_telegram_payment_charge_id, ''));
    normalized_provider_charge_id text := nullif(btrim(coalesce(p_provider_payment_charge_id, '')), '');
    normalized_currency text := upper(btrim(coalesce(p_currency, '')));
    normalized_amount numeric(18,2);
    effective_paid_at timestamptz := coalesce(p_paid_at, now());
    apply_result jsonb;
begin
    if p_order_id is null then
        raise exception 'DZ_ERROR:INVALID_ORDER_ID';
    end if;
    if normalized_telegram_id = '' then
        raise exception 'DZ_ERROR:INVALID_TELEGRAM_ID';
    end if;
    if normalized_charge_id = '' or char_length(normalized_charge_id) > 512 then
        raise exception 'DZ_ERROR:INVALID_TELEGRAM_PAYMENT_CHARGE_ID';
    end if;
    if normalized_currency <> 'XTR' then
        raise exception 'DZ_ERROR:INVALID_STARS_CURRENCY';
    end if;
    if p_amount is null or p_amount <= 0 or p_amount <> trunc(p_amount) then
        raise exception 'DZ_ERROR:INVALID_STARS_AMOUNT';
    end if;

    normalized_amount := round(p_amount, 2);

    select * into order_snapshot
      from public.seller_subscription_orders
     where id = p_order_id
     for update;

    if not found then
        raise exception 'DZ_ERROR:SUBSCRIPTION_ORDER_NOT_FOUND';
    end if;

    if order_snapshot.provider <> 'telegram_stars' then
        raise exception 'DZ_ERROR:WRONG_PAYMENT_PROVIDER';
    end if;
    if order_snapshot.telegram_id <> normalized_telegram_id then
        raise exception 'DZ_ERROR:TELEGRAM_ID_MISMATCH';
    end if;
    if upper(order_snapshot.price_currency) <> 'XTR' then
        raise exception 'DZ_ERROR:ORDER_CURRENCY_MISMATCH';
    end if;
    if order_snapshot.price_amount <> normalized_amount then
        raise exception 'DZ_ERROR:ORDER_AMOUNT_MISMATCH';
    end if;
    if order_snapshot.billing_period <> 'monthly' or order_snapshot.access_days <> 30 then
        raise exception 'DZ_ERROR:UNSUPPORTED_STARS_ACCESS_PERIOD';
    end if;
    if order_snapshot.status in ('canceled', 'failed', 'refunded', 'chargeback') then
        raise exception 'DZ_ERROR:ORDER_NOT_PAYABLE';
    end if;

    select * into payment_snapshot
      from public.seller_payment_transactions
     where provider = 'telegram_stars'
       and external_transaction_id = normalized_charge_id
     for update;

    if found then
        if payment_snapshot.order_id <> order_snapshot.id then
            raise exception 'DZ_ERROR:TELEGRAM_PAYMENT_CHARGE_REUSED';
        end if;
        if payment_snapshot.amount <> normalized_amount
           or upper(payment_snapshot.currency) <> 'XTR'
           or payment_snapshot.payment_method <> 'stars'
           or payment_snapshot.customer_charge_amount <> normalized_amount then
            raise exception 'DZ_ERROR:TELEGRAM_PAYMENT_CHARGE_MISMATCH';
        end if;

        update public.seller_payment_transactions
           set status = 'confirmed',
               paid_at = coalesce(payment_snapshot.paid_at, effective_paid_at),
               provider_fee_percent = 0,
               metadata = coalesce(payment_snapshot.metadata, '{}'::jsonb)
                   || jsonb_strip_nulls(jsonb_build_object(
                       'telegram_payment_charge_id', normalized_charge_id,
                       'provider_payment_charge_id', normalized_provider_charge_id
                   )),
               updated_at = now()
         where id = payment_snapshot.id;
    else
        insert into public.seller_payment_transactions (
            order_id,
            provider,
            external_transaction_id,
            amount,
            currency,
            status,
            paid_at,
            metadata,
            payment_method,
            provider_method_code,
            customer_charge_amount,
            provider_fee_percent
        ) values (
            order_snapshot.id,
            'telegram_stars',
            normalized_charge_id,
            normalized_amount,
            'XTR',
            'confirmed',
            effective_paid_at,
            jsonb_strip_nulls(jsonb_build_object(
                'telegram_payment_charge_id', normalized_charge_id,
                'provider_payment_charge_id', normalized_provider_charge_id
            )),
            'stars',
            null,
            normalized_amount,
            0
        );
    end if;

    if order_snapshot.status <> 'applied' then
        update public.seller_subscription_orders
           set status = 'paid',
               paid_at = coalesce(order_snapshot.paid_at, effective_paid_at),
               updated_at = now()
         where id = order_snapshot.id;
    end if;

    apply_result := public.dz_apply_subscription_order(
        order_snapshot.id,
        coalesce(order_snapshot.paid_at, effective_paid_at)
    );

    return jsonb_build_object(
        'ok', true,
        'provider', 'telegram_stars',
        'order_id', order_snapshot.id,
        'telegram_payment_charge_id', normalized_charge_id,
        'applied', coalesce((apply_result ->> 'ok')::boolean, false),
        'reused', coalesce((apply_result ->> 'reused')::boolean, false),
        'plan', apply_result ->> 'plan',
        'applied_expires_at', apply_result ->> 'applied_expires_at'
    );
end;
$function$;

revoke all on function public.dz_finalize_telegram_stars_payment(
    uuid, text, text, text, numeric, text, timestamptz
) from public;
revoke all on function public.dz_finalize_telegram_stars_payment(
    uuid, text, text, text, numeric, text, timestamptz
) from anon;
revoke all on function public.dz_finalize_telegram_stars_payment(
    uuid, text, text, text, numeric, text, timestamptz
) from authenticated;
grant execute on function public.dz_finalize_telegram_stars_payment(
    uuid, text, text, text, numeric, text, timestamptz
) to service_role;

commit;
