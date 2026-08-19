# Stage P2.11 — Entitlement Origin & Safety

## Status
IMPLEMENTED ON ISOLATED CANDIDATE / PRODUCTION HOLD

## Audit
- P2.7/P2.10B already protect future trial activation from existing entitlements; they do not explain legacy/manual origin.
- Current superadmin plan changes are performed through the trusted `/seller-action` backend path.
- Live `audit_logs` contains successful `seller.change_plan` events from `superadmin`, so a current plan can be proven as manual when the latest successful manual plan event matches the current plan.
- Historical expiry changes were not recorded in the plan-change audit metadata; P2.11 therefore never claims that a current expiry was created by the audited plan-change event.
- Existing payment-history tables are read as evidence only. No payment row is synthesized.
- P2.7 trial tables remain release-held in production; P2.11 tolerates missing trial history and marks classification as partial rather than rewriting access.

## Design
Evidence precedence for the current entitlement:
1. provider-paid evidence only when the record is `applied`, the plan matches, and its applied expiry matches the seller's current expiry;
2. active non-revoked trial only when the plan and trial expiry both match the seller's current entitlement;
3. successful superadmin manual evidence only when the latest successful manual plan event matches the current plan;
4. preserved legacy classification from the current plan/expiry shape.

Old paid/trial/manual history that does not prove the current entitlement is surfaced as stale evidence and never overrides the current seller row.

Read-only origins:
- `FREE_START`
- `PROVIDER_PAID`
- `TRIAL`
- `MANUAL_ADMIN`
- `LEGACY_INDEFINITE`
- `LEGACY_FAR_FUTURE`
- `LEGACY_TIMED`
- `LEGACY_EXPIRED`
- `LEGACY_UNKNOWN`

Legacy/manual ambiguity is fail-safe: P2.11 preserves the seller row and only surfaces warnings.

## Implementation
- Added a server-only classifier and trusted superadmin endpoint `POST /control/entitlements/inspect`.
- Auth uses Telegram initData verification plus configured superadmin identity and rate limiting.
- Provider/trial current-entitlement proof uses a narrow expiry timestamp tolerance; missing or mismatching expiry is treated as historical evidence, not current authority.
- Added a read-only `Доступ` tab to DZ Control Plane with origin counts, seller-safe labels, current plan/expiry, evidence notes, and warnings.
- No raw seller Telegram IDs, payment charge IDs, payment keys, or invoice payloads are returned by the P2.11 endpoint.
- No normalize/change/grant action exists in the P2.11 UI.
- Added permanent P2.11 regression workflow/gate.
- Regression verification exposed that the P2.8B workflow's exact-scope check rejected intentional descendant Stages. Its workflow is now stack-aware: strict scope remains enforced on the native P2.8B base, while descendant Stages run the P2.8B invariant checks without reinterpreting the child diff as P2.8B scope.

## Safety invariants
P2.11 does **not**:
- change `sellers.plan` or `plan_expires_at`;
- convert legacy `vip/basic/pro` values;
- shorten far-future expiries or add an expiry to indefinite access;
- create payment history;
- grant/revoke trial access;
- alter Platega/Stars/tariff behavior;
- contain or apply SQL/DDL;
- deploy or promote production.

## Live audit example
The current `My magazine` seller has plan `vip` through 2027 and a matching latest successful superadmin `seller.change_plan -> vip` audit event. P2.11 classifies the plan origin as `MANUAL_ADMIN`; the expiry itself is surfaced as historically unverified because old plan-change audit metadata did not record it.

## Remaining
- Production release is held for the Platega bank review.
- P2.7 then P2.10B migrations remain pending until the hold is lifted and an exact SQL plan is reviewed.
- After migrations/release, perform authenticated Telegram runtime smoke for the new Control Plane tab and endpoint.

## Next Stage
After Platega approval: fresh read-only release audit → review/apply pending P2.7 + P2.10B SQL in order → verify → compose/merge once → production smoke → P3 Platega provider integration.
