# DZ CI-1 — Actions Budget & Gate Consolidation

Date: 2026-09-06
Status: Design approved in chat; implementation not started
Base: `main` @ `c230f4bea5a262598add4ce44def109482587060`

## 1. Problem

DZ currently has 24 workflow files in `main`, with a new UI-12 workflow pending on its feature branch. Many closed Stage workflows still trigger automatically on later pull requests because their `pull_request` path filters overlap shared frontend files such as `webapp/js/marketplace-app.js`, `webapp/js/frontend-composition.js`, seller workspace modules, `package.json`, and Playwright fixtures.

Several repository-wide workflows also trigger on every pull request regardless of the changed files. `DZ Regression Gate` and `Stage 17.7 Supabase Hardening Gate` additionally trigger on broad `stage**` pushes, so intermediate Stage commits consume Actions allowance before the final PR gate.

GitHub bills Linux Actions usage per job and rounds each job up to a whole minute. This makes many short jobs disproportionately expensive. A recent fully green UI-11 PR head used roughly 27 minutes of raw runner time but approximately 43 billed Actions minutes after per-job rounding. Browser-heavy jobs repeatedly install Chromium and WebKit in separate workflows, duplicating setup and test coverage.

The account's included Actions allowance is currently exhausted at 2,000 / 2,000 minutes, which blocks new GitHub-hosted runner execution.

## 2. Goals

1. Preserve DZ's production-first verification discipline and security gates.
2. Reduce billed GitHub Actions usage by eliminating redundant automatic workflows and repeated browser installation.
3. Keep Stage-specific historical regression workflows available for explicit manual or regression-driven use.
4. Make intermediate development commits cheap or free in GitHub Actions.
5. Make PR-to-main verification predictable and bounded.
6. Keep sensitive backend/payment/security checks fail-closed when relevant files change.
7. Keep Chromium and iPhone WebKit verification for frontend changes that require browser semantics.
8. Make CI cost observable enough that a similar allowance exhaustion is visible before it becomes a blocker.

## 3. Non-goals

- Do not weaken server authorization, Supabase/RLS protections, payment authority checks, or security regression coverage.
- Do not delete closed Stage tests or historical regression evidence.
- Do not change application runtime behavior, database schema, SQL, Supabase policies, Vercel runtime code, or payment logic as part of CI-1.
- Do not merge UI-12 as part of CI-1.
- Do not require paid GitHub Actions usage as the solution.
- Do not replace GitHub Actions with an external CI provider in this Stage.

## 4. Canonical CI architecture

CI-1 introduces three canonical automatic gates for pull requests to `main`.

### 4.1 Core Gate

Purpose: fast repository integrity checks that are useful for nearly every code PR.

Contents:
- checkout;
- Python syntax for canonical Python sources touched by the existing regression suite;
- JavaScript syntax for canonical frontend sources;
- `git diff --check`;
- dependency-lock/security source contracts;
- permanent lightweight security regression scripts;
- other deterministic script-level regressions that do not require dependency-heavy test environments or browsers.

Design rule: keep this as one Linux job where practical to avoid per-job rounding overhead.

Trigger:
- `pull_request` to `main` for application, test, workflow, dependency, SQL, or tooling paths;
- optional manual `workflow_dispatch`.

No broad automatic `push` trigger for ordinary Stage branches.

### 4.2 Backend / Security Gate

Purpose: run dependency-heavy backend, payment, API, database-contract, and security tests only when their scope is touched.

Trigger paths include relevant areas such as:
- `bot/**`;
- `tests/backend/**`;
- `openapi/**`;
- `tooling/**` API/security inventories;
- `requirements*.txt`;
- payment and reconciliation scripts;
- `sql/**` when a backend/schema contract may be affected;
- the Backend / Security workflow itself.

Contents should consolidate, rather than duplicate, the current focused backend suites from FastAPI cutover, product media, payment candidate, Supabase hardening, seller authority, and related permanent security regressions.

Backend tests that genuinely need different dependency sets may remain separate jobs only when combining them would create more risk or materially increase runtime. The default is consolidation.

### 4.3 Frontend Cross-Browser Gate

Purpose: verify buyer/seller frontend behavior using the canonical mobile browser engines without reinstalling browsers in many separate Stage workflows.

Trigger paths include:
- `webapp/**`;
- `tests/e2e/**`;
- Playwright configuration;
- `package.json` / `package-lock.json`;
- frontend-related scripts;
- the Frontend workflow itself.

Execution model:
1. one job installs Node dependencies once;
2. one job installs Chromium and WebKit together once;
3. the job runs the selected canonical Chromium suite;
4. the same job then runs the selected canonical iPhone WebKit suite;
5. diagnostics are uploaded only on failure.

The initial implementation may use one consolidated cross-browser job because it minimizes billing-rounding overhead and browser-install duplication. Parallel jobs are not the default because the current constraint is Actions allowance, not wall-clock latency.

The canonical suite must include currently relied-upon buyer/seller journeys plus the durable interaction contracts that protect known WebKit-sensitive behavior. Closed Stage tests remain available but are not all required to run on every frontend PR when their behavior is already covered by the canonical suite.

## 5. Closed Stage workflow policy

Existing `stage-*` and `stage-ui*` workflows remain in the repository as historical/manual regression gates unless there is a separate cleanup Stage later.

For workflows belonging to completed Stages:
- remove automatic `pull_request` execution to `main` when equivalent coverage is represented in a canonical CI-1 gate;
- remove broad automatic push behavior after the Stage is closed;
- retain `workflow_dispatch` where manual proof is useful;
- retain narrow branch push behavior only for an actively open Stage that still needs TDD/diagnostic iterations;
- do not reactivate a closed Stage automatically unless a regression is demonstrated.

This preserves traceability without paying for historical Stage isolation on every future PR.

## 6. Active Stage policy

An active feature Stage may temporarily own one focused workflow for TDD evidence.

Rules:
- source/static checks may run automatically on the active branch if they are cheap;
- browser jobs should not run on every intermediate commit by default;
- browser proof should be triggered only on the final Stage verification commit, PR, or an explicit manual dispatch/marker agreed for that Stage;
- after the Stage merges, its focused workflow is demoted to historical/manual status and durable coverage is absorbed into the canonical gates where appropriate.

This prevents Stage workflows from accumulating permanently as automatic PR gates.

## 7. Trigger model

### Intermediate development commit

Expected GitHub Actions cost: zero by default, except an intentionally enabled cheap active-Stage source contract.

Verification happens locally/read-only where possible before push.

### Final Stage branch verification

Run the focused Stage proof once when needed to prove TDD/browser behavior. Avoid repeated full browser runs for whitespace, docs, helper cleanup, or metadata-only commits.

### Pull request to `main`

Automatic required set is bounded to:
- Core Gate;
- Backend / Security Gate only if backend/security/payment/schema scope changed;
- Frontend Cross-Browser Gate only if frontend/browser scope changed;
- Vercel Preview remains independent for frontend deploy preview.

A mixed frontend/backend PR may legitimately run all three.

### Merge / production

Do not automatically rerun the entire historical matrix. Production verification should use deployment health/smoke checks appropriate to the changed scope.

## 8. Coverage preservation

Before any old automatic workflow is demoted, its unique assertions must be mapped to one of:

1. Core Gate script-level coverage;
2. Backend / Security Gate coverage;
3. Frontend Cross-Browser canonical coverage;
4. manual historical regression workflow when the assertion is Stage-specific and not appropriate for every PR.

No workflow is demoted solely because it is expensive. Coverage ownership must be explicit.

High-risk permanent contracts that must remain automatic when relevant include:
- frontend privacy/security checks;
- permanent seller/admin authority checks;
- payment readiness/payment authority checks;
- API surface hardening;
- Supabase hardening/schema contracts when relevant scope changes;
- dependency lock integrity;
- canonical buyer/seller journey coverage;
- WebKit-sensitive interaction lifecycle behavior.

## 9. Initial workflow migration candidates

The implementation audit will map every current workflow, but the following automatic behavior is already identified as a migration target:

Repository-wide PR workflows without useful path scoping:
- `dz-regression.yml`;
- `fastapi-production-cutover-verification.yml`;
- `stage-dz-brand-cutover-fastapi-runtime.yml`;
- `stage-product-image-pipeline.yml`;
- `stage-p2-5a-bank-review-native-support.yml`;
- `stage17-7-supabase-hardening.yml`.

Closed frontend Stage workflows whose paths overlap common frontend files and cause repeated Playwright installs are also candidates for demotion to manual/historical status after their unique contracts are mapped into the Frontend Cross-Browser Gate.

## 10. Billing budget target

Current observed example:
- UI-11 fully green PR head: about 27 raw runner minutes;
- approximately 43 billed minutes after per-job rounding.

CI-1 target for a typical frontend-only PR:
- approximately 5–10 billed Actions minutes.

Target reduction:
- roughly 70–85% versus the observed UI-11 PR pattern.

This is a design target, not a guaranteed number. The first successful post-reset CI-1 PR must measure actual billed/runtime behavior and update the Stage report with observed cost.

## 11. Branch protection

Current `main` is not protected and has no required status checks.

CI-1 implementation should prepare the repository for a small stable required-check set:
- Core Gate;
- Backend / Security Gate when relevant;
- Frontend Cross-Browser Gate when relevant.

Branch-protection changes themselves should only be applied after the new gates have run successfully and their names are stable. If the connected GitHub permissions cannot modify protection, this becomes a manual follow-up, not a reason to weaken CI.

## 12. Failure behavior

- Any applicable canonical gate failure blocks merge.
- Browser failures must preserve diagnostics only on failure.
- A skipped gate due to unrelated paths is expected and not treated as a regression.
- CI service/billing failure must be distinguished from test failure before changing product code.
- Do not add frontend workarounds to hide backend/database test failures.

## 13. Implementation sequence

1. Read-only inventory of every current workflow and unique contract.
2. Create a coverage ownership matrix: old workflow/test -> canonical gate or manual historical gate.
3. Add canonical Core Gate.
4. Add canonical Backend / Security Gate with path scoping.
5. Add canonical Frontend Cross-Browser Gate with one shared browser install per run.
6. Demote covered closed Stage workflows from automatic PR execution to manual/historical mode.
7. Remove broad `stage**` push execution from permanent global gates.
8. Validate workflow YAML/static structure without consuming GitHub Actions where possible.
9. After Actions allowance becomes available, execute a deliberately minimal verification sequence rather than triggering the full old matrix.
10. Measure actual job count, runtime, and billed-minute approximation.
11. Only after successful CI-1 verification, consider configuring stable required checks on `main`.
12. Resume UI-12 integration with the new bounded PR gate model.

## 14. Verification plan

Before GitHub-hosted runners are available:
- inspect final workflow diffs;
- validate YAML parsing locally/tool-assisted where possible;
- verify trigger/path logic statically;
- verify every demoted workflow has an explicit coverage owner;
- verify no application, SQL, RLS, payment, or runtime source changes are mixed into CI-1.

After Actions allowance is available:
- run Core Gate once;
- run only the applicable Backend / Security or Frontend gate for the CI-1 PR;
- confirm unrelated canonical gates skip correctly;
- confirm old closed Stage workflows do not automatically fan out;
- confirm Vercel behavior is unchanged;
- compare job count and billed-minute approximation against the UI-11 baseline;
- perform regression check on CI configuration itself.

## 15. Security and regression risks

### Risk: hidden coverage loss
Mitigation: mandatory coverage ownership matrix before workflow demotion.

### Risk: path filter misses a sensitive change
Mitigation: sensitive shared files such as dependency manifests, workflow files, API inventories, security scripts, and SQL are included in appropriate canonical trigger scopes; mixed-scope changes can run multiple gates.

### Risk: one consolidated browser job loses parallel diagnostics
Mitigation: run Chromium and WebKit as named sequential steps with failure diagnostics and clear step-level output. The cost reduction is intentional.

### Risk: canonical gate becomes too large
Mitigation: consolidation is by responsibility, not into one universal job. Core, Backend/Security, and Frontend remain separate bounded gates.

### Risk: Actions exhaustion prevents validating CI-1 immediately
Mitigation: do not spend or simulate runner success. Finish static design/implementation verification first, then run the minimal real gate sequence when allowance is available.

## 16. Exit criteria

CI-1 is complete only when:
- canonical gate ownership is documented;
- closed Stage workflows no longer create automatic PR fan-out when covered elsewhere;
- permanent global gates no longer run on every intermediate `stage**` push;
- frontend browser setup is consolidated for canonical PR verification;
- security/backend/payment coverage remains mapped and fail-closed;
- final CI diff contains no unrelated application/runtime/schema changes;
- first available real runner verification is GREEN;
- measured CI usage is materially below the UI-11 baseline;
- a Stage report records changed workflows, verification, risks closed, remaining limitations, and the next Stage.
