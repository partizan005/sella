-- Stage 17.7.1 — Supabase residual hardening
-- Applied to production on 2026-08-17 after the Stage 17.7 verification pass.
-- Close the remaining function_search_path_mutable advisories and add a
-- covering index for shop_subscriptions.seller_id.

ALTER FUNCTION public.nevo_csv_canonical(text,text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_csv_contains(text,text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_order_status_code(text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_status_confirms_reservation(text)
    SET search_path = public, pg_temp;
ALTER FUNCTION public.nevo_status_is_cancelled(text)
    SET search_path = public, pg_temp;

CREATE INDEX IF NOT EXISTS shop_subscriptions_seller_id_idx
    ON public.shop_subscriptions (seller_id);
