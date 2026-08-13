-- Stage 16 Payment Core: atomic entitlement application.
-- Runs with caller privileges. Execute is limited to trusted backend service_role.

create or replace function public.dz_apply_subscription_order(
    p_order_id uuid,
    p_paid_at timestamptz default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public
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
