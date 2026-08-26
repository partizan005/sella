-- P3.6A.2 — Financial Truth Hardening
-- Record confirmed Telegram Stars money before entitlement activation and keep
-- that financial fact even if entitlement application fails.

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
set search_path to 'public', 'pg_temp'
as $function$
declare
    order_snapshot public.seller_subscription_orders%rowtype;
    payment_snapshot public.seller_payment_transactions%rowtype;
    normalized_telegram_id text := btrim(coalesce(p_telegram_id, ''));
    normalized_charge_id text := btrim(coalesce(p_telegram_payment_charge_id, ''));
    normalized_provider_charge_id text := nullif(btrim(coalesce(p_provider_payment_charge_id, '')), '');
    normalized_currency text := upper(btrim(coalesce(p_currency, '')));
    normalized_amount numeric(18,2);
    expected_plan_amount numeric(18,2);
    effective_paid_at timestamptz := coalesce(p_paid_at, now());
    apply_result jsonb;
    entitlement_error text;
    payment_id bigint;
begin
    if p_order_id is null then raise exception 'DZ_ERROR:INVALID_ORDER_ID'; end if;
    if normalized_telegram_id = '' then raise exception 'DZ_ERROR:INVALID_TELEGRAM_ID'; end if;
    if normalized_charge_id = '' or char_length(normalized_charge_id) > 512 then raise exception 'DZ_ERROR:INVALID_TELEGRAM_PAYMENT_CHARGE_ID'; end if;
    if normalized_currency <> 'XTR' then raise exception 'DZ_ERROR:INVALID_STARS_CURRENCY'; end if;
    if p_amount is null or p_amount <= 0 or p_amount <> trunc(p_amount) then raise exception 'DZ_ERROR:INVALID_STARS_AMOUNT'; end if;

    normalized_amount := round(p_amount, 2);

    select * into order_snapshot
      from public.seller_subscription_orders
     where id = p_order_id
     for update;
    if not found then raise exception 'DZ_ERROR:SUBSCRIPTION_ORDER_NOT_FOUND'; end if;

    if order_snapshot.provider <> 'telegram_stars' then raise exception 'DZ_ERROR:WRONG_PAYMENT_PROVIDER'; end if;
    if order_snapshot.telegram_id <> normalized_telegram_id then raise exception 'DZ_ERROR:TELEGRAM_ID_MISMATCH'; end if;
    if upper(order_snapshot.price_currency) <> 'XTR' then raise exception 'DZ_ERROR:ORDER_CURRENCY_MISMATCH'; end if;
    if order_snapshot.billing_period <> 'monthly' or order_snapshot.access_days <> 30 then raise exception 'DZ_ERROR:UNSUPPORTED_STARS_ACCESS_PERIOD'; end if;

    expected_plan_amount := case order_snapshot.plan
        when 'basic' then 9000.00
        when 'pro' then 18500.00
        else null
    end;
    if expected_plan_amount is null then raise exception 'DZ_ERROR:UNSUPPORTED_STARS_PLAN'; end if;
    if order_snapshot.price_amount <> expected_plan_amount or normalized_amount <> expected_plan_amount then
        raise exception 'DZ_ERROR:STARS_PRICE_CONTRACT_MISMATCH';
    end if;
    if order_snapshot.price_amount <> normalized_amount then raise exception 'DZ_ERROR:ORDER_AMOUNT_MISMATCH'; end if;
    if order_snapshot.status in ('canceled', 'failed', 'refunded', 'chargeback') then raise exception 'DZ_ERROR:ORDER_NOT_PAYABLE'; end if;

    select * into payment_snapshot
      from public.seller_payment_transactions
     where provider = 'telegram_stars'
       and external_transaction_id = normalized_charge_id
     for update;

    if found then
        payment_id := payment_snapshot.id;
        if payment_snapshot.order_id <> order_snapshot.id then raise exception 'DZ_ERROR:TELEGRAM_PAYMENT_CHARGE_REUSED'; end if;
        if payment_snapshot.amount <> expected_plan_amount
           or upper(payment_snapshot.currency) <> 'XTR'
           or payment_snapshot.payment_method <> 'stars'
           or payment_snapshot.customer_charge_amount <> expected_plan_amount
           or coalesce(payment_snapshot.provider_fee_percent, 0) <> 0
           or payment_snapshot.provider_method_code is not null then
            raise exception 'DZ_ERROR:TELEGRAM_PAYMENT_CHARGE_MISMATCH';
        end if;

        update public.seller_payment_transactions
           set status = 'confirmed',
               paid_at = coalesce(payment_snapshot.paid_at, effective_paid_at),
               provider_fee_percent = 0,
               metadata = (coalesce(payment_snapshot.metadata, '{}'::jsonb) - 'entitlement_error')
                   || jsonb_strip_nulls(jsonb_build_object(
                       'telegram_payment_charge_id', normalized_charge_id,
                       'provider_payment_charge_id', normalized_provider_charge_id,
                       'entitlement_state', case when order_snapshot.status = 'applied' then 'applied' else 'processing' end
                   )),
               updated_at = now()
         where id = payment_snapshot.id;
    else
        if order_snapshot.status in ('paid', 'applied')
           or exists (
                select 1 from public.seller_payment_transactions p
                 where p.order_id = order_snapshot.id
                   and p.provider = 'telegram_stars'
                   and p.status = 'confirmed'
           ) then
            raise exception 'DZ_ERROR:ORDER_ALREADY_PAID';
        end if;

        insert into public.seller_payment_transactions (
            order_id, provider, external_transaction_id, amount, currency, status, paid_at,
            metadata, payment_method, provider_method_code, customer_charge_amount, provider_fee_percent
        ) values (
            order_snapshot.id, 'telegram_stars', normalized_charge_id, expected_plan_amount, 'XTR', 'confirmed', effective_paid_at,
            jsonb_strip_nulls(jsonb_build_object(
                'telegram_payment_charge_id', normalized_charge_id,
                'provider_payment_charge_id', normalized_provider_charge_id,
                'entitlement_state', 'processing'
            )),
            'stars', null, expected_plan_amount, 0
        ) returning id into payment_id;
    end if;

    if order_snapshot.status <> 'applied' then
        update public.seller_subscription_orders
           set status = 'paid',
               paid_at = coalesce(order_snapshot.paid_at, effective_paid_at),
               updated_at = now()
         where id = order_snapshot.id;
    end if;

    begin
        apply_result := public.dz_apply_subscription_order(
            order_snapshot.id,
            coalesce(order_snapshot.paid_at, effective_paid_at)
        );

        update public.seller_payment_transactions
           set metadata = (coalesce(metadata, '{}'::jsonb) - 'entitlement_error')
                   || jsonb_build_object('entitlement_state', 'applied'),
               updated_at = now()
         where id = payment_id;

        return jsonb_build_object(
            'ok', true,
            'payment_recorded', true,
            'provider', 'telegram_stars',
            'order_id', order_snapshot.id,
            'telegram_payment_charge_id', normalized_charge_id,
            'applied', true,
            'reused', coalesce((apply_result ->> 'reused')::boolean, false),
            'plan', apply_result ->> 'plan',
            'applied_expires_at', apply_result ->> 'applied_expires_at'
        );
    exception when others then
        if sqlerrm like 'DZ_ERROR:%' then
            entitlement_error := nullif(split_part(sqlerrm, 'DZ_ERROR:', 2), '');
        else
            entitlement_error := 'ENTITLEMENT_INTERNAL_ERROR';
        end if;
        entitlement_error := coalesce(entitlement_error, 'ENTITLEMENT_INTERNAL_ERROR');

        update public.seller_payment_transactions
           set metadata = (coalesce(metadata, '{}'::jsonb) - 'entitlement_error')
                   || jsonb_build_object(
                       'entitlement_state', 'pending_review',
                       'entitlement_error', entitlement_error
                   ),
               updated_at = now()
         where id = payment_id;

        return jsonb_build_object(
            'ok', true,
            'payment_recorded', true,
            'provider', 'telegram_stars',
            'order_id', order_snapshot.id,
            'telegram_payment_charge_id', normalized_charge_id,
            'applied', false,
            'reused', found,
            'reason', 'ENTITLEMENT_PENDING_REVIEW',
            'entitlement_error', entitlement_error
        );
    end;
end;
$function$;

revoke all on function public.dz_finalize_telegram_stars_payment(uuid, text, text, text, numeric, text, timestamptz) from public;
revoke all on function public.dz_finalize_telegram_stars_payment(uuid, text, text, text, numeric, text, timestamptz) from anon;
revoke all on function public.dz_finalize_telegram_stars_payment(uuid, text, text, text, numeric, text, timestamptz) from authenticated;
grant execute on function public.dz_finalize_telegram_stars_payment(uuid, text, text, text, numeric, text, timestamptz) to service_role;

comment on function public.dz_finalize_telegram_stars_payment(uuid, text, text, text, numeric, text, timestamptz)
is 'P3.6A.2: records Telegram Stars financial truth independently from entitlement success; canonical prices basic=9000 XTR, pro=18500 XTR.';
