# DZ CI-1 Manual Gate Executability Amendment

**Stage:** DZ CI-1 — Actions Budget & Gate Consolidation
**Applies to:** `docs/superpowers/plans/2026-09-06-dz-ci1-actions-budget-gate-consolidation.md` Task 4
**Status:** implementation-time correction discovered during read-before-write audit

## Reason

The approved Task 4 said to convert each closed Stage workflow to `workflow_dispatch` by changing only its top-level `on:` block.

During implementation, four historical workflows were found to contain job-level event guards that depended on the old automatic event or Stage branch:

- `.github/workflows/stage-ui6-seller-keyboard-safety.yml`
- `.github/workflows/stage-ui7-tap-feedback-integrity.yml`
- `.github/workflows/stage-ui8-buyer-notification-preference.yml`
- `.github/workflows/stage-ui9-share-sheet-lifecycle.yml`

Examples included `github.event_name == 'pull_request'`, a specific `github.ref`, and UI-9's push commit-message marker. After replacing the top-level trigger with `workflow_dispatch`, those guards would make the manual historical gate silently skip its browser jobs.

That would violate the approved CI-1 design requirement that closed Stage workflows remain available as usable manual regression gates.

## Corrected implementation rule

For all 23 historical workflows:

```yaml
on:
  workflow_dispatch:
```

For UI-6, UI-7, UI-8 and UI-9 only, remove the job-level event-specific `if:` guard that would prevent the job from running under `workflow_dispatch`.

Do not change:

- workflow names;
- job names;
- test commands;
- browser projects;
- timeouts;
- diagnostics/failure-only artifact behavior;
- application/runtime code.

Step-level diagnostic guards such as `if: failure()` remain unchanged.

## Permanent guard

`scripts/ci1_workflow_contract.py` now rejects historical workflows that:

1. retain automatic top-level triggers; or
2. contain job-level guards based on `github.event_name`, `github.event.head_commit`, or `github.ref` that can make a `workflow_dispatch` run incomplete.

`tests/unit/test_ci1_workflow_contract.py` includes a regression test for this condition and separately confirms that step-level `if: failure()` remains valid.

## Scope impact

This amendment changes CI orchestration only. It does not change `webapp/**`, `bot/**`, `sql/**`, Supabase, payments, Vercel runtime behavior, or production application logic.
