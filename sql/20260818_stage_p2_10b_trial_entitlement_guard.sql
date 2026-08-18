-- Stage P2.10B — Subscription Authority Cleanup
-- Hardens the prepared P2.7 trial RPC so an existing non-free entitlement
-- without an expiry can never be overwritten by a standard/founding trial.
--
-- IMPORTANT: this is a stacked migration on top of the still-unapplied P2.7
-- seller trial lifecycle. It must not be applied to production while the
-- Platega bank re-review hold is active.

create or replace function public.dz_activate_seller_trial(
    p_seller_id bigint,
    p_kind text default 'standard',
    p_now timestamptz default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $function$
declare
    seller_snapshot public.sellers%rowtype;
    settings_snapshot public.seller_trial_settings%rowtype;
    existing_grant public.seller_trial_grants%rowtype;
    effective_now timestamptz;
    trial_days integer;
    trial_source text;
    trial_expiry timestamptz;
    active_entitlement_expiry timestamptz;
begin
    if p_seller_id is null or p_seller_id <= 0 then
        return jsonb_build_object(
            'ok', false,
            'code', 'INVALID_SELLER_ID'
        );
    end if;

    if p_kind not in ('standard', 'founding') then
        return jsonb_build_object(
            'ok', false,
            'code', 'INVALID_TRIAL_KIND'
        );
    end if;

    effective_now := coalesce(p_now, now());

    select *
      into settings_snapshot
      from public.seller_trial_settings
     where id = 'default'
     for share;

    if not found then
        return jsonb_build_object(
            'ok', false,
            'code', 'TRIAL_SETTINGS_UNAVAILABLE'
        );
    end if;

    select *
      into seller_snapshot
      from public.sellers
     where id = p_seller_id
     for update;

    if not found then
        return jsonb_build_object(
            'ok', false,
            'code', 'SELLER_NOT_FOUND'
        );
    end if;

    if seller_snapshot.active is not true
       or lower(coalesce(seller_snapshot.status, '')) <> 'active' then
        return jsonb_build_object(
            'ok', false,
            'code', 'SELLER_NOT_ACTIVE'
        );
    end if;

    select *
      into existing_grant
      from public.seller_trial_grants
     where telegram_id = seller_snapshot.telegram_id::text
     limit 1;

    if found then
        return jsonb_build_object(
            'ok', true,
            'reused', true,
            'code', 'TRIAL_ALREADY_GRANTED',
            'grant_id', existing_grant.id,
            'seller_id', existing_grant.seller_id,
            'trial_kind', existing_grant.trial_kind,
            'plan', existing_grant.plan,
            'activated_at', existing_grant.activated_at,
            'expires_at', existing_grant.expires_at
        );
    end if;

    if p_kind = 'standard' then
        if settings_snapshot.auto_trial_enabled is not true then
            return jsonb_build_object(
                'ok', false,
                'code', 'TRIAL_DISABLED'
            );
        end if;

        if seller_snapshot.created_at < settings_snapshot.standard_eligible_from then
            return jsonb_build_object(
                'ok', false,
                'code', 'SELLER_NOT_ELIGIBLE'
            );
        end if;

        trial_days := settings_snapshot.standard_trial_days;
        trial_source := 'first_publish';
    else
        trial_days := settings_snapshot.founding_trial_days;
        trial_source := 'superadmin';
    end if;

    -- A non-free plan without an expiry is an existing indefinite/manual
    -- entitlement. Fail closed before any grant row or seller mutation.
    if lower(coalesce(seller_snapshot.plan, 'free')) <> 'free'
       and seller_snapshot.plan_expires_at is null then
        return jsonb_build_object(
            'ok', false,
            'code', 'EXISTING_ENTITLEMENT_INDEFINITE'
        );
    end if;

    active_entitlement_expiry := null;
    if seller_snapshot.plan_expires_at is not null then
        active_entitlement_expiry := seller_snapshot.plan_expires_at at time zone 'UTC';
    end if;

    if lower(coalesce(seller_snapshot.plan, 'free')) <> 'free'
       and active_entitlement_expiry is not null
       and active_entitlement_expiry > effective_now then
        return jsonb_build_object(
            'ok', false,
            'code', 'EXISTING_ENTITLEMENT_ACTIVE'
        );
    end if;

    if exists (
        select 1
          from public.seller_subscription_orders subscription_order
         where subscription_order.seller_id = seller_snapshot.id
           and subscription_order.telegram_id = seller_snapshot.telegram_id::text
           and subscription_order.status in ('paid', 'applied')
    ) then
        return jsonb_build_object(
            'ok', false,
            'code', 'PAID_ACCESS_HISTORY'
        );
    end if;

    if exists (
        select 1
          from public.subscription_payments legacy_payment
         where legacy_payment.seller_id = seller_snapshot.id
           and legacy_payment.telegram_id = seller_snapshot.telegram_id::text
           and legacy_payment.status = 'applied'
    ) then
        return jsonb_build_object(
            'ok', false,
            'code', 'PAID_ACCESS_HISTORY'
        );
    end if;

    trial_expiry := effective_now + make_interval(days => trial_days);

    insert into public.seller_trial_grants (
        seller_id,
        telegram_id,
        trial_kind,
        plan,
        activated_at,
        expires_at,
        source
    )
    values (
        seller_snapshot.id,
        seller_snapshot.telegram_id::text,
        p_kind,
        settings_snapshot.trial_plan,
        effective_now,
        trial_expiry,
        trial_source
    )
    returning * into existing_grant;

    update public.sellers
       set plan = settings_snapshot.trial_plan,
           plan_expires_at = trial_expiry at time zone 'UTC',
           active = true,
           subscription_expiring_notified_at = null,
           subscription_expired_notified_at = null
     where id = seller_snapshot.id;

    return jsonb_build_object(
        'ok', true,
        'reused', false,
        'code', 'TRIAL_ACTIVATED',
        'grant_id', existing_grant.id,
        'seller_id', seller_snapshot.id,
        'trial_kind', p_kind,
        'plan', settings_snapshot.trial_plan,
        'days', trial_days,
        'activated_at', effective_now,
        'expires_at', trial_expiry
    );
exception
    when unique_violation then
        select *
          into existing_grant
          from public.seller_trial_grants
         where telegram_id = seller_snapshot.telegram_id::text
         limit 1;

        if found then
            return jsonb_build_object(
                'ok', true,
                'reused', true,
                'code', 'TRIAL_ALREADY_GRANTED',
                'grant_id', existing_grant.id,
                'seller_id', existing_grant.seller_id,
                'trial_kind', existing_grant.trial_kind,
                'plan', existing_grant.plan,
                'activated_at', existing_grant.activated_at,
                'expires_at', existing_grant.expires_at
            );
        end if;
        raise;
end;
$function$;

revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from public;
revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from anon;
revoke all on function public.dz_activate_seller_trial(bigint, text, timestamptz) from authenticated;
grant execute on function public.dz_activate_seller_trial(bigint, text, timestamptz) to service_role;
