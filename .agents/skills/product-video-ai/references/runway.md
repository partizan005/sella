# Runway reference provider

Verified: 2026-09-04
Role: first Product Video AI candidate only; not a DZ architectural dependency.

## Current public capabilities

Official Runway developer documentation currently exposes dedicated Recipes relevant to DZ product video:

- **Product Ad** — accepts one to ten product images, optional style references/product information/creative direction, and returns an asynchronous generated product-ad video task.
- **Product Swap** — accepts a reference video, an image of the original product, and one to ten reference images of the replacement product; it aims to preserve the reference video's motion, framing, lighting, and scene.
- General image-to-video models are also exposed through the API.

The official Product Ad documentation currently recommends multiple clean product angles for better identity consistency.

## Current setup facts

As verified from official Runway developer setup documentation on 2026-09-04:

- API usage is organization-scoped.
- API keys are created in the developer portal.
- the key is shown only once and should be stored securely;
- production keys should be loaded from secret management/environment configuration, never hard-coded;
- API credits are prepaid;
- the current minimum initial credit purchase is USD 10;
- the current published conversion is USD 0.01 per credit.

These values are **reference facts, not DZ business constants**. Re-check before any implementation or pricing decision.

## Current model examples

As verified on 2026-09-04:

- **Gen-4 Turbo image-to-video** currently lists 5 credits per second of generated video, with a 10-credit minimum.
- **Gen-4.5 image-to-video** currently lists 12 credits per second, with a 2-second minimum.

Do not encode these rates into seller entitlements or persistent database logic. A future provider adapter/cost policy must keep pricing centrally configurable and conservative.

## Product Ad current public contract

At verification time, Product Ad supports:

- `productImages`: 1..10 images;
- optional style images;
- optional product information and user concept;
- multiple output aspect ratios including portrait, landscape, and square;
- output duration from 4 to 15 seconds;
- optional audio;
- asynchronous task completion.

The public recipe version currently documents `2026-07` as the current public version. Pin provider workflow versions in the adapter rather than using `unsafe-latest` in production unless a deliberate migration is being tested.

## Product Swap current public contract

At verification time, Product Swap supports:

- a reference video between 1.8 and 15 seconds;
- one original-product reference image;
- 1..10 replacement-product images;
- optional `front`, `side`, or `back` view labels;
- output duration from 4 to 15 seconds;
- 720p or 1080p output;
- optional audio;
- asynchronous task completion.

This recipe is especially relevant if DZ later maintains a small set of approved product-video templates and swaps a seller's product into a like-for-like reference scene.

## DZ integration constraints

Any future Runway adapter must:

1. live only in the backend;
2. read `RUNWAYML_API_SECRET` (or future equivalent) from secret management;
3. convert DZ-owned asset references to short-lived provider-consumable inputs server-side;
4. never accept arbitrary client URLs as provider input authority;
5. use an idempotency/spend guard before paid task creation;
6. map Runway task states/errors into stable DZ states/codes;
7. fetch generated outputs with strict byte/time limits;
8. inspect and ingest accepted output into DZ-owned storage;
9. require seller preview/approval before product attachment;
10. remain replaceable by another provider adapter.

## Official sources to re-check before implementation

- Runway API Reference: `https://docs.dev.runwayml.com/api/`
- API setup: `https://docs.dev.runwayml.com/guides/setup/`
- Product Ad recipe: `https://docs.dev.runwayml.com/recipes/product-ad/`
- Product Swap recipe: `https://docs.dev.runwayml.com/recipes/product-swap/`
- Image-to-video model explorer: `https://dev.runwayml.com/endpoints/image_to_video`
