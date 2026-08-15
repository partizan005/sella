# Stage 16.5.8 — Gemini 3.6 Thinking-Level Compatibility

## Root cause
- Live seller test reached Gemini Interactions and returned HTTP 400 / invalid request.
- API key rotation did not change the failure, excluding the old key as the primary cause.
- The production payload used `thinking_level: "low"` with `gemini-3.6-flash`.
- Current Google Gemini 3.6 migration guidance requires `thinking_level` to be `medium` or `high`; the model default is `medium`.

## Changed
- Bumped backend API version to `3C.20.7`.
- Changed Gemini Interactions generation config from `thinking_level: "low"` to `thinking_level: "medium"`.
- Kept `gemini-3.6-flash`, multimodal text + image input, `max_output_tokens`, `store=false`, and backend-only API-key auth unchanged.
- Evolved Stage 16.5.5–16.5.7 regression contracts and added a dedicated Stage 16.5.8 regression.

## Security / regression scope
- No frontend changes.
- No SQL or Supabase schema changes.
- No payment, inventory, seller-authority, trusted-media or Telegram-auth changes.
- No API key exposure or provider call moved to frontend.

## Verification plan
- Python syntax and dedicated Stage 16.5.8 regression.
- Full NEVO Regression Gate through all prior Stage 16 checks.
- PR diff review, squash merge, main Gate.
- Final live verification from authenticated Telegram seller after Timeweb autodeploy.
