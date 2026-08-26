-- Stage P3.6B — retire the pre-P3.6 seller subscription payment storage.
--
-- IMPORTANT RELEASE ORDER:
-- 1. Deploy P3.6 runtime retirement first and verify production health/logs.
-- 2. Re-check the zero-data preconditions below against live Supabase.
-- 3. Apply this migration.
--
-- Historical migration files intentionally remain in git. `shop_subscriptions`
-- is the unrelated buyer -> shop follow relation and must not be touched.

DO $$
DECLARE
    legacy_payment_rows bigint;
    legacy_stars_paid_rows bigint;
BEGIN
    IF to_regclass('public.subscription_payments') IS NULL THEN
        RAISE EXCEPTION 'P3.6B_STOP: subscription_payments is missing before tracked cleanup';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relname = 'sellers'
          AND a.attname = 'stars_paid'
          AND a.attnum > 0
          AND NOT a.attisdropped
    ) THEN
        RAISE EXCEPTION 'P3.6B_STOP: sellers.stars_paid is missing before tracked cleanup';
    END IF;

    IF to_regclass('public.shop_subscriptions') IS NULL THEN
        RAISE EXCEPTION 'P3.6B_STOP: unrelated shop_subscriptions table is missing';
    END IF;

    SELECT count(*)
      INTO legacy_payment_rows
      FROM public.subscription_payments;

    IF legacy_payment_rows <> 0 THEN
        RAISE EXCEPTION
            'P3.6B_STOP: subscription_payments contains % row(s)',
            legacy_payment_rows;
    END IF;

    SELECT count(*)
      INTO legacy_stars_paid_rows
      FROM public.sellers
     WHERE coalesce(stars_paid, 0) > 0;

    IF legacy_stars_paid_rows <> 0 THEN
        RAISE EXCEPTION
            'P3.6B_STOP: sellers.stars_paid is non-zero for % seller(s)',
            legacy_stars_paid_rows;
    END IF;
END;
$$;

-- No CASCADE by design. An unexpected dependency must stop the migration.
DROP FUNCTION public.nevo_apply_subscription_payment(
    text,
    bigint,
    text,
    text,
    text,
    integer,
    text,
    text,
    text,
    text,
    text,
    boolean,
    boolean,
    timestamptz,
    timestamptz,
    boolean
);

DROP TABLE public.subscription_payments;

ALTER TABLE public.sellers
    DROP COLUMN stars_paid;

DO $$
BEGIN
    IF to_regclass('public.subscription_payments') IS NOT NULL THEN
        RAISE EXCEPTION 'P3.6B_VERIFY: subscription_payments still exists';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relname = 'sellers'
          AND a.attname = 'stars_paid'
          AND a.attnum > 0
          AND NOT a.attisdropped
    ) THEN
        RAISE EXCEPTION 'P3.6B_VERIFY: sellers.stars_paid still exists';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
          AND p.proname = 'nevo_apply_subscription_payment'
    ) THEN
        RAISE EXCEPTION 'P3.6B_VERIFY: legacy subscription RPC still exists';
    END IF;

    IF to_regclass('public.shop_subscriptions') IS NULL THEN
        RAISE EXCEPTION 'P3.6B_VERIFY: shop_subscriptions was removed unexpectedly';
    END IF;
END;
$$;
