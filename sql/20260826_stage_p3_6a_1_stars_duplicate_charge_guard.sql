-- Stage P3.6A.1 — strengthen Stars idempotency.
-- A repeated delivery of the SAME Telegram charge is idempotent, but a second
-- distinct charge must never be accepted for an order that is already paid or
-- applied. This closes the duplicate-invoice race without deleting history.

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
        if order_snapshot.status in ('paid', 'applied')
           or exists (
                select 1
                  from public.seller_payment_transactions p
                 where p.order_id = order_snapshot.id
                   and p.provider = 'telegram_stars'
                   and p.status = 'confirmed'
           ) then
            raise exception 'DZ_ERROR:ORDER_ALREADY_PAID';
        end if;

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
