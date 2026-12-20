-- DZ seller free mode — quota trigger, launch protection and admin switch.
--
-- Lock order:
--   INSERT trigger:  platform_flags(SHARE) -> seller advisory lock -> entitlement read
--   UPDATE trigger:  seller advisory lock -> entitlement read (MVCC, no flag lock)
--   admin switch:    platform_flags(UPDATE) -> products bulk UPDATE
-- The UPDATE trigger deliberately does not take FOR SHARE on the flag row:
-- the target product row is already locked before a BEFORE UPDATE trigger
-- runs, so waiting on the flag there would deadlock with the switch that holds
-- the flag and updates product rows. If a publish commits before the switch,
-- the switch updates launch_protected=true on that row after re-evaluating its
-- WHERE clause; if it commits after the switch, the trigger sees the new mode.

begin;

create or replace function public.nevo_enforce_product_plan_quota()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_ent record;
    v_count integer;
    v_was_published boolean;
    v_will_be_published boolean;
begin
    if new.seller_id is null then
        raise exception 'NEVO_ERROR:PRODUCT_SELLER_REQUIRED'
            using errcode = 'P0001';
    end if;

    if tg_op = 'UPDATE' and new.seller_id is distinct from old.seller_id then
        raise exception 'NEVO_ERROR:PRODUCT_SELLER_IMMUTABLE'
            using errcode = 'P0001';
    end if;

    if tg_op = 'INSERT' then
        -- Serialize new products with seller_free_mode transitions. The flag
        -- row lock is taken before any product row lock, so the switch can
        -- safely wait for in-flight inserts and then protect them as existing.
        perform 1
          from public.platform_flags
         where flag_key = 'seller_free_mode'
           for share;

        perform pg_advisory_xact_lock(
            hashtextextended('nevo-product-quota:' || new.seller_id::text, 0)
        );

        select * into v_ent
          from public.seller_effective_entitlement(new.seller_id);

        if v_ent.product_limit is not null then
            select count(*)::integer
              into v_count
              from public.products p
             where p.seller_id = new.seller_id;

            if v_count >= v_ent.product_limit then
                raise exception 'NEVO_ERROR:PRODUCT_PLAN_LIMIT:%', v_ent.product_limit
                    using errcode = 'P0001';
            end if;
        end if;
        return new;
    end if;

    -- Serialize quota-sensitive updates for one seller.
    perform pg_advisory_xact_lock(
        hashtextextended('nevo-product-quota:' || new.seller_id::text, 0)
    );

    select * into v_ent
      from public.seller_effective_entitlement(new.seller_id);

    v_was_published := coalesce(
        old.extra_fields->'is_published',
        'true'::jsonb
    ) <> 'false'::jsonb;
    v_will_be_published := coalesce(
        new.extra_fields->'is_published',
        'true'::jsonb
    ) <> 'false'::jsonb;

    if v_will_be_published
       and not v_was_published
       and not coalesce(old.launch_protected, false)
       and not coalesce(new.launch_protected, false)
       and v_ent.product_limit is not null then
        select count(*)::integer
          into v_count
          from public.products p
         where p.seller_id = new.seller_id
           and p.id <> old.id
           and coalesce(
               p.extra_fields->'is_published',
               'true'::jsonb
           ) <> 'false'::jsonb;

        if v_count >= v_ent.product_limit then
            raise exception 'NEVO_ERROR:PRODUCT_PLAN_LIMIT:%', v_ent.product_limit
                using errcode = 'P0001';
        end if;
    end if;

    return new;
end;
$$;

revoke all on function public.nevo_enforce_product_plan_quota() from public;
revoke all on function public.nevo_enforce_product_plan_quota() from anon;
revoke all on function public.nevo_enforce_product_plan_quota() from authenticated;
revoke all on function public.nevo_enforce_product_plan_quota() from service_role;

drop trigger if exists nevo_enforce_product_plan_quota_trigger
on public.products;

create trigger nevo_enforce_product_plan_quota_trigger
before insert or update of seller_id, extra_fields
on public.products
for each row
execute function public.nevo_enforce_product_plan_quota();

comment on function public.nevo_enforce_product_plan_quota() is
'DZ free mode: serializes product quota checks, skips unlimited free mode, and protects launch products during mode changes.';

create or replace function public.dz_admin_set_seller_free_mode(
    p_enabled boolean,
    p_actor_telegram_id text,
    p_reason text default null,
    p_ai_daily_limit_per_seller integer default null,
    p_ai_daily_global_limit integer default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_flag public.platform_flags%rowtype;
    v_changed boolean := false;
    v_limits_changed boolean := false;
    v_protected_count integer := 0;
    v_now timestamptz := clock_timestamp();
    v_actor text := nullif(btrim(coalesce(p_actor_telegram_id, '')), '');
    v_reason text := nullif(btrim(coalesce(p_reason, '')), '');
    v_seller_limit integer;
    v_global_limit integer;
    v_ended_at timestamptz;
    v_after public.platform_flags%rowtype;
begin
    if p_enabled is null then
        raise exception 'NEVO_ERROR:INVALID_FREE_MODE'
            using errcode = 'P0001';
    end if;
    if v_actor is null or v_actor !~ '^[0-9]{1,32}$' then
        raise exception 'NEVO_ERROR:INVALID_ACTOR'
            using errcode = 'P0001';
    end if;
    if v_reason is not null and char_length(v_reason) > 500 then
        raise exception 'NEVO_ERROR:REASON_TOO_LONG'
            using errcode = 'P0001';
    end if;
    if p_ai_daily_limit_per_seller is not null
       and (p_ai_daily_limit_per_seller < 0 or p_ai_daily_limit_per_seller > 1000) then
        raise exception 'NEVO_ERROR:INVALID_AI_DAILY_LIMIT'
            using errcode = 'P0001';
    end if;
    if p_ai_daily_global_limit is not null
       and (p_ai_daily_global_limit < 0 or p_ai_daily_global_limit > 1000000) then
        raise exception 'NEVO_ERROR:INVALID_AI_GLOBAL_LIMIT'
            using errcode = 'P0001';
    end if;

    select * into v_flag
      from public.platform_flags
     where flag_key = 'seller_free_mode'
       for update;
    if not found then
        raise exception 'NEVO_ERROR:PLATFORM_FLAG_MISSING'
            using errcode = 'P0001';
    end if;

    v_seller_limit := coalesce(p_ai_daily_limit_per_seller, v_flag.ai_daily_limit_per_seller);
    v_global_limit := coalesce(p_ai_daily_global_limit, v_flag.ai_daily_global_limit);

    if p_enabled then
        v_ended_at := null;
        if v_flag.enabled is distinct from true then
            v_changed := true;
        end if;
    else
        if v_flag.enabled is true then
            v_ended_at := v_now;
            v_changed := true;
        else
            v_ended_at := v_flag.free_mode_ended_at;
        end if;
    end if;

    if v_seller_limit is distinct from v_flag.ai_daily_limit_per_seller
       or v_global_limit is distinct from v_flag.ai_daily_global_limit then
        v_limits_changed := true;
    end if;

    if v_changed or v_limits_changed then
        update public.platform_flags
           set enabled = p_enabled,
               free_mode_ended_at = case
                   when p_enabled then null
                   else coalesce(v_ended_at, free_mode_ended_at)
               end,
               ai_daily_limit_per_seller = v_seller_limit,
               ai_daily_global_limit = v_global_limit,
               updated_at = v_now,
               updated_by = v_actor
         where flag_key = 'seller_free_mode';
    end if;

    -- Disabling free mode protects every product that exists at this moment:
    -- protected products are never auto-hidden when a plan expires later.
    if v_changed and not p_enabled then
        update public.products
           set launch_protected = true
         where launch_protected = false;
        get diagnostics v_protected_count = row_count;
    end if;

    select * into v_after
      from public.platform_flags
     where flag_key = 'seller_free_mode';

    if v_changed or v_limits_changed then
        insert into public.audit_logs (
            actor_telegram_id,
            actor_role,
            seller_id,
            action,
            entity_type,
            entity_id,
            outcome,
            request_id,
            metadata
        )
        values (
            v_actor,
            'superadmin',
            null,
            'platform.seller_free_mode_changed',
            'platform_flag',
            'seller_free_mode',
            'success',
            gen_random_uuid()::text,
            jsonb_build_object(
                'enabled', p_enabled,
                'previous_enabled', v_flag.enabled,
                'changed', v_changed,
                'limits_changed', v_limits_changed,
                'free_mode_ended_at', v_after.free_mode_ended_at,
                'ai_daily_limit_per_seller', v_after.ai_daily_limit_per_seller,
                'ai_daily_global_limit', v_after.ai_daily_global_limit,
                'protected_products', v_protected_count,
                'reason', v_reason
            )
        );
    end if;

    return jsonb_build_object(
        'ok', true,
        'changed', v_changed,
        'limits_changed', v_limits_changed,
        'enabled', v_after.enabled,
        'free_mode_ended_at', v_after.free_mode_ended_at,
        'ai_daily_limit_per_seller', v_after.ai_daily_limit_per_seller,
        'ai_daily_global_limit', v_after.ai_daily_global_limit,
        'protected_products', v_protected_count
    );
end;
$$;

revoke all on function public.dz_admin_set_seller_free_mode(boolean, text, text, integer, integer)
    from public, anon, authenticated;
grant execute on function public.dz_admin_set_seller_free_mode(boolean, text, text, integer, integer)
    to service_role;

comment on function public.dz_admin_set_seller_free_mode(boolean, text, text, integer, integer) is
'DZ free mode: service-only admin switch. Disabling atomically marks all existing products launch_protected and writes audit_logs.';

commit;
