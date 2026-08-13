# Stage 16 Payment Core DB Foundation

Scope: provider-neutral seller subscription payment ledger only.

- Added `seller_subscription_orders`.
- Added `seller_payment_transactions`.
- Added provider-scoped external transaction uniqueness.
- Enabled RLS on both tables with no public policies.
- Added `dz_apply_subscription_order` as `SECURITY INVOKER`.
- Execute is intended only for `service_role`.
- Legacy `subscription_payments` and `nevo_apply_subscription_payment` remain unchanged.
- No provider secrets, Platega calls, Starsov calls, buyer-payment changes, or UI changes are included.

Live verification on 2026-08-13:
- both tables exist and RLS is enabled;
- no public policies exist on either table;
- expected indexes exist;
- `anon` and `authenticated` cannot execute `dz_apply_subscription_order`;
- `service_role` can execute it;
- new and legacy payment ledgers contained 0 rows after migration verification.
