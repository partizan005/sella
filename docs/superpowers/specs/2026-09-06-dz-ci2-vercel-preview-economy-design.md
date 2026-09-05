# DZ CI-2 — Vercel Preview Economy

## Status

AUDIT complete. DESIGN complete. IMPLEMENT complete on isolated branch. VERIFY complete for docs-only skip behavior. Integration into `main` is not attempted in this Stage while GitHub Actions quota is exhausted.

## Audit evidence

- Vercel project `sella` is Git-linked to `partizan005/sella`, framework preset is `null`, Node is 24.x.
- Production `/` serves the current DZ application whose opening source matches `webapp/index.html`.
- Repository root has no `index.html`.
- `webapp/vercel.json` and `.vercelignore` did not exist before CI-2.
- Root-level `vercel.json` exists, but production response headers do not reflect its cache header rules. Combined with the served `webapp/index.html`, this strongly indicates the configured Vercel Root Directory is `webapp`. The connector does not expose `rootDirectory` directly, so this is a high-confidence inference rather than a directly returned project field.
- During the CI-1 design/implementation window, Vercel created 38 Preview deployments for CI/docs-only commits. All were `target=null`; production remained on `main` commit `c230f4bea5a262598add4ce44def109482587060`.
- A representative CI-only Preview cloned the repository and completed `vercel build` in about two seconds. Cost per build is small, but deployment fan-out is unnecessary and creates operational noise.

## Goal

Do not create a real frontend build when the changes since the previous successful Vercel deployment do not affect the deployable DZ frontend.

## Safety requirements

1. Never disable Git Integration globally.
2. Never skip a build when Vercel cannot identify the previous successful deployment SHA.
3. Compare against `VERCEL_GIT_PREVIOUS_SHA`, not only `HEAD^`, so multi-commit pushes cannot hide an earlier frontend change.
4. Any change under `webapp/**` must build.
5. Changes to repository-level `vercel.json` or `.vercelignore` must build because they can affect deployment behavior if project settings change.
6. Non-deploying CI, tests, backend, SQL and docs changes may skip the frontend build.
7. The ignore rule must be independent of GitHub Actions quota.

## Design

Add `webapp/vercel.json` in the inferred Vercel project root with an `ignoreCommand`.

Relevant path set:

- `webapp/**`
- `/vercel.json`
- `/.vercelignore`

Decision logic:

- if `VERCEL_GIT_PREVIOUS_SHA` is missing: exit 1 → build;
- if `git diff PREVIOUS_SHA..HEAD` shows a relevant path change: exit 1 → build;
- if no relevant path changed: exit 0 → ignore build;
- if `git diff` itself errors: normalize to exit 1 → build.

The pathspec uses Git's `:(top)` anchor so the policy is stable even if Vercel executes the command from the configured `webapp` root directory.

## Verification result

1. Implementation commit `5cace5e0fe0d939bbfc76a629b5657c3cd1353c3` added `webapp/vercel.json` and created a normal Preview deployment `dpl_ARrHC2efzXS8DmPaf1JTWLj4zba2`, which reached `READY`. This proves the config file is deployment-visible.
2. Documentation-only verification commit `cc04d7d20e75e4010139daa367fc8acfe375d45a` created deployment record `dpl_V7knxjT2S4QnCvZqoVtJSVWLw6mJ` with state `CANCELED`.
3. The canceled deployment build log explicitly reports: `The deployment was canceled because the Ignored Build Step command returned exit code 0.` This proves the skip was caused by CI-2 policy, not queue cancellation or unrelated failure.
4. No product runtime, backend, SQL, Supabase or payment logic was changed.
5. Production remained on `main` and was not promoted from the CI-2 branch.
6. A dedicated artificial frontend-change probe was intentionally not added; the next natural `webapp/**` Stage (UI-12 integration) will provide the first post-CI-2 proof that a real frontend change continues to build.

## Regression risks

- False skip of frontend changes: mitigated by `VERCEL_GIT_PREVIOUS_SHA..HEAD`, top-anchored `webapp` pathspec and fail-open behavior.
- Root-directory ambiguity: mitigated by production-source comparison and top-anchored Git pathspec. The first CI-2 deployment recognized `webapp/vercel.json`, which materially strengthens the Root Directory inference.
- Backend deployment coupling: none observed; Vercel currently serves the static frontend while backend runtime is separate.
- Missing frontend-build proof after policy activation: explicitly deferred to the next natural `webapp/**` Stage to avoid generating an otherwise useless Preview solely for testing.

## Expected final scope

- `webapp/vercel.json`
- this CI-2 design/audit/verification document

No `webapp` runtime source, `bot/**`, `sql/**`, Supabase, payment logic, GitHub Actions workflow or production domain setting changes.
