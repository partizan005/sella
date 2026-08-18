begin;

create or replace function public.nevo_enforce_product_plan_quota()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_plan text;
    v_expires_at timestamp without time zone;
    v_limit integer;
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

    -- Serialize every quota-sensitive write for one seller. The lock is
    -- transaction-scoped and therefore releases on commit or rollback.
    perform pg_advisory_xact_lock(
        hashtextextended('nevo-product-quota:' || new.seller_id::text, 0)
    );

    select
        lower(coalesce(s.plan, 'free')),
        s.plan_expires_at
    into v_plan, v_expires_at
    from public.sellers s
    where s.id = new.seller_id;

    if not found then
        raise exception 'NEVO_ERROR:SELLER_NOT_FOUND'
            using errcode = 'P0001';
    end if;

    if v_plan not in ('free', 'basic', 'pro', 'vip') then
        v_plan := 'free';
    end if;
    if v_plan <> 'free'
       and v_expires_at is not null
       and v_expires_at <= timezone('UTC', now()) then
        v_plan := 'free';
    end if;

    v_limit := case v_plan
        when 'basic' then 30
        when 'pro' then 999999
        when 'vip' then 999999
        else 5
    end;

    if tg_op = 'INSERT' then
        select count(*)::integer
        into v_count
        from public.products p
        where p.seller_id = new.seller_id;

        if v_count >= v_limit then
            raise exception 'NEVO_ERROR:PRODUCT_PLAN_LIMIT:%', v_limit
                using errcode = 'P0001';
        end if;
        return new;
    end if;

    v_was_published := coalesce(
        old.extra_fields->'is_published',
        'true'::jsonb
    ) <> 'false'::jsonb;
    v_will_be_published := coalesce(
        new.extra_fields->'is_published',
        'true'::jsonb
    ) <> 'false'::jsonb;

    if v_will_be_published and not v_was_published then
        select count(*)::integer
        into v_count
        from public.products p
        where p.seller_id = new.seller_id
          and p.id <> old.id
          and coalesce(
              p.extra_fields->'is_published',
              'true'::jsonb
          ) <> 'false'::jsonb;

        if v_count >= v_limit then
            raise exception 'NEVO_ERROR:PRODUCT_PLAN_LIMIT:%', v_limit
                using errcode = 'P0001';
        end if;
    end if;

    return new;
end;
$$;

revoke all on function public.nevo_enforce_product_plan_quota() from public;
revoke all on function public.nevo_enforce_product_plan_quota() from anon;
revoke all on function public.nevo_enforce_product_plan_quota() from authenticated;

drop trigger if exists nevo_enforce_product_plan_quota_trigger
on public.products;

create trigger nevo_enforce_product_plan_quota_trigger
before insert or update of seller_id, extra_fields
on public.products
for each row
execute function public.nevo_enforce_product_plan_quota();

comment on function public.nevo_enforce_product_plan_quota() is
'Stage P2.4: serializes per-seller product quota checks and rejects concurrent plan-limit bypasses.';

commit;
