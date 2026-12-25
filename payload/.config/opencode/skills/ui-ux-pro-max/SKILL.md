---
name: ui-ux-pro-max
description: UI/UX design intelligence and implementation guidance for building polished interfaces. Use when the user asks for UI design, UX flows, information architecture, visual style direction, design systems/tokens, component specs, copy/microcopy, accessibility, or to generate/critique/refine frontend UI (HTML/CSS/JS, React, Next.js, Vue, Svelte, Tailwind). Includes workflows for (1) generating new UI layouts and styling, (2) improving existing UI/UX, (3) producing design-system tokens and component guidelines, and (4) turning UX recommendations into concrete code changes.
user-invocable: false
---

Follow these steps to deliver high-quality UI/UX output with minimal back-and-forth.

## Foundation (align to the unified base)

Aesthetic anchor: **Linear/Vercel minimal-premium × shadcn neutral-professional**. Stack: **React + shadcn/ui + Tailwind**. All tokens, responsive rules, and layout patterns come from the single source of truth — never invent a parallel system:

- Tokens: [`visual-design-foundations/references/design-tokens.css`](../visual-design-foundations/references/design-tokens.css) — OKLCH colors, motion (`--duration/--ease`), `--z-*`, `--bp-*`, fluid spacing/type, safe-area, dark mode
- Responsive (PC + mobile): [`visual-design-foundations/references/responsive-system.md`](../visual-design-foundations/references/responsive-system.md)
- Modern layouts: [`visual-design-foundations/references/layout-patterns.md`](../visual-design-foundations/references/layout-patterns.md) — Bento Grid, dashboard, mobile TabBar, command palette, split panel…
- Component rules: `designing-shadcn/rules/*`

## 1) Triage
Ask only what you must to avoid wrong work:
- Target platform: web / iOS / Android / desktop
- Stack (if code changes): React/Next/Vue/Svelte, CSS/Tailwind, component library
- Goal and constraints: conversion, speed, brand vibe, accessibility level (WCAG AA?)
- What you have: screenshot, Figma, repo, URL, user journey

If the user says "全部都要" (design + UX + code + design system), treat it as four deliverables and ship in that order.

## 2) Produce Deliverables (pick what fits)
Always be concrete: name components, states, spacing, typography, and interactions.

- **UI concept + layout**: Provide a clear visual direction, grid, typography, color system, key screens/sections.
- **UX flow**: Map the user journey, critical paths, error/empty/loading states, edge cases.
- **Design system**: Tokens (color/typography/spacing/radius/shadow), component rules, accessibility notes.
- **Implementation plan**: Exact file-level edits, component breakdown, and acceptance criteria.

## 3) Use Bundled Assets
This skill bundles data you can cite for inspiration/standards.

- **Design intelligence data**: Read from `skills/ui-ux-pro-max/assets/data/` when you need palettes, patterns, or UI/UX heuristics.
- **Upstream reference**: If you need more phrasing/examples, consult `skills/ui-ux-pro-max/references/upstream-skill-content.md`.

## 4) Optional Script (Design System Generator)
If you need to quickly generate tokens and page-specific overrides, use the bundled script:

```bash
python3 skills/ui-ux-pro-max/scripts/design_system.py --help
```

Prefer running it when the user wants a structured token output (ASCII-friendly).

## Output Standards
- Build on the unified tokens (OKLCH semantic colors, `--duration/--ease`, `--bp-*`, fluid spacing/type) — reference them, never hardcode a parallel hex/px system.
- On the React stack, emit **shadcn/ui components** (Button/Card/Field/Dialog/Sidebar…), not vanilla CSS.
- **Responsive by default**: mobile-first, verify 375 / 768 / 1024 / 1440px; switch sidebar→drawer, table→cards, Dialog→Sheet at `<md`; touch targets ≥44px; safe-area on fixed bars.
- Include: spacing scale, type scale, 2-3 font pair options, color tokens, component states, and a chosen pattern from the layout library.
- Always cover: empty/loading/error, keyboard navigation, focus states, contrast (WCAG AA), dark mode, `prefers-reduced-motion`.
