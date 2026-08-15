# Stage 16.5.7 — Gemini Interactions Migration

## Root cause direction
- A newly created API key produced the same HTTP 400 class failure, excluding the old key as the primary cause.
- Current DZ `generateContent` payload matches Google's documented legacy multimodal shape.
- Google now recommends the Interactions API as the primary API for Gemini 3.6 and current multimodal workloads.

## Changed
- Migrated seller AI description generation from legacy `generateContent` to `POST /v1beta/interactions`.
- Preserved server-side Telegram auth, seller authority, Pro/VIP checks, rate limits, trusted media ownership and integrity verification.
- Uses explicit multimodal `text + image` input and low thinking.
- Parses Interactions `model_output` steps.
- Adds explicit `FAILED_PRECONDITION` mapping so billing/region failures are no longer hidden behind a generic provider error.
- Reads Google semantic error `status` before numeric HTTP-style `code`, so `FAILED_PRECONDITION` is actually detectable.

## Security
- Gemini API key remains backend-only and is sent via `x-goog-api-key`.
- Interaction storage is explicitly disabled (`store=false`).
- No frontend credentials, SQL, payment, catalog or inventory changes.

## Verification
- Python syntax.
- Stage 16.5.5 and 16.5.6 regressions.
- Dedicated Stage 16.5.7 provider adapter regression.
- Final live verification requires one authenticated Telegram seller request after Timeweb deploy.
