-- Stage 16.0R — close direct browser access to product_events.
-- Runtime writes/reads are performed only by the trusted backend service role.

begin;

drop policy if exists "Allow all for product_events"
on public.product_events;

revoke all privileges
on table public.product_events
from anon, authenticated;

revoke all privileges
on sequence public.product_events_id_seq
from anon, authenticated;

commit;
