---
name: ui-ux-pro-max
description: DZ adapter for UI UX Pro Max. Use for marketplace UI/UX design, redesign, review, accessibility, responsive behavior, typography, color, motion, interaction, and stack-specific implementation guidance. Preserve approved DZ design authority and existing Stage constraints.
---

# DZ — UI UX Pro Max adapter

This project vendors UI UX Pro Max as a pinned submodule at:

`.agents/vendor/ui-ux-pro-max`

The upstream skill lives at:

`.agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/SKILL.md`

Read the upstream `SKILL.md` before applying this skill. Use its searchable data and scripts as design intelligence, not as authority over DZ product decisions.

## DZ authority rules

1. Existing DZ specs, frozen stages, approved screenshots/references, and explicit user instructions win over upstream recommendations.
2. Do not regenerate or replace DZ's established design system, palette, typography, radii, navigation, or component language unless the current Stage explicitly asks for that.
3. Prefer targeted searches and audits over whole-product redesigns.
4. Do not introduce React, Next.js, Tailwind, GSAP, or another framework merely because upstream has guidance for it. Detect and preserve the current DZ stack.
5. Telegram Mini App and iPhone Telegram WebView constraints are first-class requirements.
6. Respect `prefers-reduced-motion`, touch targets, safe areas, light/dark contrast, loading states, and back/navigation behavior.
7. Never run upstream persistence with `--force` unless the user explicitly authorizes overwriting an existing design-system artifact.
8. Do not run heavy CI merely to validate this design skill. Use local/lightweight checks first; reserve GitHub Actions for meaningful gates.

## Initialization guard

If `.agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/SKILL.md` is missing, initialize the pinned submodule first:

```bash
git submodule update --init --recursive .agents/vendor/ui-ux-pro-max
```

Do not silently upgrade the submodule revision. Updates are a separate reviewed tooling change.

## Search tool

Use the upstream search engine through the vendored path:

```bash
python3 .agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/scripts/search.py "<query>" --domain <domain>
```

For DZ's current vanilla web stack, use product/UX/design searches first. Only use a stack search when the repo actually matches one of upstream's supported stacks.

Useful DZ examples:

```bash
python3 .agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/scripts/search.py "fashion ecommerce marketplace mobile" --domain product
python3 .agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/scripts/search.py "touch target bottom navigation mobile" --domain ux
python3 .agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/scripts/search.py "dark mode contrast product card" --domain ux
python3 .agents/vendor/ui-ux-pro-max/.claude/skills/ui-ux-pro-max/scripts/search.py "scroll motion reduced motion" --domain ux
```

## Workflow integration

Use this skill inside the DZ Stage workflow:

`AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT`

During AUDIT/DESIGN, use UI UX Pro Max to surface patterns, accessibility risks, motion guidance, and alternatives. During IMPLEMENT, follow the approved DZ design rather than blindly applying the highest-ranked upstream style. During VERIFY, check the actual rendered result on mobile/iPhone WebView where relevant.

## Provenance

Pinned upstream revision and source are recorded in `UPSTREAM.md` beside this file.
