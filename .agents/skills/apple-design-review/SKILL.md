---
name: apple-design-review
description: DZ adapter for Apple Design Skill. Use to review iPhone/Telegram WebView UI against Apple HIG concepts, accessibility, navigation, safe areas, dark mode, motion, app icons, onboarding, permissions, and Liquid Glass. Do not blindly convert the Telegram Mini App into a native iOS app.
---

# DZ — Apple Design Skill adapter

Upstream is pinned at:

`.agents/vendor/apple-design-skill`

Read the upstream skill before using this adapter:

`.agents/vendor/apple-design-skill/SKILL.md`

Use its HIG references as a review lens for DZ's iPhone experience, especially Telegram WebView behavior. The app remains a Telegram Mini App, so native iOS conventions should be translated, not copied mechanically.

## Initialization guard

If `.agents/vendor/apple-design-skill/SKILL.md` is missing, initialize the pinned submodule:

```bash
git submodule update --init --recursive .agents/vendor/apple-design-skill
```

Do not silently update the submodule revision.

## DZ authority

1. Explicit user instructions, approved DZ screenshots/references, frozen stages, and current Stage scope remain authoritative.
2. Telegram platform behavior and Telegram WebApp constraints take precedence where they differ from native iOS guidance.
3. Use Apple HIG to improve polish, accessibility, touch behavior, navigation clarity, safe-area handling, dark mode, motion, and icon quality.
4. Do not replace DZ navigation, palette, typography, or component language merely to mimic iOS.
5. Liquid Glass is optional and selective. Do not add blur/transparency where it harms contrast, performance, legibility, or Telegram WebView stability.
6. Respect reduced motion/transparency preferences where the web platform exposes them; do not claim native system behavior that CSS/WebView does not provide.
7. Treat any HIG-based finding as evidence for a proposed fix, not automatic permission to change a frozen screen.

## Useful upstream references

Start with the router:

`.agents/vendor/apple-design-skill/references/hig-lookup.md`

Then load only the relevant HIG file(s), for example:

- accessibility: `references/hig/accessibility.md`
- layout/safe areas: relevant layout/platform files from `references/hig/`
- tab bars/navigation: `references/hig/tab-bars.md`
- motion: `references/hig/motion.md`
- dark mode/color: relevant foundation files from `references/hig/`
- app icons: `references/hig/app-icons.md`
- Liquid Glass: `references/hig/liquid-glass.md`

If a path differs at the pinned revision, use `references/hig-lookup.md` to resolve it instead of guessing.

## DZ review format

For each meaningful finding, report:

- **What** — the concrete UI/interaction issue
- **Why** — the relevant Apple/HIG principle plus DZ/Telegram context
- **Fix** — the smallest change that preserves DZ authority
- **Risk** — WebView, accessibility, regression, or performance concern

Prioritize accessibility and interaction correctness before visual polish.

## Workflow integration

Use inside the DZ Stage flow:

`AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT`

This skill is most valuable during AUDIT, DESIGN review, and final iPhone/WebKit verification. It should not trigger expensive GitHub Actions by itself.

## Provenance

Pinned upstream revision is recorded in `UPSTREAM.md`.
