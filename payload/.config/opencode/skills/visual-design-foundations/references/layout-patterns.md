# 现代布局范式库 · Layout Patterns (React + shadcn/ui)

当前高热点、可直接落地的页面布局范式。审美锚点 Linear/Vercel 极简高级 × shadcn 中性专业。每个范式配 token（见 [design-tokens.css](design-tokens.css)）与响应式切换（见 [responsive-system.md](responsive-system.md)）。组件遵循 [designing-shadcn](../../designing-shadcn/) 规则。

选型速查：

| 场景 | 首选范式 |
|------|----------|
| 产品营销首页 | Hero + Feature、Bento Grid |
| 功能亮点展示 | Bento Grid |
| SaaS / 后台应用 | Sidebar + Content、Dashboard 网格 |
| 内容/图片浏览 | 卡片流 / Masonry |
| 效率工具 / 快速导航 | Command Palette（⌘K） |
| 列表-详情（邮件/IDE/审阅） | Split Panel |
| 移动 App 主导航 | 底部 TabBar |

---

## 1. Bento Grid（模块化特征网格）

Apple / Linear / Vercel 标志性——不等大的圆角卡片拼成节奏感网格。用于功能亮点、数据概览。

```tsx
// 桌面 4 列 → 平板 2 列 → 移动 1 列；卡片用 col-span/row-span 制造大小节奏
<div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 auto-rows-[minmax(160px,auto)]">
  <Card className="lg:col-span-2 lg:row-span-2 rounded-2xl">{/* 主特征，大格 */}</Card>
  <Card className="rounded-2xl">{/* 常规格 */}</Card>
  <Card className="rounded-2xl">…</Card>
  <Card className="sm:col-span-2 rounded-2xl">{/* 宽格 */}</Card>
</div>
```

要点：`gap-4`、`rounded-2xl`、`--shadow-sm` 悬浮升 `--shadow-md`；移动端全部塌成单列，大格自动变普通卡。克制用色，靠留白与圆角出高级感。

---

## 2. 卡片流 / Masonry（瀑布流）

Pinterest / Dribbble 风，等宽不等高。适合图片、案例、Feed。

```tsx
// CSS columns 实现最简 masonry；列数随断点递增
<div className="columns-1 gap-4 sm:columns-2 lg:columns-3 xl:columns-4 [&>*]:mb-4 [&>*]:break-inside-avoid">
  {items.map((it) => (
    <Card key={it.id} className="overflow-hidden rounded-xl">
      <img src={it.img} loading="lazy" className="w-full" />
      <div className="p-4">{it.title}</div>
    </Card>
  ))}
</div>
```

要点：`break-inside-avoid` 防卡片跨列断裂；图片 `loading="lazy"` + 固定宽高比防抖动。需要严格行对齐时改用 CSS Grid masonry（`grid-template-rows: masonry`，渐进增强）。

---

## 3. Sidebar + Content（应用外壳）

SaaS / 后台标配。桌面固定可折叠侧栏，移动降级为抽屉。直接用 shadcn `Sidebar`。

```tsx
<SidebarProvider>
  <Sidebar collapsible="icon">{/* 桌面：图标折叠；移动：自动 Sheet 抽屉 */}
    <SidebarHeader>…</SidebarHeader>
    <SidebarContent>{/* SidebarMenu 导航 */}</SidebarContent>
  </Sidebar>
  <SidebarInset>
    <header className="flex h-14 items-center gap-2 border-b px-4">
      <SidebarTrigger />{/* 移动端汉堡 */}
    </header>
    <main className="p-4 md:p-6">{children}</main>
  </SidebarInset>
</SidebarProvider>
```

要点：shadcn `Sidebar` 内建移动 Sheet 切换与 `--sidebar-width` token；顶栏 `SidebarTrigger` 在移动端触发抽屉。内容区 `min-w-0` 防溢出。

---

## 4. Dashboard 统计网格

概览页：KPI 卡 + 图表 + 表格三段式。

```tsx
<div className="space-y-4">
  {/* KPI：1→2→4 列 */}
  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
    {kpis.map((k) => <Card key={k.id} className="p-6">…</Card>)}
  </div>
  {/* 图表 + 侧栏：桌面 2:1，移动堆叠 */}
  <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
    <Card className="lg:col-span-2 p-6">{/* recharts，用 --chart-* */}</Card>
    <Card className="p-6">…</Card>
  </div>
  {/* 表格：移动降级卡片 */}
  <Card><Table className="hidden md:table">…</Table>{/* + 移动卡片列表 */}</Card>
</div>
```

要点：KPI 卡等高；图表配色用 `--chart-1..5`；表格在 `<md` 降级为卡片列表。

---

## 5. 底部 TabBar（移动主导航）

iOS/Android 原生感底部导航，仅移动显示，桌面隐藏（改用侧栏/顶栏）。

```tsx
<nav className="fixed inset-x-0 bottom-0 z-[var(--z-sticky)] md:hidden
                flex h-16 items-stretch border-t bg-background/95 backdrop-blur
                pb-[var(--safe-bottom)]">
  {tabs.map((t) => (
    <a key={t.href} href={t.href}
       className="flex flex-1 flex-col items-center justify-center gap-1
                  min-h-[var(--tap-target)] text-xs
                  aria-[current=page]:text-foreground text-muted-foreground">
      <t.icon className="size-5" />{t.label}
    </a>
  ))}
</nav>
```

要点：`pb-[var(--safe-bottom)]` 适配 Home Indicator；`backdrop-blur` 半透明；当前项 `aria-current="page"` 高亮；每项 ≥44px。

---

## 6. Command Palette（⌘K 快速导航）

Linear / Vercel / VS Code 式全局命令面板。shadcn `Command` + `Dialog`。

```tsx
const [open, setOpen] = useState(false)
useEffect(() => {
  const down = (e: KeyboardEvent) => {
    if (e.key === "k" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); setOpen((o) => !o) }
  }
  document.addEventListener("keydown", down); return () => document.removeEventListener("keydown", down)
}, [])
return (
  <CommandDialog open={open} onOpenChange={setOpen}>
    <CommandInput placeholder="输入命令或搜索…" />
    <CommandList>
      <CommandEmpty>无结果</CommandEmpty>
      <CommandGroup heading="导航">{/* CommandItem */}</CommandGroup>
    </CommandList>
  </CommandDialog>
)
```

要点：`⌘K`/`Ctrl+K` 唤起；分组 + 键盘全导航；移动端可挂在搜索按钮上。

---

## 7. Split Panel（列表 + 详情）

邮件 / IDE / 审阅工具。桌面并排，移动路由切换单屏。

```tsx
<div className="flex flex-col md:flex-row md:h-[calc(100vh-3.5rem)]">
  <aside className="md:w-80 md:shrink-0 md:overflow-y-auto border-b md:border-b-0 md:border-r">
    {/* 列表；移动端点击进详情（路由/状态切换） */}
  </aside>
  <section className="flex-1 min-w-0 overflow-y-auto p-4 md:p-6">
    {/* 详情；移动端顶部带返回 */}
  </section>
</div>
```

要点：桌面双栏独立滚动；移动端只显示一栏（选中前列表、选中后详情 + 返回）。可选 `react-resizable-panels` 支持拖拽分割。

---

## 8. Hero + Feature（营销落地）

产品首页首屏。大标题 + 副文 + CTA，下接特征区。

```tsx
<section className="mx-auto max-w-screen-xl px-4 py-[var(--space-fluid-lg)] text-center md:px-6">
  <h1 className="mx-auto max-w-3xl text-[length:var(--text-4xl)] font-semibold leading-[var(--leading-tight)] tracking-tight">
    一句话价值主张
  </h1>
  <p className="mx-auto mt-4 max-w-xl text-muted-foreground text-[length:var(--text-lg)]">副文案</p>
  <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
    <Button size="lg">主 CTA</Button>
    <Button size="lg" variant="ghost">次 CTA</Button>
  </div>
</section>
```

要点：fluid 字阶让标题移动端不溢出、桌面够气势；CTA 移动端纵向堆叠、桌面横排；配 `--space-fluid-lg` 的 section 间距。下接 Bento Grid 展示特征。

---

## 通用交互与动效

- 悬浮：`transition-transform duration-[var(--duration-normal)] ease-[var(--ease-out)] hover:-translate-y-0.5`
- 进场：列表用 stagger（逐项延迟 40–60ms）；避免过度动画。
- 状态齐全：每个交互组件覆盖 hover / focus-visible / active / disabled / loading。
- 玻璃质感（克制用于导航/浮层）：`bg-background/80 backdrop-blur border shadow-[var(--shadow-glass)]`。
- 全程尊重 `prefers-reduced-motion`（tokens 已内建降级）。
