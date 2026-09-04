---
name: product-video-ai
description: Plan and implement provider-neutral AI product-video generation for DZ from seller-owned product photos or, in future stages, seller-owned source video. Use for Product Video AI architecture, provider adapters, async jobs, spend guards, generated-video ingestion, seller preview/approval, and optional downstream scroll-video presentation.
---

# Product Video AI

## Purpose

Use this skill for the future DZ feature that turns seller-owned product media into a generated product video through a replaceable external AI provider.

The seller-facing product is **Product Video AI**, not a specific provider. Runway is the first reference candidate only.

Do not use this skill to reconstruct 3D assets. Do not reintroduce TRELLIS or Meshy as the product architecture unless a future audited requirement explicitly changes the goal.

## Current boundary

As of the foundation Stage:

- current DZ V1 does not accept new seller product videos;
- `products.video_url` remains legacy compatibility only;
- no Product Video AI production endpoint exists;
- no provider credential is configured by this skill;
- no paid provider request is allowed by this skill;
- no schema/storage migration is implied.

Before any future implementation, audit current `main`, live Supabase, active seller-media policy, and provider documentation again.

## Product flow

The intended future flow is:

```text
seller-owned photos or approved source video
  -> DZ validation/entitlement/spend guard
  -> provider-neutral ProductVideoRequest
  -> provider adapter
  -> async provider task
  -> output fetch with strict limits
  -> DZ media inspection/ingestion
  -> seller preview
  -> explicit seller approval
  -> product attachment
```

Normal photo-based product editing must continue to work when AI generation is disabled, unavailable, rejected, canceled, or failed.

## Provider-neutral rule

Never let provider-specific model names, upload URIs, task states, prompt syntax, credit units, or secret keys become the seller-facing DZ contract.

Use `tooling/product-video-ai-provider-contract.json` as the design contract for normalized requests/results. Treat it as a foundation artifact, not a production schema.

A future provider adapter should conceptually implement:

```text
estimate(request)
submit(request)
get_status(provider_task_id)
get_result(provider_task_id)
cancel(provider_task_id)
```

Provider capability discovery must determine whether a requested source mode, duration, aspect ratio, or audio mode is supported.

## Source media

Only registered, seller-owned DZ media may be used as trusted input.

For `image_set`:

- resolve asset IDs server-side;
- confirm product/seller ownership;
- reuse existing image inspection/registration authority;
- prefer clean, representative product views;
- never accept arbitrary client URLs as trusted references.

For `source_video`:

- keep disabled until a dedicated future Stage re-enables and audits seller video ingestion;
- validate duration, container, codec, dimensions, bytes, ownership, and storage registration before provider submission.

## Paid-call safety

Before a provider submission can spend money, the server must confirm:

1. authenticated active seller;
2. feature entitlement;
3. product ownership;
4. valid registered source assets;
5. supported provider capability;
6. estimated cost;
7. per-seller quota;
8. project-level spend ceiling;
9. global kill switch is open;
10. idempotency key has not already created a paid provider task.

A network retry must not create duplicate paid generations.

## Async lifecycle

Normalize provider task states to:

```text
queued
running
succeeded
failed
canceled
```

After provider success, DZ owns additional states such as:

```text
ingesting
ready_for_review
approved
rejected
```

Do not attach a video to a product automatically when the provider says `succeeded`.

## Output ingestion

Treat provider output URLs as temporary and untrusted.

Before a result becomes DZ media:

- fetch through trusted backend code with timeout and byte limits;
- inspect MIME/container/codec/dimensions/duration;
- reject malformed or oversized output;
- transcode only through an audited media path if needed;
- store accepted bytes in DZ-owned storage;
- register the generated asset under the seller;
- retain provider task/asset identifiers for traceability without logging secrets.

Buyer playback must use DZ-owned media, not permanent hotlinks to provider output URLs.

## Product fidelity and review

AI video may alter logos, text, stitching, color, proportions, sole details, or accessories. Generated video is presentation media, not authoritative evidence of the product.

Original product photos and required color media remain authoritative.

The seller must preview and explicitly approve a generated result before attachment. Rejection must not alter the product listing.

## Runway reference

See `references/runway.md` for the first candidate provider. Re-verify the official API before implementation because models, recipe versions, prices, duration limits, and credit rules can change.

Do not hard-code current public pricing into permanent DZ business logic.

## Relationship to Scroll Video

A generated MP4 may later be consumed by the separate Scroll Video lab/presentation pipeline.

The dependency direction is one-way and optional:

```text
Product Video AI -> normal MP4 -> optional Scroll Video presentation
```

Product Video AI must work even when Scroll Video is absent.

## Verification before production work

Before any implementation Stage is declared ready, verify at minimum:

- no provider secret is present in frontend/browser bundles;
- provider adapter can be replaced without changing seller UX contracts;
- fake-provider tests cover submit/status/success/failure/cancel/idempotency;
- paid calls are impossible when the kill switch or spend guard is closed;
- source assets are seller-owned and registered;
- result media is inspected and re-owned by DZ before publication;
- seller approval is required;
- AI failure does not block ordinary product editing;
- mobile playback is verified on Chromium mobile and iPhone WebKit;
- actual provider cost and latency are observable;
- rollback disables new generation without damaging existing product media.
