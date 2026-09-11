# DZ motion runtime vendors

These dependencies are pinned locally for the future `DZ Launch + Adaptive Topbar` stage. They are intentionally **not referenced by `index.html` or current buyer runtime yet**, so this tooling change has no visual/runtime effect by itself.

## Anime.js

- Upstream: https://github.com/juliangarnier/anime
- Version: `4.5.0`
- Pinned commit: `2c9cf8ea00329f6768c7d7902252ed977d75ce42`
- License: MIT (`webapp/vendor/animejs/LICENSE.md`)
- Browser-ready bundle after submodule init: `webapp/vendor/animejs/dist/bundles/anime.umd.min.js`
- Intended DZ use: splash-to-home transition, topbar micro-motion, lightweight DOM/CSS/SVG animation.

## dotLottie Web

- Upstream: https://github.com/LottieFiles/dotlottie-web
- Package version at pin: `@lottiefiles/dotlottie-web@0.80.0`
- Pinned commit: `bb5abcf9ac43ef32e5a69d508b5a1b3660f61d9e`
- License: MIT (`webapp/vendor/dotlottie-web/LICENSE`)
- Core WASM source at pin: `webapp/vendor/dotlottie-web/packages/web/src/core/dotlottie-player.wasm`
- Core WASM size at pin: 1,238,072 bytes.
- Intended DZ use: optional branded `.lottie` launch animation only if its visual gain justifies the startup cost.

## Initialize

```bash
git submodule update --init --recursive webapp/vendor/animejs webapp/vendor/dotlottie-web
```

## Runtime guardrails

1. Do not load either library globally until the launch/topbar Stage explicitly wires it.
2. Never use a CDN at runtime for these pinned dependencies.
3. If dotLottie is used, configure its WASM URL to a DZ-local asset. Do not accept its default jsDelivr/unpkg fallback.
4. Measure first paint and launch duration on iPhone Telegram WebView before enabling dotLottie in production.
5. Respect `prefers-reduced-motion`; launch animation must have a static/near-instant fallback.
6. Keep the launch skippable/non-blocking if media initialization is slow or fails.
7. Approved DZ UI references and frozen Stage decisions remain design authority; these libraries are implementation tools, not a redesign mandate.

## Update policy

Do not advance either submodule pointer automatically. Upgrades require a small reviewed tooling change with version/license/performance verification.
