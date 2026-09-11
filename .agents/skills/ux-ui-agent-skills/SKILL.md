---
name: ux-ui-agent-skills
description: DZ adapter for plugin87/ux-ui-agent-skills. Use for design review, accessibility, redesign, image-to-code analysis, performance, token discipline, UX writing, Figma parity, and design QA. Preserve approved DZ visual authority and Stage scope.
---

# DZ — UX/UI Agent Skills adapter

Upstream is pinned as a submodule at:

`.agents/vendor/ux-ui-agent-skills`

This repository is Claude-oriented, but its workflows, validators, design-system guidance, accessibility checks, and review methods are reusable from Codex. Treat upstream slash commands as workflow documents, not literal Codex commands.

## Initialization guard

If `.agents/vendor/ux-ui-agent-skills/README.md` is missing, initialize the pinned submodule:

```bash
git submodule update --init --recursive .agents/vendor/ux-ui-agent-skills
```

Never silently advance the submodule revision.

## DZ authority

1. Explicit user instructions, approved DZ references, frozen stages, existing specs, and current Stage scope override upstream recommendations.
2. Do not replace the established DZ palette, typography, radii, navigation, density, or Telegram-native language unless the Stage explicitly asks for redesign.
3. Prefer audit-first use: identify problems, explain evidence, then propose the smallest fix.
4. Do not migrate DZ to another framework or token system just because upstream supports one.
5. Treat iPhone Telegram WebView behavior, touch ergonomics, safe areas, dark/light parity, and reduced motion as first-class constraints.
6. Do not wire new GitHub CI on every commit. Run lightweight/local checks first; expensive visual/browser gates belong at meaningful Stage gates.
7. Do not overwrite existing design tokens or design-system files without explicit approval.

## Which upstream workflows to use

Read only the relevant upstream skill before acting:

- Redesign existing UI: `.agents/vendor/ux-ui-agent-skills/.claude/skills/redesign/SKILL.md`
- Design review: `.agents/vendor/ux-ui-agent-skills/.claude/skills/design-review/SKILL.md`
- Accessibility audit: `.agents/vendor/ux-ui-agent-skills/.claude/skills/a11y-audit/SKILL.md`
- Performance/motion cost: `.agents/vendor/ux-ui-agent-skills/.claude/skills/performance/SKILL.md`
- Image/screenshot to implementation guidance: `.agents/vendor/ux-ui-agent-skills/.claude/skills/image-to-code/SKILL.md`
- Figma parity: `.agents/vendor/ux-ui-agent-skills/.claude/skills/figma-integration/SKILL.md`
- UX writing: `.agents/vendor/ux-ui-agent-skills/.claude/skills/ux-writing/SKILL.md`
- Token discipline: `.agents/vendor/ux-ui-agent-skills/.claude/skills/design-tokens/SKILL.md`
- Design QA: `.agents/vendor/ux-ui-agent-skills/.claude/skills/design-qa/SKILL.md`

If a listed path changed upstream, inspect `.claude/skills/` and use the closest matching workflow; do not guess behavior from the name alone.

## DZ workflow integration

Use within:

`AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT`

During AUDIT, use review/a11y/performance workflows to identify evidence-backed issues. During DESIGN, synthesize recommendations against DZ's approved direction. During IMPLEMENT, make only the approved scoped changes. During VERIFY, validate real rendered behavior and WebKit-sensitive interactions where applicable.

## Provenance

Pinned revision and update rules are recorded in `UPSTREAM.md`.
