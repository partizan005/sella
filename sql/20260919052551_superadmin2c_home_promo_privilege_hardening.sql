-- DZ SUPERADMIN-2C — Home Promo privilege hardening.
-- Supabase default privileges may grant service_role capabilities beyond the
-- intended singleton CRUD surface, so reset to exact least privilege.

begin;

revoke all on table public.home_promo_settings from service_role;
grant select, insert, update on table public.home_promo_settings to service_role;

commit;
