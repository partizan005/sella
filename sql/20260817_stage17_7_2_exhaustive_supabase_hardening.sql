-- Stage 17.7.2 — Exhaustive Supabase hardening and performance
-- Server-authoritative DZ architecture: browser roles remain fail-closed.

-- 1) Existing view/function residual hardening.
ALTER VIEW public.product_variant_catalog
    SET (security_invoker = true);

ALTER FUNCTION public.dz_apply_subscription_order(uuid, timestamptz)
    SET search_path = public, pg_temp;

-- 2) Remove a legacy no-op Storage policy. Both media buckets remain public
-- for object delivery; uploads and mutations remain service-only.
DROP POLICY IF EXISTS "public_access 1ifhysk_0"
    ON storage.objects;

-- 3) Enforce seller identity assumptions used throughout the backend.
ALTER TABLE public.sellers
    ALTER COLUMN telegram_id SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS sellers_telegram_id_uidx
    ON public.sellers (telegram_id);

CREATE INDEX IF NOT EXISTS sellers_slug_lookup_idx
    ON public.sellers (slug);

-- 4) Cover the seller analytics workload.
CREATE INDEX IF NOT EXISTS product_events_product_type_idx
    ON public.product_events (product_id, event_type);

-- 5) Fail-closed guard for future DZ-owned objects in public.
-- Only postgres-owned objects are changed; Supabase-managed supabase_admin
-- objects and default ACLs are deliberately left untouched.
CREATE SCHEMA IF NOT EXISTS private AUTHORIZATION postgres;

REVOKE ALL ON SCHEMA private
    FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION private.dz_harden_public_ddl()
RETURNS event_trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
DECLARE
    cmd record;
BEGIN
    FOR cmd IN
        SELECT *
        FROM pg_event_trigger_ddl_commands()
        WHERE schema_name = 'public'
    LOOP
        IF cmd.classid = 'pg_class'::regclass
           AND EXISTS (
               SELECT 1
               FROM pg_class c
               WHERE c.oid = cmd.objid
                 AND c.relowner = 'postgres'::regrole
           ) THEN
            CASE cmd.object_type
                WHEN 'table' THEN
                    EXECUTE format(
                        'ALTER TABLE %s ENABLE ROW LEVEL SECURITY',
                        cmd.object_identity
                    );
                    EXECUTE format(
                        'REVOKE ALL PRIVILEGES ON TABLE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                WHEN 'partitioned table' THEN
                    EXECUTE format(
                        'ALTER TABLE %s ENABLE ROW LEVEL SECURITY',
                        cmd.object_identity
                    );
                    EXECUTE format(
                        'REVOKE ALL PRIVILEGES ON TABLE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                WHEN 'view' THEN
                    EXECUTE format(
                        'ALTER VIEW %s SET (security_invoker = true)',
                        cmd.object_identity
                    );
                    EXECUTE format(
                        'REVOKE ALL PRIVILEGES ON TABLE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                WHEN 'materialized view' THEN
                    EXECUTE format(
                        'REVOKE ALL PRIVILEGES ON TABLE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                WHEN 'sequence' THEN
                    EXECUTE format(
                        'REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                ELSE
                    NULL;
            END CASE;
        ELSIF cmd.classid = 'pg_proc'::regclass
              AND EXISTS (
                  SELECT 1
                  FROM pg_proc p
                  WHERE p.oid = cmd.objid
                    AND p.proowner = 'postgres'::regrole
              ) THEN
            CASE cmd.object_type
                WHEN 'function' THEN
                    EXECUTE format(
                        'REVOKE EXECUTE ON FUNCTION %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                WHEN 'procedure' THEN
                    EXECUTE format(
                        'REVOKE EXECUTE ON PROCEDURE %s FROM PUBLIC, anon, authenticated',
                        cmd.object_identity
                    );
                ELSE
                    NULL;
            END CASE;
        END IF;
    END LOOP;
END;
$function$;

REVOKE ALL ON FUNCTION private.dz_harden_public_ddl()
    FROM PUBLIC, anon, authenticated;

DROP EVENT TRIGGER IF EXISTS dz_harden_public_ddl_guard;

CREATE EVENT TRIGGER dz_harden_public_ddl_guard
ON ddl_command_end
WHEN TAG IN (
    'CREATE TABLE',
    'CREATE TABLE AS',
    'SELECT INTO',
    'CREATE VIEW',
    'CREATE MATERIALIZED VIEW',
    'CREATE SEQUENCE',
    'CREATE FUNCTION',
    'CREATE PROCEDURE'
)
EXECUTE FUNCTION private.dz_harden_public_ddl();

-- 6) Refresh planner statistics after the schema/index changes.
ANALYZE public.api_rate_limits;
ANALYZE public.audit_logs;
ANALYZE public.buyer_notification_preferences;
ANALYZE public.buyer_profiles;
ANALYZE public.control_media_assets;
ANALYZE public.favorites;
ANALYZE public.home_banners;
ANALYZE public.inventory_movements;
ANALYZE public.media_assets;
ANALYZE public.nevo_bot_ui_settings;
ANALYZE public.nevo_runtime_leases;
ANALYZE public.online_users;
ANALYZE public.orders;
ANALYZE public.product_events;
ANALYZE public.product_variants;
ANALYZE public.products;
ANALYZE public.reviews;
ANALYZE public.seller_payment_transactions;
ANALYZE public.seller_subscription_orders;
ANALYZE public.sellers;
ANALYZE public.shop_subscriptions;
ANALYZE public.subscription_payments;
