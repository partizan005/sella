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
9. Expose one stable required status check for branch protection instead of relying on conditionally absent path-filtered required checks.

## 3. Non-goals

- Do not weaken server authorization, Supabase/RLS protections, payment authority checks, or security regression coverage.
- Do not delete closed Stage tests or historical regression evidence.
- Do not change application runtime behavior, database schema, SQL, Supabase policies, Vercel runtime code, or payment logic as part of CI-1.
- Do not merge UI-12 as part of CI-1.
- Do not require paid GitHub Actions usage as the solution.
- Do not replace GitHub Actions with an external CI provider in this Stage.

## 4. Canonical CI architecture

CI-1 introduces **one stable automatic workflow/job** for pull requests to `main`, tentatively named `DZ CI Required`. Inside that one job are three logical phases: Core, Backend/Security, and Frontend Cross-Browser.

The single-job design is intentional:
- GitHub rounds each job up to a whole billed minute;
- one stable required check avoids branch-protection problems caused by path-filtered workflows that may not create a required status at all;
- backend and frontend work can still be skipped internally when the PR does not touch their scope;
- step-level names preserve diagnostics without paying the rounding cost of many jobs.

The workflow itself triggers for pull requests to `main` that touch application, test, workflow, dependency, SQL, security, or tooling paths. Documentation-only changes that cannot affect runtime or CI may remain outside the automatic gate.

### 4.1 Scope detection

After checkout, the required job determines the changed files against the PR base and exports at least two booleans:
- `DZ_CI_BACKEND_REQUIRED`;
- `DZ_CI_FRONTEND_REQUIRED`.

Scope detection is deterministic repository logic, not a frontend decision.

Backend scope includes relevant areas such as:
- `bot/**`;
- `tests/backend/**`;
- `openapi/**`;
- API/security inventories under `tooling/**`;
- `requirements*.txt`;
- payment/reconciliation/security scripts;
- `sql/**`;
- workflow/config files that alter backend/security verification.

Frontend scope includes relevant areas such as:
- `webapp/**`;
- `tests/e2e/**`;
- Playwright configuration;
- `package.json` / `package-lock.json`;
- frontend regression scripts;
- workflow/config files that alter frontend verification.

Sensitive shared files may intentionally set both booleans true.

### 4.2 Core phase — always runs inside the required job

Purpose: fast repository integrity checks useful for every applicable code PR.

Contents:
- checkout and changed-file detection;
- Python syntax for canonical Python sources touched by the existing regression suite;
- JavaScript syntax for canonical frontend sources;
- `git diff --check`;
- dependency-lock/security source contracts;
- permanent lightweight security regression scripts;
- deterministic script-level regressions that do not require dependency-heavy test environments or browsers.

Core failure stops the required gate.

### 4.3 Backend / Security phase — conditional steps in the same job

Purpose: run dependency-heavy backend, payment, API, database-contract, and security tests only when backend/security scope is touched.

When `DZ_CI_BACKEND_REQUIRED=true`, the job conditionally:
- sets up the required Python environment;
- installs the canonical backend contract dependencies once;
- runs the consolidated backend/security/payment/API/Supabase contract set appropriate for permanent PR protection.

The implementation must consolidate, rather than duplicate, the current focused backend suites from FastAPI cutover, product media, payment candidate, Supabase hardening, seller authority, and related permanent security regressions.

If genuinely incompatible dependency sets are discovered, the design must be revisited before splitting into another job. The default is one required job because Actions allowance is the binding constraint.

### 4.4 Frontend Cross-Browser phase — conditional steps in the same job

Purpose: verify buyer/seller frontend behavior using the canonical mobile browser engines without reinstalling browsers in many separate Stage workflows.

When `DZ_CI_FRONTEND_REQUIRED=true`, the same required job conditionally:
1. sets up Node once;
2. runs `npm ci` once;
3. installs Chromium and WebKit together once;
4. runs the selected canonical Chromium suite;
5. runs the selected canonical iPhone WebKit suite;
6. uploads browser diagnostics only on failure.

The canonical suite must include currently relied-upon buyer/seller journeys plus durable interaction contracts that protect known WebKit-sensitive behavior. Closed Stage tests remain available but are not all required to run on every frontend PR when their behavior is already covered by the canonical suite.

Chromium and WebKit run as named sequential steps in the same job. Parallel browser jobs are not the default because the current constraint is Actions allowance, not wall-clock latency.

## 5. Closed Stage workflow policy

Existing `stage-*` and `stage-ui*` workflows remain in the repository as historical/manual regression gates unless there is a separate cleanup Stage later.

For workflows belonging to completed Stages:
- remove automatic `pull_request` execution to `main` when equivalent coverage is represented in `DZ CI Required`;
- remove broad automatic push behavior after the Stage is closed;
- retain `workflow_dispatch` where manual proof is useful;
- retain narrow branch push behavior only for an actively open Stage that still needs TDD/diagnostic iterations;
- do not reactivate a closed Stage automatically unless a regression is demonstrated.

This preserves traceability without paying for historical Stage isolation on every future PR.

## 6. Active Stage policy

An active feature Stage may temporarily own one focused workflow for TDD evidence.

Rules:
- source/static checks may run automatically on the active branch if they are cheap and explicitly justified;
- browser jobs should not run on every intermediate commit by default;
- browser proof should be triggered only on the final Stage verification commit, PR, or an explicit manual dispatch/marker agreed for that Stage;
- after the Stage merges, its focused workflow is demoted to historical/manual status and durable coverage is absorbed into `DZ CI Required` where appropriate.

This prevents Stage workflows from accumulating permanently as automatic PR gates.

## 7. Trigger model

### Intermediate development commit

Expected GitHub Actions cost: zero by default, except an intentionally enabled cheap active-Stage source contract.

Verification happens locally/read-only where possible before push.

### Final Stage branch verification

Run the focused Stage proof once when needed to prove TDD/browser behavior. Avoid repeated full browser runs for whitespace, docs, helper cleanup, or metadata-only commits.

### Pull request to `main`

Automatic required set is one stable status:
- `DZ CI Required`.

Inside that job:
- Core always runs for applicable code/CI changes;
- Backend/Security steps run only when backend/security/payment/schema scope changed;
- Frontend Cross-Browser steps run only when frontend/browser scope changed.

A mixed frontend/backend PR legitimately runs all three logical phases sequentially in the same required job.

Vercel Preview remains independent for frontend deploy preview and is not duplicated inside GitHub Actions.

### Merge / production

Do not automatically rerun the entire historical matrix. Production verification should use deployment health/smoke checks appropriate to the changed scope.

## 8. Coverage preservation

Before any old automatic workflow is demoted, its unique assertions must be mapped to one of:

1. Core phase coverage;
2. Backend / Security phase coverage;
3. Frontend Cross-Browser phase coverage;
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

Closed frontend Stage workflows whose paths overlap common frontend files and cause repeated Playwright installs are also candidates for demotion to manual/historical status after their unique contracts are mapped into the Frontend Cross-Browser phase.

## 10. Billing budget target

Current observed example:
- UI-11 fully green PR head: about 27 raw runner minutes;
- approximately 43 billed minutes after per-job rounding.

CI-1 target for a typical frontend-only PR:
- approximately 5–10 billed Actions minutes.

Target reduction:
- roughly 70–85% versus the observed UI-11 PR pattern.

Because the canonical PR verification is one job, billed-minute overhead should track elapsed job time much more closely than the current many-job architecture.

This remains a design target, not a guaranteed number. The first successful post-reset CI-1 PR must measure actual billed/runtime behavior and update the Stage report with observed cost.

## 11. Branch protection

Current `main` is not protected and has no required status checks.

After CI-1 has run successfully and its status name is stable, the intended required branch-protection check is only:
- `DZ CI Required`.

Backend and frontend are conditional **steps inside that required job**, not separately required path-filtered status checks. Therefore a backend-only or frontend-only PR still produces the same stable required status.

Branch-protection changes themselves should only be applied after the new gate has run successfully. If the connected GitHub permissions cannot modify protection, this becomes a manual follow-up, not a reason to weaken CI.

## 12. Failure behavior

- Any applicable Core, Backend/Security, or Frontend phase failure fails `DZ CI Required` and blocks merge once branch protection is enabled.
- Browser failures preserve diagnostics only on failure.
- An internally skipped Backend or Frontend phase due to unrelated paths is expected and does not weaken the required status because Core and scope detection still executed.
- CI service/billing failure must be distinguished from test failure before changing product code.
- Do not add frontend workarounds to hide backend/database test failures.

## 13. Implementation sequence

1. Read-only inventory of every current workflow and unique contract.
2. Create a coverage ownership matrix: old workflow/test -> Core, Backend/Security, Frontend, or manual historical owner.
3. Add the single canonical `DZ CI Required` workflow/job with deterministic scope detection.
4. Consolidate Core checks into that job.
5. Consolidate Backend / Security conditional steps and dependency installation.
6. Consolidate Frontend Cross-Browser conditional steps with one shared Chromium/WebKit install.
7. Demote covered closed Stage workflows from automatic PR execution to manual/historical mode.
8. Remove broad `stage**` push execution from permanent global gates.
9. Validate workflow YAML/static structure without consuming GitHub Actions where possible.
10. After Actions allowance becomes available, execute a deliberately minimal verification sequence rather than triggering the full old matrix.
11. Measure actual job count, elapsed runtime, and billed-minute approximation.
12. Only after successful CI-1 verification, consider configuring `DZ CI Required` as the stable required check on `main`.
13. Resume UI-12 integration with the new bounded PR gate model.

## 14. Verification plan

Before GitHub-hosted runners are available:
- inspect final workflow diffs;
- validate YAML parsing locally/tool-assisted where possible;
- test changed-file scope classification against representative frontend-only, backend-only, mixed, workflow-only, and SQL changes without GitHub-hosted runners;
- verify every demoted workflow has an explicit coverage owner;
- verify no application, SQL, RLS, payment, or runtime source changes are mixed into CI-1.

After Actions allowance is available:
- run `DZ CI Required` once on the CI-1 PR;
- confirm scope detection chooses only the expected logical phases;
- confirm old closed Stage workflows do not automatically fan out;
- confirm Chromium and WebKit are installed only once in the canonical job;
- confirm browser diagnostics remain failure-only;
- confirm Vercel behavior is unchanged;
- compare elapsed job time and billed-minute approximation against the UI-11 baseline;
- perform a regression check on CI configuration itself.

## 15. Security and regression risks

### Risk: hidden coverage loss
Mitigation: mandatory coverage ownership matrix before workflow demotion.

### Risk: path/scope detection misses a sensitive change
Mitigation: sensitive shared files such as dependency manifests, workflow files, API inventories, security scripts, and SQL explicitly classify into the appropriate logical phases; mixed-scope changes can enable both Backend and Frontend phases. Scope classification itself receives deterministic tests.

### Risk: a required path-filtered workflow never creates its status
Mitigation: use one stable `DZ CI Required` status and perform relevance detection inside the running job instead of making Backend/Frontend separate required workflows.

### Risk: one consolidated browser job loses parallel diagnostics
Mitigation: run Chromium and WebKit as named sequential steps with failure diagnostics and clear step-level output. The cost reduction is intentional.

### Risk: canonical job becomes too large
Mitigation: consolidation is logical, not unstructured. Core, Backend/Security, and Frontend remain explicit phases with conditional setup. If a future phase becomes materially incompatible, redesign before splitting jobs.

### Risk: Actions exhaustion prevents validating CI-1 immediately
Mitigation: do not spend or simulate runner success. Finish static design/implementation verification first, then run the minimal real gate sequence when allowance is available.

## 16. Exit criteria

CI-1 is complete only when:
- canonical coverage ownership is documented;
- one stable `DZ CI Required` PR status exists;
- closed Stage workflows no longer create automatic PR fan-out when covered elsewhere;
- permanent global gates no longer run on every intermediate `stage**` push;
- frontend browser setup is consolidated to one install per canonical PR verification;
- security/backend/payment coverage remains mapped and fail-closed;
- final CI diff contains no unrelated application/runtime/schema changes;
- first available real runner verification is GREEN;
- measured CI usage is materially below the UI-11 baseline;
- a Stage report records changed workflows, verification, risks closed, remaining limitations, and the next Stage.
