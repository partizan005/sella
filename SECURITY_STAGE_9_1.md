# NEVO Stage 9.1 — complete AI descriptions and buyer description block

- Gemini 2.5 Flash thinking is disabled for this short copywriting task.
- Output budget is increased and all non-thought text parts are joined.
- `finishReason=MAX_TOKENS` and visibly unfinished output are rejected.
- One automatic retry is performed before returning `AI_INCOMPLETE_RESPONSE`.
- The buyer product page now renders the saved description with `textContent` in an open-by-default accordion.
