# Ops Console Component Patterns

Full component specification for the ops console design system. The SKILL.md carries a one-line index per component; this file holds the complete rules, class strings, and code snippets. All patterns are grounded in the frp-panel reference implementation (Next.js Pages Router + shadcn/ui `new-york` + slate).

## Full-Viewport Panels

For terminal, log streaming, and canvas pages, use a full-viewport card pattern:

```tsx
<Card className="w-full h-[calc(100dvh_-_80px)] flex flex-col">
  <CardContent className="p-3 flex-1 flex flex-col gap-2">
    {/* toolbar row */}
    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
      {/* controls */}
    </div>
    {/* content area */}
    <div className="flex flex-col gap-1.5 min-h-0 flex-1">
      {/* selector + terminal/log */}
      <div className="flex-1 min-h-0 overflow-hidden border rounded-lg overflow-hidden">
        {/* xterm or log component */}
      </div>
    </div>
  </CardContent>
</Card>
```

## Sidebar Navigation

- Use `Sidebar` + `SidebarContent` + `SidebarHeader` + `SidebarFooter` + `SidebarRail` from shadcn
- Logo area: `SidebarMenuButton size="lg"` with an 8×8 icon box (`rounded-lg bg-sidebar-primary`) + two-line text (`font-semibold font-mono` title + `text-xs font-mono` subtitle)
- Nav items: icon + text labels via `NavMain`
- Active state relies on background tint or subtle foreground emphasis, not loud fills
- Support collapsed icon-only mode on desktop and sheet/drawer mode on mobile
- Group nav items by task domain: overview, resources, networking, settings, account
- Footer: user avatar (`NavUser`) or login/register fallback; layout switches between row and column-reverse on collapse

## Header

- Keep header lightweight: sidebar trigger, title or breadcrumb, global utilities on the right
- Do not overload the header with large banners or multi-line copy

## Stats Cards

Use compact cards with:

- `CardHeader` with `flex flex-row items-center justify-between space-y-0 pb-2`
- `CardTitle` at `text-sm font-medium tracking-tight`
- Muted icon at `h-4 w-4 text-muted-foreground`
- `CardContent` with `text-2xl font-bold` metric value
- Grid layout: `grid grid-cols-2 lg:grid-cols-4 gap-4`

```tsx
<div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
  <Card>
    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
      <CardTitle className="tracking-tight text-sm font-medium">
        {label}
      </CardTitle>
      <Icon className="h-4 w-4 text-muted-foreground" />
    </CardHeader>
    <CardContent>
      <div className="text-2xl font-bold">{value}</div>
    </CardContent>
  </Card>
</div>
```

## Tables

- Tables are first-class surfaces, not an afterthought
- Use `@tanstack/react-table` with `useReactTable` — always wire `manualPagination: true` for server-side data
- Wrap with `DataTable` component: filter input + toolbar row above, `DataTablePagination` below
- Table container: `rounded-md border` wrapper around `<Table>`
- Header row uses muted foreground and clear bottom border
- Row hover uses subtle background tint only (`data-state=selected` for selection)
- Keep actions close to row context via `DropdownMenu` triggered by `MoreHorizontal` ghost button (`h-8 w-8 p-0`)
- Bulk actions stay above the table in the toolbar slot
- Status cells: use colored text (`text-green-500` / `text-red-500` / `text-yellow-500`) or `Badge` with `font-mono rounded-full`

## Forms

- Use `react-hook-form` + `zod` for all forms
- Compose `FormField` → `FormItem` → `FormLabel` + `FormControl` + `FormMessage`
- Input size: `text-sm` on all inputs
- Favor top-aligned labels and grouped sections
- Inline helper text should be muted and concise (`text-sm text-muted-foreground`)
- Use dialogs (`Dialog`) for small create/edit tasks, full pages for multi-section configuration
- Dangerous actions must be isolated visually and confirmed via `AlertDialog` or `DialogTrigger` on a destructive `DropdownMenuItem`
- Secret/sensitive fields: use hover-reveal pattern with `opacity-0 group-hover:opacity-100 transition-opacity duration-200`

## Toolbar Controls

Toolbar rows in list pages follow this pattern:

```tsx
<div className="flex flex-1 flex-row mb-2 gap-2">
  <CreateDialog refetchTrigger={setTrigger} />
  <IdInput
    setKeyword={setKeyword}
    keyword={keyword}
    refetchTrigger={setTrigger}
  />
</div>
```

In terminal/log pages, toolbar uses compact `h-8` controls:

```tsx
<div className="flex flex-wrap items-center gap-1.5 shrink-0">
  <LoadingCircle status={status} />
  <Button variant={enabled ? "destructive" : "default"} size="icon" className="h-8 w-8">
    {enabled ? <StopCircle className="h-3.5 w-3.5" /> : <PlayCircle className="h-3.5 w-3.5" />}
  </Button>
  <Button variant="outline" size="icon" className="h-8 w-8">
    <RefreshCcw className="h-3.5 w-3.5" />
  </Button>
  <BaseSelector className="h-8" label={label} ... />
</div>
```

## Status Indicator (LoadingCircle)

Use a pulsing concentric-circle indicator for connection/loading state:

```tsx
// 状态颜色映射
const statusColors = {
  loading: { outer: 'bg-blue-200', inner: 'bg-blue-500' },
  success: { outer: 'bg-green-200', inner: 'bg-green-500' },
  error:   { outer: 'bg-red-200',  inner: 'bg-red-500'  },
}

// 渲染：外圈 ping 动画 + 内圈 pulse 动画，尺寸 w-6 h-6
<div className="relative flex w-6 h-6">
  <div className={`absolute w-6 h-6 rounded-full ${outer} animate-[ping_1.5s_ease-in-out_infinite]`} />
  <div className={`absolute w-6 h-6 rounded-full ${outer}`}>
    <div className={`absolute top-1 left-1 w-4 h-4 rounded-full ${inner} animate-[pulse_2s_cubic-bezier(0.4,0,0.6,1)_infinite]`} />
  </div>
</div>
```

Default (no status): gray (`bg-gray-200` / `bg-gray-500`).

## Terminal / Log Panels

- Load `xterm.js` components via `next/dynamic` with `ssr: false`
- Terminal container: `flex-1 min-h-0 overflow-hidden border rounded-lg`
- Use `cn()` utility for conditional class composition
- Read-write terminal for interactive console; read-only terminal for log streaming
- Provide connect/disconnect, refresh, clear, and new-window controls in the toolbar

## Popover Detail Cards

Use `Popover` + `PopoverContent` for inline detail expansion (install commands, secrets, status):

```tsx
<Popover>
  <PopoverTrigger asChild>
    <Button variant="link" className="px-0 font-mono">
      {id}
    </Button>
  </PopoverTrigger>
  <PopoverContent className="w-80">
    <div className="grid gap-4">
      <div className="space-y-2">
        <h4 className="font-medium leading-none">{title}</h4>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      <div className="grid gap-2">{/* content */}</div>
    </div>
  </PopoverContent>
</Popover>
```

Code/command blocks inside popovers: `<pre className="bg-muted p-3 rounded-md font-mono text-sm overflow-x-auto whitespace-pre-wrap break-all">`

## Feedback

- `sonner` toast for successful transient updates: `toast(message)` or `toast(message, { description })`
- `Alert` or inline error block for recoverable failures
- `AlertDialog` for destructive or irreversible actions
- Empty states should recommend the next operator action, not generic filler copy
- Delete confirmation: `DialogTrigger` on destructive `DropdownMenuItem` → `DialogContent` with `text-destructive` warning + bordered blockquote warning
