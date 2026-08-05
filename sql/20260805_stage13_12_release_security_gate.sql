-- NEVO Stage 13.12 — Release Security Gate
-- Apply once in Supabase SQL Editor before deploying bot/api.py and bot/bot.py.

create or replace function public.nevo_apply_subscription_payment(
    p_payment_key text,
    p_seller_id bigint,
    p_telegram_id text,
    p_plan text,
    p_billing_period text,
    p_stars integer,
    p_currency text,
    p_invoice_payload text,
    p_terms_version text,
    p_telegram_payment_charge_id text,
    p_provider_payment_charge_id text default null,
    p_is_recurring boolean default false,
    p_is_first_recurring boolean default false,
    p_subscription_expiration_date timestamptz default null,
    p_paid_at timestamptz default now(),
    p_is_test boolean default false
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    seller_snapshot public.sellers%rowtype;
    payment_snapshot public.subscription_payments%rowtype;
    expected_stars integer;
    access_days integer;
    base_expiry timestamptz;
    applied_expiry timestamptz;
begin
    if coalesce(trim(p_payment_key), '') = ''
       or coalesce(trim(p_telegram_id), '') = ''
       or coalesce(trim(p_telegram_payment_charge_id), '') = '' then
        raise exception 'NEVO_ERROR:INVALID_PAYMENT_IDENTITY';
    end if;

    if p_currency <> 'XTR' then
        raise exception 'NEVO_ERROR:INVALID_PAYMENT_CURRENCY';
    end if;

    if p_is_test then
        if p_plan <> 'basic' or p_billing_period <> 'monthly' then
            raise exception 'NEVO_ERROR:INVALID_TEST_OFFER';
        end if;
        expected_stars := 1;
        access_days := 0;
    else
        case concat(p_plan, ':', p_billing_period)
            when 'basic:monthly' then expected_stars := 1290; access_days := 30;
            when 'basic:yearly' then expected_stars := 12900; access_days := 365;
            when 'pro:monthly' then expected_stars := 2490; access_days := 30;
            when 'pro:yearly' then expected_stars := 24900; access_days := 365;
            else raise exception 'NEVO_ERROR:INVALID_SUBSCRIPTION_OFFER';
        end case;
    end if;

    if p_stars <> expected_stars then
        raise exception 'NEVO_ERROR:INVALID_SUBSCRIPTION_AMOUNT';
    end if;

    select *
    into seller_snapshot
    from public.sellers
    where id = p_seller_id
      and telegram_id::text = p_telegram_id
    for update;

    if not found then
        raise exception 'NEVO_ERROR:SELLER_NOT_FOUND';
    end if;

    insert into public.subscription_payments (
        payment_key,
        seller_id,
        telegram_id,
        plan,
        billing_period,
        stars,
        currency,
        invoice_payload,
        terms_version,
        telegram_payment_charge_id,
        provider_payment_charge_id,
        is_recurring,
        is_first_recurring,
        subscription_expiration_date,
        auto_renew_enabled,
        status,
        paid_at,
        updated_at
    ) values (
        p_payment_key,
        p_seller_id,
        p_telegram_id,
        p_plan,
        p_billing_period,
        p_stars,
        p_currency,
        p_invoice_payload,
        p_terms_version,
        p_telegram_payment_charge_id,
        nullif(p_provider_payment_charge_id, ''),
        p_is_recurring,
        p_is_first_recurring,
        p_subscription_expiration_date,
        p_is_recurring,
        'received',
        coalesce(p_paid_at, now()),
        now()
    ) on conflict (payment_key) do nothing;

    select *
    into payment_snapshot
    from public.subscription_payments
    where payment_key = p_payment_key
    for update;

    if not found then
        raise exception 'NEVO_ERROR:PAYMENT_NOT_FOUND';
    end if;

    if payment_snapshot.seller_id <> p_seller_id
       or payment_snapshot.telegram_id <> p_telegram_id
       or payment_snapshot.telegram_payment_charge_id <> p_telegram_payment_charge_id
       or payment_snapshot.plan <> p_plan
       or payment_snapshot.billing_period <> p_billing_period
       or payment_snapshot.stars <> p_stars then
        raise exception 'NEVO_ERROR:PAYMENT_KEY_CONFLICT';
    end if;

    if payment_snapshot.status = 'applied' then
        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'payment_key', payment_snapshot.payment_key,
            'plan', payment_snapshot.plan,
            'applied_expires_at', payment_snapshot.applied_expires_at,
            'test_mode', p_is_test
        );
    end if;

    if p_is_test then
        applied_expiry := coalesce(
            payment_snapshot.applied_expires_at,
            seller_snapshot.plan_expires_at,
            coalesce(p_paid_at, now())
        );
    elsif p_is_recurring and p_subscription_expiration_date is not null then
        applied_expiry := p_subscription_expiration_date;
    else
        base_expiry := coalesce(p_paid_at, now());
        if lower(coalesce(seller_snapshot.plan, 'free')) = p_plan
           and seller_snapshot.plan_expires_at is not null
           and seller_snapshot.plan_expires_at > base_expiry then
            base_expiry := seller_snapshot.plan_expires_at;
        end if;
        applied_expiry := base_expiry + make_interval(days => access_days);
    end if;

    update public.subscription_payments
    set
        provider_payment_charge_id = nullif(p_provider_payment_charge_id, ''),
        is_recurring = p_is_recurring,
        is_first_recurring = p_is_first_recurring,
        subscription_expiration_date = p_subscription_expiration_date,
        applied_expires_at = applied_expiry,
        auto_renew_enabled = p_is_recurring,
        status = 'applied',
        error_message = null,
        paid_at = coalesce(p_paid_at, paid_at),
        updated_at = now()
    where id = payment_snapshot.id;

    if not p_is_test then
        update public.sellers
        set
            plan = p_plan,
            plan_expires_at = applied_expiry,
            stars_paid = p_stars,
            active = true
        where id = seller_snapshot.id;
    end if;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'payment_key', p_payment_key,
        'plan', p_plan,
        'applied_expires_at', applied_expiry,
        'test_mode', p_is_test
    );
end;
$$;

revoke all on function public.nevo_apply_subscription_payment(
    text, bigint, text, text, text, integer, text, text, text, text,
    text, boolean, boolean, timestamptz, timestamptz, boolean
) from public, anon, authenticated;

grant execute on function public.nevo_apply_subscription_payment(
    text, bigint, text, text, text, integer, text, text, text, text,
    text, boolean, boolean, timestamptz, timestamptz, boolean
) to service_role;

-- Verification: both launch-critical RPCs must exist.
select
    to_regprocedure('public.nevo_transition_order_status(text,text,text)') as order_transition_rpc,
    to_regprocedure('public.nevo_apply_subscription_payment(text,bigint,text,text,text,integer,text,text,text,text,text,boolean,boolean,timestamptz,timestamptz,boolean)') as subscription_apply_rpc;
