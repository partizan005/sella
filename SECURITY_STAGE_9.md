# NEVO Security Audit — Stage 9

Stage 9 hardens media uploads and the Gemini product-description flow.

## Upload boundary

- The browser checks the exact processed MIME type and byte limit immediately before upload.
- The backend accepts exactly one multipart file part.
- The multipart-declared MIME type must match the selected media kind.
- The backend validates file bytes, not the filename:
  - product photo: JPEG, exactly 900×1200, max 3 MB;
  - shop logo: PNG, exactly 800×800, max 4 MB;
  - product video: MP4 container, verified duration, max 25 MB and 30 seconds.
- Storage object names and extensions remain server-generated.
- Every accepted upload is registered with SHA-256, byte size, dimensions or duration.

## Gemini boundary

- AI accepts only an active `product_image` from the seller-owned `media_assets` registry.
- Legacy or external image URLs are not fetched. The seller must re-upload the photo through the admin panel.
- The image request follows no redirects and disables transparent HTTP decompression.
- Response MIME, byte size, JPEG dimensions and SHA-256 must match the registry before base64 encoding.
- Request JSON, image download and provider JSON response are independently size-bounded.
- Gemini redirects and non-JSON responses are rejected.
- Product name and brand fields are stripped of control characters and length-limited.

## Deployment order

1. Apply `sql/20260727_stage9_verified_media_fingerprints.sql` in Supabase.
2. Run `python scripts/security_regression_check.py`.
3. Compile `bot/api.py` and `bot/bot.py`.
4. Commit and deploy API `3C.17.0`.
5. Upload a new product photo and verify AI description generation.

Existing media rows remain valid for storefront use. Rows without a Stage 9 fingerprint are intentionally not accepted by Gemini until the photo is uploaded again.
