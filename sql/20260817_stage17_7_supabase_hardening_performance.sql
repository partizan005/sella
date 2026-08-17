-- Stage 17.7 — Supabase hardening & performance
-- All DZ-owned objects in public are owned by postgres. Supabase-managed
-- supabase_admin default ACL is intentionally left untouched.

-- 1) Future DZ objects in public must fail closed for browser roles.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL PRIVILEGES ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL PRIVILEGES ON SEQUENCES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE EXECUTE ON FUNCTIONS FROM anon, authenticated;

-- 2) Remove current browser-role privileges unnecessary in the
-- server-authoritative DZ architecture. RLS remains enabled as defense-in-depth.
REVOKE ALL PRIVILEGES ON TABLE public.buyer_profiles
    FROM anon, authenticated;
REVOKE ALL PRIVILEGES ON TABLE public.seller_subscription_orders
    FROM anon, authenticated;
REVOKE ALL PRIVILEGES ON TABLE public.seller_payment_transactions
    FROM anon, authenticated;

-- Sequences have ACLs independent of table RLS. No browser runtime dependency
-- was observed; all ID allocation stays behind trusted backend/service_role.
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public
    FROM anon, authenticated;

-- 3) SECURITY DEFINER functions: explicitly place pg_temp after trusted public
-- so temporary objects cannot shadow unqualified references.
ALTER FUNCTION public.nevo_apply_subscription_payment(text,bigint,text,text,text,integer,text,text,text,text,text,boolean,boolean,timestamp with time zone,timestamp with time zone,boolean)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_create_checkout_reservation(text,text,text,text,text,text,text,jsonb,integer)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_delete_verified_review(text,text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_enforce_order_status_transition()
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_guard_product_active_reservations()
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_recalculate_review_aggregates(text,text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_refresh_product_inventory(text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_release_expired_reservations(integer)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_replace_product_variants(text,text,text,text,jsonb)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_reviews_aggregate_trigger()
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_save_verified_review(text,text,text,integer,text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_transition_order_status(text,text,text)
    SET search_path = public, pg_temp;

-- 4) Repair the proven stale relation before enforcing referential integrity.
DELETE FROM public.shop_subscriptions ss
WHERE NOT EXISTS (
    SELECT 1
    FROM public.sellers s
    WHERE s.id = ss.seller_id
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.shop_subscriptions'::regclass
          AND conname = 'shop_subscriptions_seller_id_fkey'
    ) THEN
        ALTER TABLE public.shop_subscriptions
            ADD CONSTRAINT shop_subscriptions_seller_id_fkey
            FOREIGN KEY (seller_id)
            REFERENCES public.sellers(id)
            ON DELETE CASCADE;
    END IF;
END
$$;

-- 5) Workload-backed indexes for current seller/buyer access paths and FK support.
CREATE INDEX IF NOT EXISTS products_seller_created_idx
    ON public.products (seller_id, created_at DESC);
CREATE INDEX IF NOT EXISTS orders_seller_created_idx
    ON public.orders (seller_id, created_at DESC);
CREATE INDEX IF NOT EXISTS orders_buyer_created_idx
    ON public.orders (buyer_telegram_id, created_at DESC);
CREATE INDEX IF NOT EXISTS home_banners_media_asset_idx
    ON public.home_banners (media_asset_id)
    WHERE media_asset_id IS NOT NULL;

-- 6) Remove only exact duplicate indexes; constraint-backed indexes remain.
DROP INDEX IF EXISTS public.favorites_telegram_product_uidx;
DROP INDEX IF EXISTS public.online_users_user_id_uidx;
DROP INDEX IF EXISTS public.shop_subscriptions_telegram_seller_uidx;
DROP INDEX IF EXISTS public.online_users_last_seen_idx;
