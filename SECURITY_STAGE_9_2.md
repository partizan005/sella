# NEVO Stage 9.2 — cover-only Gemini analysis

- Gemini analyzes exactly one image: the first photo in the visible product-photo order.
- The same first photo is persisted as `photo` and remains the buyer-facing cover.
- Adding a new image while editing no longer silently changes the AI source.
- Reordering photos changes both the saved cover and the image used by Gemini.
- The active source is marked in the admin UI as `Обложка · AI`.
