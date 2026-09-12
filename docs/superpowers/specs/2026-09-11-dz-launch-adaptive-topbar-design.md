# DZ Launch + Adaptive Topbar Design

**Approved:** 2026-09-11

## Scope

Improve only the marketplace launch experience and the existing Home topbar. Do not redesign Home content, navigation, backend, Supabase, payments, or Control Plane.

## Launch

- Use CSS-only visual motion with a small vanilla JavaScript lifecycle controller already on the critical path.
- Do not load Anime.js, dotLottie, WASM, a CDN, fonts, images, or any other launch dependency.
- Render an immediate full-viewport solid DZ blue surface (`#2AABEE`) with one centered white `DZ` wordmark.
- Remove the tile, gradient, glow, subtitle, fake progress, and continuous animation.
- Normal first-session choreography: mark resolves with opacity and `scale(.96)` for about 320 ms, rests through 660 ms, and completes a 300 ms overlay fade at about 960 ms total.
- Home and its skeletons initialize underneath. Do not transform the application root.
- Play the full choreography once per WebView session. Same-session reload uses only a short flash guard; internal navigation never replays it.
- Same-session and reduced-motion paths begin from the critical head lifecycle without waiting for Telegram, session, catalog, or bottom-of-page scripts, and complete in at most 180 ms.
- Reduced motion uses a static wordmark and opacity-only exit.
- Fail open independently within 1600 ms. Never wait for catalog or remote media. Storage and runtime failures must reveal Home.

## Adaptive Home topbar

- Keep the existing DZ identity and notification action.
- Keep the topbar visible; do not implement direction-based hiding.
- Rest state at the top is transparent and visually integrated with Home.
- Enter compact state at `scrollY >= 28`; leave it at `scrollY <= 8`. The gap is deliberate hysteresis.
- Keep a stable 52 px outer geometry; animate only opacity, transform, and background color.
- Compact state hides the caption, retains DZ, adds an almost opaque semantic surface and a hairline separator, and keeps the notification target usable.
- Use no blur in this stage.
- Use one passive scroll listener and at most one requestAnimationFrame per frame. Cache DOM references and avoid layout reads.
- Make the notification target at least 44 by 44 CSS pixels.
- Apply state only while Home is visible and recompute when Home becomes active again.

## Theme and platform

- The launch blue and white mark are identical in light and dark appearance.
- Topbar surfaces and separators use current semantic Telegram/DZ tokens.
- Synchronize the resolved initial theme once before launch reveal without overriding an explicit saved mode.
- Respect safe areas, dynamic Telegram viewport changes, WebKit sticky behavior, keyboard focus, and reduced motion.

## Performance constraints

- Zero new runtime dependencies and zero new requests.
- Added critical code target: at most 6 KB raw and 2 KB gzip.
- No continuous animation after launch.
- No launch/topbar attributable CLS.
- Scroll handler target: under 1 ms and at most one rAF per frame.
- Normal launch totals about 960 ms (`660 ms` hold plus `300 ms` fade); hard fail-open is absolute at 1600 ms; repeat/reduced launch totals at most 180 ms.
