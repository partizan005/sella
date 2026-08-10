-- Stage 16.2F — Telegram-only buyer catalog boundary.
-- Buyer reads go through the trusted backend with verified Telegram initData.
-- No table data is modified by this migration.

drop policy if exists public_read_products on public.products;
drop policy if exists public_read_sellers on public.sellers;

revoke all privileges on table public.products from anon, authenticated;
revoke all privileges on table public.sellers from anon, authenticated;
revoke all privileges on table public.product_variant_catalog from anon, authenticated;
