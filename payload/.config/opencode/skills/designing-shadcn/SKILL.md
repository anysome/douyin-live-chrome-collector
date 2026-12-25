---
name: designing-shadcn
description: Manages shadcn components and projects — adding, searching, fixing, debugging, styling, and composing UI. Provides project context, component docs, and usage examples. Applies when working with shadcn/ui, component registries, presets, --preset codes, or any project with a components.json file. Also triggers for "shadcn init", "create an app with --preset", or "switch to --preset".
user-invocable: false
allowed-tools: Bash, Read, Glob
---

# shadcn/ui

A framework for building ui, components and design systems. Components are added as source code to the user's project via the CLI.

> **IMPORTANT:** Run all CLI commands using the project's package runner: `npx shadcn@latest`, `pnpm dlx shadcn@latest`, or `bunx --bun shadcn@latest` — based on the project's `packageManager`. Examples below use `npx shadcn@latest` but substitute the correct runner for the project.

## Domain Positioning

- In this repo, `shadcn` now lives under `skills/domains/frontend-design/`
- For console/admin/internal tool work, pair this skill with [../designing-ops-console/SKILL.md](../designing-ops-console/SKILL.md)
- Default policy: `shadcn-first` for console UI; do not invent custom wrappers when a suitable shadcn primitive already exists

## Current Project Context

```json
!`npx shadcn@latest info --json`
```

The JSON above contains the project config and installed components. Use `npx shadcn@latest docs <component>` to get documentation and example URLs for any component.

## Principles

1. **Use existing components first.** Use `npx shadcn@latest search` to check registries before writing custom UI. Check community registries too.
2. **Compose, don't reinvent.** Settings page = Tabs + Card + form controls. Dashboard = Sidebar + Card + Chart + Table.
3. **Use built-in variants before custom styles.** `variant="outline"`, `size="sm"`, etc.
4. **Use semantic colors.** `bg-primary`, `text-muted-foreground` — never raw values like `bg-blue-500`.

## Critical Rules

Always enforced. Each rule file below has the full Incorrect/Correct code pairs — keep these links.

**Styling & Tailwind → [styling.md](./rules/styling.md)** — `className` for layout only (never override colors/typography); `flex`+`gap-*` not `space-*`; `size-*` when w=h; `truncate` shorthand; semantic tokens not manual `dark:`; `cn()` for conditionals; no manual `z-index` on overlays.

**Forms & Inputs → [forms.md](./rules/forms.md)** — `FieldGroup`+`Field` for layout (never `div`+`space-y-*`); `InputGroupInput`/`InputGroupTextarea` inside `InputGroup`; buttons-in-inputs via `InputGroupAddon`; 2–7 options → `ToggleGroup`; `FieldSet`+`FieldLegend` for grouped checks/radios; validation = `data-invalid` on `Field` + `aria-invalid` on control (disabled ⇒ `data-disabled` + `disabled`).

**Component Structure → [composition.md](./rules/composition.md)** — Items inside their Group (`SelectItem`→`SelectGroup`, etc.); custom triggers via `asChild` (radix) / `render` (base) per `info.base` → [base-vs-radix.md](./rules/base-vs-radix.md); Dialog/Sheet/Drawer need a Title (`sr-only` if hidden); full Card composition; Button has no `isPending`/`isLoading` (compose `Spinner`+`data-icon`+`disabled`); `TabsTrigger` inside `TabsList`; `Avatar` needs `AvatarFallback`.

**Use Components, Not Custom Markup → [composition.md](./rules/composition.md)** — Check for an existing component before a styled `div`: callouts → `Alert`, empty states → `Empty`, toast → `sonner` `toast()`, dividers → `Separator`, loading → `Skeleton` (no `animate-pulse`), status → `Badge`.

**Icons → [icons.md](./rules/icons.md)** — In `Button` use `data-icon="inline-start"`/`"inline-end"`; no sizing classes on icons inside components; pass icons as objects (`icon={CheckIcon}`), not string keys.

**CLI** — Never decode/fetch preset codes manually; pass directly to `apply --preset <code>` (existing) or `init --preset <code>` (new). Full CLI in [cli.md](./cli.md).

## Key Patterns

The patterns that most differentiate correct shadcn/ui code — full Incorrect/Correct code pairs in [references/patterns.md](./references/patterns.md):

- **Form layout** — `FieldGroup` + `Field` + `FieldLabel`, not `div` + `Label`.
- **Validation** — `data-invalid` on `Field`, `aria-invalid` on the control.
- **Icons in buttons** — `data-icon="inline-start"`, no sizing classes.
- **Spacing** — `flex flex-col gap-*`, not `space-y-*`.
- **Equal dimensions** — `size-10`, not `w-10 h-10`.
- **Status colors** — `Badge` variants / semantic tokens, not raw colors like `text-emerald-600`.

Design tokens and responsive breakpoints align to the shared foundation: `../visual-design-foundations/references/design-tokens.css` and `responsive-system.md`.

## Component Selection

Compose from primitives — full "need → component" map in [references/patterns.md](./references/patterns.md#component-selection). High-frequency picks:

- **Forms** → `Input`/`Select`/`Combobox`/`Switch`/`Checkbox`/`RadioGroup`/`Textarea`/`Slider`; 2–5 options → `ToggleGroup`.
- **Overlays** → `Dialog` (modal), `Sheet` (side), `Drawer` (bottom), `AlertDialog` (confirm).
- **Data** → `Table`, `Card`, `Badge`, `Avatar`, `Chart`. **Nav** → `Sidebar`, `Tabs`, `Breadcrumb`.
- **Feedback** → `sonner` (toast), `Alert`, `Skeleton`, `Spinner`, `Empty`. **Menus** → `DropdownMenu`, `ContextMenu`.

## Key Fields

Read from the injected `info` context before advising — full annotated list in [references/patterns.md](./references/patterns.md#key-fields-injected-project-context) and [cli.md](./cli.md#info--project-information). Most load-bearing:

- **`aliases` / `resolvedPaths`** → real import prefix and file destinations; never hardcode `@/`.
- **`isRSC`** → `true` requires `"use client"` for hooks/handlers/browser APIs.
- **`base`** → `radix` vs `base` changes component APIs → [rules/base-vs-radix.md](./rules/base-vs-radix.md).
- **`iconLibrary`** → icon import package; never assume `lucide-react`.
- **`tailwindVersion` / `tailwindCssFile`** → `v4` `@theme inline` vs `v3` config; edit the existing CSS file.
- **`packageManager`** → runner for non-shadcn installs (`pnpm add` vs `npm install`).

## Component Docs, Examples, and Usage

**Always run `npx shadcn@latest docs <component>` and fetch the returned URLs before creating/fixing/debugging** — work from the real API, not guesses. E.g. `npx shadcn@latest docs button dialog select`.

## Workflow

1. **Get project context** — already injected above. Run `npx shadcn@latest info` again if you need to refresh.
2. **Check installed components first** — before running `add`, always check the `components` list from project context or list the `resolvedPaths.ui` directory. Don't import components that haven't been added, and don't re-add ones already installed.
3. **Find components** — `npx shadcn@latest search`.
4. **Get docs and examples** — run `npx shadcn@latest docs <component>` to get URLs, then fetch them. Use `npx shadcn@latest view` to browse registry items you haven't installed. To preview changes to installed components, use `npx shadcn@latest add --diff`.
5. **Install or update** — `npx shadcn@latest add`. When updating existing components, use `--dry-run` and `--diff` to preview changes first (see [Smart Merge in cli.md](./cli.md#smart-merge-from-upstream)).
6. **Fix imports in third-party components** — After adding from community registries (`@bundui`, `@magicui`, …), the added non-UI files may hardcode default paths like `@/components/ui/...`. Rewrite them to the project's real `ui` alias from `info` (e.g. `@workspace/ui/components`); the CLI only rewrites its own UI files.
7. **Review added components** — Always read the added files and verify: missing sub-components (`SelectItem` without `SelectGroup`), missing imports, bad composition, [Critical Rules](#critical-rules) violations. Swap icon imports to the project's `iconLibrary` (e.g. `lucide-react` → `hugeicons`). Fix all before moving on.
8. **Registry must be explicit** — Never guess the registry. If unspecified (e.g. "add a login block" without `@shadcn`/`@tailark`), ask which to use.
9. **Switching presets & upstream updates** — Ask **overwrite / merge / skip** first; full commands and smart-merge (`--dry-run`/`--diff`, never fetch raw GitHub files, no `--overwrite` without approval) in [cli.md — Switching Presets](./cli.md#switching-presets) and [Smart Merge](./cli.md#smart-merge-from-upstream).

## Quick Reference

Full copy-paste command cheatsheet (init/apply/add/search/docs/view), named presets, templates, and preset codes: see [cli.md — Quick Reference](./cli.md#quick-reference).

## Detailed References

`rules/*` (styling / forms / composition / icons / base-vs-radix) are linked inline under [Critical Rules](#critical-rules). Also: [cli.md](./cli.md) — commands, flags, presets, templates; [customization.md](./customization.md) — theming, CSS variables, extending components.
