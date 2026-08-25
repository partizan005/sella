# Stage P3.2 — Payment Order Authority

Status: **CANDIDATE IMPLEMENTATION — LIVE SQL / PRODUCTION HOLD**

Date: 2026-08-25

## Objective

Bind Platega payment creation to a server-authoritative DZ Seller subscription order without trusting seller id, amount, currency, internal plan, or access duration from Telegram/frontend inputs.

## Live read-only audit

Before implementation, live Supabase showed 5 seller rows, 5 distinct Telegram identities, all active, and empty new payment ledgers. No live rows were modified.

## Authority contract

The checkout service input is limited to verified Telegram identity, public plan key (`business` or `pro`), and optional Telegram username. Seller id, internal plan, amount, currency and access days come only from the trusted server catalog.

## Server-owned plan catalog

Business → internal `basic` → 9 990 RUB → 30 days. Pro → internal `pro` → 19 990 RUB → 30 days. Billing period is monthly; terms snapshot is `2026-08-13-v1`.

## Checkout service

Flow: resolve one active seller, resolve trusted offer, create local order first, call Platega exactly once, bind local order UUID into provider payload, bind Telegram identity into provider metadata, and atomically attach the provider transaction through `dz_attach_platega_transaction(...)` before returning a payment URL.

### Ambiguous create / attach invariant

P3.4 verification found a critical ambiguity in the first P3.2 candidate: it marked a local `created` order `failed` after provider-create errors. That could unlock a second checkout after a network timeout even though Platega may already have created the first payable transaction.

The candidate was corrected before launch. Once provider creation is attempted, network timeout, disconnect, malformed 2xx response, or successful provider creation followed by local attach failure leave the local order `created` for reconciliation. The unique open-order index blocks a blind second checkout. P3.4 may reuse an already-attached `pending` URL; an unresolved `created` order fails closed with `CHECKOUT_RECONCILIATION_REQUIRED`.

## Candidate migration — NOT APPLIED LIVE

The reviewed migration changes financial FKs from CASCADE to RESTRICT, revokes DELETE/TRUNCATE from service_role, creates one-open-Platega-order uniqueness, and adds backend-only `dz_attach_platega_transaction(...)` with provider/amount/currency verification.

## Regression

The P3.2 gate now explicitly protects the ambiguous-create invariant so provider/attach uncertainty can never silently unlock a second payable transaction.

## Production state

Production, live Supabase, environment variables, callbacks and real payments remain unchanged.
