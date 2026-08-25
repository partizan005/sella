# Stage P3.4 — DZ Seller Checkout UX + Runtime Wiring

Status: **SUPERSEDED BY P3.4R — NEVER DEPLOYED**

Date: 2026-08-25

The first P3.4 candidate introduced an unnecessary server-to-server HTTP hop
between a hypothetical separate DZ Seller runtime and the canonical DZ API.

A read-only reconstruction of the already-closed P2.3.2 production topology
proved that this assumption was wrong: `@dz_seller_bot` already runs by
secret-verified Telegram webhook inside the existing **Docker DZ API** process.
P2.3.2 intentionally avoided creating a third always-on Timeweb app.

The incorrect P3.4 candidate was never merged to `main`, never deployed to
Timeweb, never configured in Platega, and never created a payment.

Its internal-route/token files are retired by **P3.4R — Runtime Topology
Correction**. Git history preserves the original candidate for auditability.
