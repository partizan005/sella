# Stage 17.7.2 — Exhaustive Supabase Hardening & Performance

Date: 2026-08-17

## Scope

- Production Supabase project `afuqlhopqxuxiyrmckwo` (`partizan005 Nevo`)
- GitHub repository `partizan005/sella`, branch `main`
- Baseline audited at GitHub commit `88536335c9e761aed9e235b40763f4365346ee22`
- Production migration `20260817095112_stage17_7_2_exhaustive_supabase_hardening`

## Changes

- Set `public.product_variant_catalog` to `security_invoker=true` while retaining `security_barrier=true`.
- Pinned `public.dz_apply_subscription_order(uuid,timestamptz)` to `search_path=public, pg_temp`.
- Removed the legacy no-op Storage policy `public_access 1ifhysk_0`.
- Made `public.sellers.telegram_id` mandatory and uniquely indexed.
- Added a direct `sellers(slug)` lookup index for the production `.eq("slug", ...)` workload.
- Added `product_events(product_id,event_type)` for seller analytics reads.
- Added a private fail-closed DDL event trigger for future `postgres`-owned DZ objects in `public`:
  - tables receive RLS and lose browser grants;
  - views receive `security_invoker` and lose browser grants;
  - materialized views and sequences lose browser grants;
  - functions and procedures lose execution rights for `PUBLIC`, `anon`, and `authenticated`.
- Refreshed planner statistics for all DZ tables in `public`.

## Verification

- Migration applied successfully and recorded as `20260817095112`.
- All three new indexes are valid and ready.
- `sellers.telegram_id` is `NOT NULL`; duplicate and null counts are zero.
- Public tables without RLS: zero.
- Browser-readable DZ tables/views/sequences: zero.
- Browser-executable DZ public functions: zero.
- DDL guard is enabled and limited to the intended CREATE tags.
- Transactional table/view/function probe passed; all probe objects were removed by rollback.
- The repository regression gate passes the positive fixture and rejects a deliberate browser-grant regression.
- Storage public object delivery remains enabled for `products` and `product-videos`.
- Security Advisor: 21 `INFO` findings only (`RLS enabled, no policy`), expected for deny-by-default backend-only tables.
- Performance Advisor: `INFO`-only unused-index notices; no index was removed on insufficient post-deployment statistics.
- No invalid indexes, duplicate indexes, unvalidated constraints, unindexed foreign keys, deadlocks, waiting locks, or long transactions were found.

## Performance evidence

- The main database cache hit ratio was about 99.999%.
- Historical temporary-file volume came from Supabase schema-introspection/dashboard queries, not DZ application queries.
- Confirmed workload-backed paths include seller lookup by Telegram ID/slug, product event analytics, and seller/buyer order pagination.
- High sequential-scan counts currently occur on very small tables and are not individually evidence of a production bottleneck.

## Residual observations

- Three legacy Storage objects have MIME metadata outside the current upload allowlists: two WebP images and one QuickTime-labelled MP4. They remain readable and were not rewritten because doing so safely requires media migration and URL/regression checks.
- Newly created indexes will initially appear unused until enough post-migration production traffic accumulates.

## Result

Stage 17.7.2 is production-applied and verified. The Supabase data plane remains server-authoritative and now fails closed for future DZ-owned public DDL as well as current objects.
