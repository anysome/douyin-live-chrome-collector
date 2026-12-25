---
name: designing-ops-console
description: Operations console design system. Use for admin dashboards, internal tools, control planes, and data-dense product surfaces. This is the default frontend style when no explicit visual direction is requested. Derived from frp-panel — a real-world Next.js + shadcn/ui ops console.
license: MIT
user-invocable: false
disable-model-invocation: false
---

# Ops Console Design Spec

## When To Use

- Admin dashboard / internal tool / control plane / monitoring panel
- Settings, resources, logs, metrics, forms, and table-heavy screens
- Terminal / log streaming panels
- Network topology and canvas views

If the user asks for a product page or application UI without naming a style, default to this skill unless the repository already has a stronger existing design language.

## Tech Stack (Canonical)

Grounded in the frp-panel reference implementation:

- **Core**: Next.js (Pages Router) + TypeScript; `shadcn/ui` — variant **`new-york`**, base color **`slate`**, CSS variables enabled; Tailwind CSS v3 (`cssVariables: true`)
- **Icons**: `lucide-react` (primary) + `react-icons/tb` (supplemental)
- **Data/Tables**: `@tanstack/react-query` (`useQuery`/`useMutation`/`keepPreviousData`) + `@tanstack/react-table` (`useReactTable`, server-side pagination)
- **Forms/State**: `react-hook-form` + `zod`; `nanostores` (`@nanostores/react`) for lightweight global atoms
- **Terminal/Charts**: `xterm.js` via `next/dynamic` (`ssr: false`); `recharts` via shadcn chart primitives
- **i18n/Notifications**: `react-i18next`; `sonner` toast

## Visual Character

1. **Calm and trustworthy** — neutral grays, restrained contrast, a single dark primary accent
2. **Border-first surfaces** — light borders and soft shadows, not loud gradients or heavy glow
3. **Structured density** — optimize for operators scanning cards, tables, filters, and status badges
4. **Persistent navigation** — collapsible left sidebar with a slim top header
5. **Restrained motion** — short fades, color transitions, sheet/dialog motion only where it improves clarity
6. **Mono for machine values** — IDs, ports, hashes, secrets, commands, terminal output always use `font-mono`

## Default Implementation Bias

- Default to `shadcn/ui` as the component foundation for console/admin/internal tool UI
- Always use the **`new-york`** style variant (not `default`) — tighter, more compact components
- Compose existing primitives first: `Sidebar`, `Card`, `Table`, `Tabs`, `Badge`, `Dialog`, `Sheet`, `AlertDialog`, `DropdownMenu`, `Skeleton`, `Popover`
- Prefer shadcn variants and semantic tokens over bespoke class-heavy wrappers; only add custom markup when no fitting primitive exists
- Detailed implementation rules live in [../shadcn/SKILL.md](../shadcn/SKILL.md)

## CSS Tokens

Token single source of truth: [`../visual-design-foundations/references/design-tokens.css`](../visual-design-foundations/references/design-tokens.css) (OKLCH semantic colors, motion, z-index, breakpoints, fluid type/space, safe-area, dark mode). This directory's [`references/tokens.css`](references/tokens.css) provides the **ops-specific increment** — shadcn/slate semantic palette matched to frp-panel `globals.css` exactly, plus `--sidebar-*` and `--chart-*` tokens. `@import` both; consume via `hsl(var(--card))` etc. (e.g. a `.console-card` = `hsl(var(--card))` bg, `1px solid hsl(var(--border))`, `var(--radius-lg)`, `var(--shadow-sm)`). Do not inline large token value lists here.

## Layout Rules

- Desktop shell: `sidebar + header + scrollable content`
- Sidebar width `16rem` (`--sidebar-width`), collapsed `3rem` (`--sidebar-width-icon`), `collapsible="icon"` mode
- Header height compact: `48px`–`56px`; do not overload with banners
- Main content padding: `16px` horizontal on mobile, `24px` on desktop
- Prefer **max 2** dominant regions per screen: primary content plus optional inspector/filter rail
- Content rhythm: `gap-4` within a section, `gap-6` between page sections, `space-y-4` inside `DataTable` wrappers
- Avoid marketing-style hero sections, oversized whitespace, or decorative illustration blocks
- Responsive breakpoints/patterns: [`../visual-design-foundations/references/responsive-system.md`](../visual-design-foundations/references/responsive-system.md)
- **Full-viewport panels** (terminal, log, canvas): `Card` `h-[calc(100dvh_-_80px)] flex flex-col` + `CardContent p-3 flex-1 flex flex-col gap-2`, `shrink-0` toolbar row over a `min-h-0 flex-1` surface (`flex-1 min-h-0 overflow-hidden border rounded-lg`) — full tsx in [references/component-patterns.md](references/component-patterns.md)

## Component Patterns

Full class strings and snippets in [references/component-patterns.md](references/component-patterns.md). Index:

- **Sidebar** — `Sidebar`+`SidebarContent`/`Header`/`Footer`/`Rail`; 8×8 logo box + two-line `font-mono` brand; group nav by domain; icon-collapse on desktop, drawer on mobile
- **Header** — lightweight: trigger + title/breadcrumb + right-side utilities only
- **Stats Cards** — `CardHeader flex flex-row items-center justify-between space-y-0 pb-2`, `CardTitle text-sm font-medium`, muted `h-4 w-4` icon, `text-2xl font-bold` value, `grid grid-cols-2 lg:grid-cols-4 gap-4`
- **Tables** — first-class; `useReactTable` + `manualPagination: true`; `DataTable` wrapper (`rounded-md border`), toolbar above + `DataTablePagination` below; row actions via `MoreHorizontal` ghost `h-8 w-8 p-0` `DropdownMenu`; status via colored text or `Badge font-mono rounded-full`
- **Forms** — `react-hook-form` + `zod`; `FormField→FormItem→FormLabel+FormControl+FormMessage`; `text-sm` inputs, top-aligned labels; `Dialog` for small edits, full pages for multi-section config; secret fields hover-reveal
- **Toolbar** — list pages `flex flex-1 flex-row mb-2 gap-2`; terminal/log pages compact `h-8` icon controls
- **Status Indicator (LoadingCircle)** — pulsing concentric circles `w-6 h-6`, outer `ping` + inner `pulse`; color map loading/success/error, gray default
- **Terminal / Log** — `xterm.js` via `next/dynamic ssr:false`; container `flex-1 min-h-0 overflow-hidden border rounded-lg`; connect/disconnect/refresh/clear/new-window controls
- **Popover** — inline detail expansion (`w-80`, `grid gap-4`) for commands/secrets/status; code blocks `bg-muted p-3 rounded-md font-mono text-sm`
- **Feedback** — `sonner` toast for transient success; `Alert`/inline for recoverable errors; `AlertDialog` for destructive; empty states recommend next action

## Data Fetching Patterns

Full snippets in [references/data-fetching.md](references/data-fetching.md). Index:

- **Query** — `useQuery` with structured `queryKey` (page/size/keyword/trigger) + `placeholderData: keepPreviousData`
- **Mutation** — `useMutation` with `onSuccess`/`onError` toast + `nanostores` `$refetchTrigger.set(Math.random())` to re-fetch lists
- **Server-side pagination** — `useReactTable` with `manualPagination: true`, `pageCount` from `total/pageSize`, `onPaginationChange` wired to state

## Motion

- Prefer `transition-colors` and `transition-opacity`
- `150-200ms` for hover/focus; `200-300ms` for sheets, dialogs, sidebar width changes
- Secret reveal: `transition-opacity duration-200` on hover
- Status indicator: `animate-[ping_1.5s_ease-in-out_infinite]` + `animate-[pulse_2s_cubic-bezier(0.4,0,0.6,1)_infinite]`
- Avoid springy marketing animations, floating blobs, parallax, or decorative reveal chains

## Typography

- Neutral sans-serif or existing product font; labels/metadata `12-14px`; body copy `14-16px` (`text-sm` default); key metrics `24-32px` (`text-2xl font-bold`)
- `font-mono` for IDs, ports, hashes, secrets, commands, terminal-like values
- Sidebar brand: `font-semibold font-mono` title, `text-xs font-mono` subtitle

## Do / Do Not

**Do:** keep the palette low-saturation and semantic · let layout and spacing create hierarchy before color · reuse card/table/form/sidebar primitives · make dense screens organized not sparse · use `font-mono` for all machine values · load heavy components (xterm, Monaco, canvas) via `next/dynamic ssr:false` · use `cn()` for conditional classes · wire `manualPagination: true` on server-side tables

**Do Not:** introduce playful gradients as the primary look · use oversized marketing typography for CRUD screens · hide core actions behind novelty interactions · over-animate page sections · use `@ts-ignore` to suppress table/form type errors · hardcode colors outside the semantic token system (exception: live-indicator status colors `green-500`, `red-500`, `yellow-500`, `blue-500`)

## Accessibility Notes

Maintain contrast `>= 4.5:1` for text and status chips · preserve strong `focus-visible` rings on buttons, inputs, and row actions · keep collapsed sidebar keyboard navigable · respect `prefers-reduced-motion` · keep touch targets `>= 44px` on mobile drawers/menus/icon buttons · add `sr-only` spans on icon-only buttons (`<span className="sr-only">{label}</span>`)
