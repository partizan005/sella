# DZ UI-9 Integrated Release Design

## Goal

Build one clean release candidate from the already-verified cumulative UI-9 branch without independently merging overlapping PRs #108, #109, or #110.

## Source of truth

- Base: `stage/ui9-share-sheet-lifecycle` at `dd2a01034e7c69231f05807d56307d311a2092c5`.
- That branch is cumulative UI-1 through UI-9 and was 70 commits ahead / 0 behind the audited `main` (`3feec388c5ca09eb4c394db32f1505c99192284b`).
- Exact-head UI-9 source/browser checks, DZ Regression Gate, and Stage 17.7 Hardening were green.

## Reconciliation decisions

### PR #108 — do not merge separately
UI-9 contains the evolved UI-1 interaction lifecycle and later UI-9 share-sheet lifecycle behavior. Re-merging the earlier UI-1 PR would duplicate or regress the cumulative owner.

### PR #109 — do not merge separately
The canonical DZ FastAPI identity repair is already present in UI-9. `bot/fastapi_http_policy.py` and `bot/fastapi_observability.py` match the repaired blobs used by the baseline repair work.

### PR #110 — use only proven missing repairs
PR #110 is not a mergeable unit: its current head has RED DZ Regression, FastAPI Final Cutover, and Product Image Pipeline workflows. Only the following missing repairs are imported:

1. `scripts/stage_p2_5a_bank_review_native_support_regression_check.py`
   - remove obsolete exact tariff/payment-rail ownership;
   - verify current centralized `dz_seller_plans` authority instead;
   - preserve native-support security and provider-independent boundaries.

2. `tests/backend/test_platega_reconciliation_health.py`
   - retire tests/imports for removed temporary `pay_sync` diagnostics;
   - retain the five live Platega reconciliation readiness contracts.

3. `.github/workflows/fastapi-production-cutover-verification.yml`
   - install existing pinned `requirements-dev.txt` rather than modifying production dependencies;
   - run backend tests with `python -m pytest`;
   - update the stale runtime invariant from 45 to the current canonical 46 operations;
   - preserve historical cutover evidence files unchanged.

No other #110 file replaces an evolved UI-9 guard in this Stage.

## FastAPI 46-operation evidence

Current `bot/fastapi_server.py` declares:
- `CANONICAL_ROUTE_TARGET = 46`;
- `NATIVE_ROUTE_COUNT = 46`;
- `MIGRATION_PHASE = "canonical-parity-46-of-46"`.

Current `tests/backend/test_openapi_contract.py` requires:
- 44 literal canonical operations;
- 2 dynamic webhook operations;
- 46 canonical operations total.

Therefore the Final Cutover workflow must validate 46, not revert runtime metadata to 45.

## Product Image Pipeline handling

The #110 Product Image failure is not treated as a photo-processing regression: its image-pipeline unit suite is 8/8 green and 6/7 E2E scenarios pass. The failing scenario is the seller editor/nested-photo-sheet close lifecycle, which intersects the cumulative UI interaction stack missing from #110's baseline-only branch.

No speculative product-editor workaround is added. The exact Product Image Pipeline workflow must run on the integrated UI-9 candidate. If it is still RED there, diagnose that integrated failure before any fix.

## Security and architecture boundaries

- No SQL/DDL or live Supabase mutation.
- No API route, payment behavior, seller authority, inventory authority, order-state authority, RLS, or storage behavior changes.
- No production dependency change; `requirements.txt` remains untouched.
- No new frontend owner or CSS override layer.
- UI-1 through UI-9 runtime behavior remains owned by the cumulative UI-9 implementation.

## Release gate

Do not merge or close superseded PRs until the integrated candidate has fresh PR-to-main evidence for at least:
- DZ Regression Gate;
- FastAPI Final Production Cutover;
- Stage P2.5A Bank Review Native Support;
- Stage 17.7 Supabase Hardening;
- DZ Product Image Pipeline;
- UI-9 / interaction-sensitive browser coverage triggered by the candidate diff.

After GREEN, review the full diff against `main`, confirm mergeability, then close #108/#109/#110 as superseded and merge only the integrated candidate.