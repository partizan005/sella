# DZ Product Video AI Foundation — Design

Date: 2026-09-04
Branch: `tooling/product-video-ai-foundation`
Status: approved direction; tooling/design foundation only

## 1. Goal

Prepare DZ for a future seller-facing **Product Video AI** feature without re-enabling seller video uploads in V1, adding provider credentials, introducing billing spend, changing the live database, or coupling the product to one AI vendor.

The future seller experience is intentionally simple:

```text
Seller product editor
  -> "Создать видео с ИИ"
  -> choose product photos OR an existing short source video
  -> choose a restrained style/template
  -> DZ creates an asynchronous generation job
  -> provider renders a product video
  -> DZ validates and ingests the result into DZ-owned media storage
  -> seller previews and explicitly approves it
  -> approved MP4 may be attached to the product
```

The generation provider is replaceable. Runway is the first reference candidate because its current API exposes dedicated Product Ad and Product Swap recipes, but DZ must not hard-code its seller UX, domain model, or job semantics around Runway-specific request fields.

## 2. Non-goals for this foundation

This branch must not:

- call Runway or any other paid generation API;
- add a Runway SDK dependency;
- add API keys, environment variables, secrets, or billing configuration;
- create or alter Supabase tables, RLS, functions, storage buckets, or policies;
- reactivate seller video upload in the current V1 editor;
- change `products.video_url` semantics;
- modify buyer catalog/PDP rendering;
- change seller plan entitlements;
- create a production queue/worker;
- spend provider credits;
- make `scroll-video-website` a dependency of Product Video AI.

The output of this branch is an architectural contract and agent/tooling guidance only.

## 3. Current DZ constraints to preserve

The current V1 product-media contract remains authoritative:

```text
products.photo       -> one global product cover
products.photos[]    -> optional general gallery
products.color_media -> optional per-color galleries
products.video_url   -> legacy compatibility only; no new seller video uploads in V1
```

Existing seller media is server-owned, seller-scoped, registered and quota-limited. Product images already pass through backend validation and media registration. Product Video AI must reuse these ownership and validation boundaries rather than invent a parallel unsafe upload path.

The existing AI description architecture also establishes useful conventions:

- resolve the authenticated seller server-side;
- check feature entitlement server-side;
- use registered seller-owned media;
- cap provider request/response sizes;
- normalize provider failures to stable DZ error codes;
- keep provider access backend-only.

Product Video AI should follow the same principles while remaining an independent feature.

## 4. Product Video AI domain boundary

The future feature is divided into four responsibilities.

### 4.1 Seller UX

Seller UX owns:

- entering the Product Video AI flow;
- selecting source product media;
- selecting an approved style/template;
- showing estimated cost/credit use before submission when the feature is paid or quota-limited;
- job progress/status;
- previewing the generated result;
- explicit seller approval or rejection;
- attaching an approved result to the product only after all server checks pass.

The frontend never talks directly to an AI provider.

### 4.2 DZ Product Video service

The backend service owns:

- seller authentication and authorization;
- plan/feature entitlement;
- product ownership checks;
- source media validation;
- request normalization;
- idempotency;
- provider selection;
- spend/quota guard;
- asynchronous job lifecycle;
- provider failure normalization;
- output inspection/moderation;
- ingesting accepted output into DZ-owned storage;
- seller approval state;
- final attachment to product media.

### 4.3 Provider adapter

A provider adapter owns only provider-specific translation:

```text
DZ normalized request
  -> provider request
provider task/status/result
  -> DZ normalized response
```

The adapter must not decide seller entitlement, product ownership, publish state, or DZ quota policy.

### 4.4 Media delivery

Generated provider URLs are temporary external results, not durable product media.

A successful provider render must be downloaded/streamed by a trusted backend worker, inspected, and stored under DZ ownership before it can become a product asset. The buyer application should never rely on a provider-hosted generation URL as permanent product media.

## 5. Supported future source modes

The normalized contract supports two source modes.

### `image_set`

Input consists of one or more already-registered product images belonging to the seller/product.

Use cases:

- cinematic product ad from multiple photos;
- turntable-like product reveal;
- catalog-safe motion from a small set of product references.

The provider may support one image or multiple images. DZ should expose a single seller flow and let the provider capability layer decide which generation modes are currently available.

### `source_video`

Input consists of a seller-owned, validated short source video once DZ deliberately re-enables a video ingestion path in a future Stage.

Use cases:

- restyle/enhance a seller-recorded product clip;
- product replacement against an approved template/reference video;
- stabilize or improve a simple product reveal.

This source mode exists in the future contract but remains unavailable in current V1.

## 6. Normalized generation request

A future backend boundary should normalize provider-independent input conceptually as:

```text
ProductVideoRequest
- seller_id
- product_id
- source_type: image_set | source_video
- source_asset_ids[]
- style_id
- aspect_ratio
- duration_tier
- audio_mode
- locale
- idempotency_key
```

Provider model names, workflow versions, credit units, prompt syntax, and provider upload URIs must not appear in the seller-facing contract.

`style_id` maps to a DZ-controlled preset rather than unrestricted raw prompting by default. A later advanced mode may allow constrained creative direction, but the initial product feature should optimize for product fidelity and predictable spend.

## 7. Normalized asynchronous lifecycle

Generation is asynchronous. DZ owns a stable lifecycle independent of provider terminology:

```text
queued
running
succeeded
failed
canceled
```

A provider adapter may internally map provider-specific states into these values.

A successful job is not automatically publishable. After provider success, DZ still performs result ingestion and inspection. The seller must then preview and explicitly approve the result before attachment.

Recommended higher-level product state:

```text
provider succeeded
  -> ingesting
  -> ready_for_review
  -> approved | rejected
```

These post-provider states are DZ workflow states and should not be forced into the provider adapter contract.

## 8. Provider abstraction

The first provider implementation should satisfy a small interface conceptually equivalent to:

```text
submit(request) -> ProviderSubmission
get_status(provider_task_id) -> ProviderStatus
cancel(provider_task_id) -> ProviderStatus
get_result(provider_task_id) -> ProviderResult
estimate(request) -> ProviderEstimate
```

The interface must support capability discovery so DZ can disable unsupported combinations rather than sending doomed requests.

Example capabilities:

```text
image_to_video
multi_image_product_ad
reference_video_product_swap
source_video_transform
supported_aspect_ratios
min/max_duration
supports_audio
```

A provider implementation is selected by backend configuration/feature flag, not by frontend code.

## 9. Runway as the first reference provider

Runway is a reference integration target, not an architectural dependency.

As verified on 2026-09-04, Runway currently exposes:

- a Product Ad recipe that accepts one to ten product images and returns a generated ad video task;
- a Product Swap recipe that accepts a reference video, the original product image, and one to ten images of the replacement product;
- image-to-video models including Gen-4 Turbo and Gen-4.5;
- asynchronous task/status semantics;
- organization-scoped API credentials and prepaid API credits.

Provider pricing and model availability are volatile configuration, not DZ business constants. Any future implementation must query or centrally configure provider cost rules and present a conservative estimate before spending credits.

Provider secrets must live only in backend secret management. The frontend must never receive `RUNWAYML_API_SECRET` or any equivalent provider credential.

## 10. Cost and quota safety

No provider call may happen without a server-side spend guard.

The future guard should evaluate:

- seller feature entitlement;
- per-seller generation quota;
- product ownership;
- provider availability;
- requested duration/resolution/style;
- estimated provider cost;
- account/project daily spend ceiling;
- idempotency to prevent duplicate paid submissions.

A retry must never accidentally create a second paid generation when a provider task already exists for the same idempotency key.

The feature should support a global kill switch that disables new generation while leaving existing product media and completed job history readable.

## 11. Security and media safety

The future implementation must enforce:

1. Provider API keys are backend-only secrets.
2. Sellers can use only their own registered product media as source assets.
3. Arbitrary external URLs supplied by clients are not forwarded to providers as trusted media.
4. Outbound provider fetch/upload paths use allowlisted provider domains and bounded timeouts.
5. Provider result URLs are treated as untrusted external input.
6. Generated bytes are inspected before registration as DZ media.
7. MIME type, container/codec, dimensions, duration, and byte size are bounded.
8. Malformed or oversized responses fail closed.
9. Generated content must pass the applicable moderation/product-policy checks before seller approval.
10. Logs must not contain provider secrets or raw private media URLs when a stable asset/task identifier is sufficient.
11. Cancellation and timeouts are explicit states; hung provider work cannot block core product editing.
12. Failure of Product Video AI never prevents the seller from publishing/editing a normal photo-based product.

## 12. Product fidelity

For a marketplace, visual attractiveness is secondary to representing the actual product.

The future review flow should clearly warn the seller that AI-generated motion may alter:

- logos/text;
- stitching;
- colors;
- shape/proportions;
- sole/tread details;
- accessories or small hardware.

The seller must explicitly approve the generated preview. DZ should retain the original reference images as authoritative product evidence; generated video must never replace required product photos or color-specific media.

If a generation visibly changes the product, the seller can reject it without affecting the product listing.

## 13. Storage and product attachment

Provider output is never attached directly from a provider URL.

Future flow:

```text
provider output URL
  -> trusted DZ worker fetches with size/time limits
  -> video inspection/transcode if needed
  -> register as seller-owned generated product video
  -> seller review
  -> explicit attach
```

When the implementation Stage begins, reuse the existing media registration/storage patterns wherever possible. Do not introduce a second unrelated media authority merely because the bytes originated from AI.

The exact database representation for generated jobs/assets is intentionally not chosen in this foundation. It must be designed against the live schema at implementation time.

## 14. Relationship to Scroll Video

Product Video AI and Scroll Video solve different problems:

```text
Product Video AI -> creates/edits a product MP4
Scroll Video      -> optionally presents an existing MP4 as scroll-scrubbed motion
```

Product Video AI must produce a normal playable video asset that works without scroll effects.

A later experimental presentation Stage may feed an approved MP4 into the existing `scroll-video-website` lab pipeline. Scroll Video remains optional and must never be required for the seller's generated video to function.

## 15. Future seller UX

Initial future UX should stay deliberately small:

```text
Создать видео с ИИ

Источник
[Фото товара] [Видео товара - later]

Стиль
[Чистая студия]
[Плавный обзор]
[Рекламный ролик]

Формат
[Вертикальный 9:16]
[Квадрат 1:1]
[Горизонтальный 16:9]

~ estimated cost / quota
[Создать]
```

After submission:

```text
Создаём видео...
[progress/status]

Preview
[Использовать] [Создать заново] [Удалить]
```

Do not expose raw provider model names to sellers.

## 16. Observability

Before production enablement, instrument at least:

- submissions by provider/style/source mode;
- provider success/failure/cancel rate;
- end-to-end latency;
- estimated versus actual provider cost;
- duplicate/idempotency suppression;
- output ingestion failures;
- seller approval versus rejection rate;
- generated asset bytes and playback performance;
- kill-switch state changes.

Provider request payloads containing user media should not be copied wholesale into logs.

## 17. Rollout order

A safe future rollout is:

```text
1. provider-neutral adapter contract + fake provider tests
2. backend job/service boundary with no live provider spend
3. isolated admin/internal generation lab
4. real provider behind global kill switch and tiny spend cap
5. generated output inspection + DZ-owned storage ingestion
6. seller preview/approval
7. limited Pro/VIP beta
8. mobile buyer playback validation
9. optional Scroll Video presentation experiment
```

Every step should be independently reversible.

## 18. Foundation acceptance criteria

This design foundation is complete when:

- TRELLIS is no longer present in the DZ tooling diff;
- a provider-neutral Product Video AI contract is recorded;
- Runway is documented only as the first reference provider;
- no production/runtime file is modified;
- no database/schema/storage migration is introduced;
- no provider key or paid call is introduced;
- current V1 media semantics remain unchanged;
- Scroll Video remains an optional downstream presentation layer;
- the future implementation can swap providers without changing the seller-facing flow.
