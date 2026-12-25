# 响应式设计系统 · Responsive System (PC + 移动端)

统一断点、移动优先策略与 PC↔移动布局切换规则。配合 [design-tokens.css](design-tokens.css) 的 `--bp-*` / `--safe-*` / `--tap-target` 使用。技术栈：React + Tailwind + shadcn/ui。

## 断点体系（对齐 Tailwind，语义化决策）

| 断点 | 宽度 | 目标设备 | 主要用途 |
|------|------|----------|----------|
| （base） | <640px | 手机竖屏 | 移动优先默认样式，单列 |
| `sm:` | ≥640px | 手机横屏 / 小平板 | 双列、内边距放宽 |
| `md:` | ≥768px | 平板 | 侧栏抽屉→固定、2-3 列 |
| `lg:` | ≥1024px | 笔记本 | 完整侧栏、多列网格、桌面导航 |
| `xl:` | ≥1280px | 桌面 | 内容宽度封顶、更大留白 |
| `2xl:` | ≥1536px | 大屏 | 容器居中，两侧留白 |

**决策线**：`md`(768) 是「移动 ↔ 桌面」的主分界——侧栏、导航、多列在此切换。`lg`(1024) 是「完整桌面体验」线。

## 移动优先策略（Mobile-First）

1. **默认写移动样式**（无前缀），用 `md:`/`lg:` 逐级增强——绝不用 `max-*` 反向覆盖。
2. 单列起步，宽度够了再加列：`grid-cols-1 md:grid-cols-2 lg:grid-cols-4`。
3. 内边距随屏放宽：`px-4 md:px-6 lg:px-8`，或直接用 `--space-fluid-*`。
4. 字号用 fluid clamp（见 tokens 的 `--text-*`），避免逐断点手调。

## PC ↔ 移动布局切换（高频决策树）

| 桌面形态 | 移动形态 | 切换实现 |
|----------|----------|----------|
| 固定侧栏 Sidebar | 抽屉 Drawer / Sheet | `<Sheet>` on `<md`，`<Sidebar collapsible>` on `≥lg`（shadcn sidebar 内建） |
| 顶部横向导航 | 汉堡菜单 / 底部 TabBar | `hidden md:flex` + 移动 `<Sheet>` 或固定底栏 |
| 多列数据表 | 卡片堆叠 | 表格 `hidden md:table`，移动渲染 `<Card>` 列表 |
| 三栏（列表+详情+侧边） | 单栏路由切换 | 桌面并排，移动用路由/Tab 逐屏 |
| Hover 悬浮菜单 | 点击展开 / 长按 | 移动无 hover，改 `onClick` + 明确关闭态 |
| 模态 Dialog 居中 | 底部 Bottom Sheet | `<Dialog>` on 桌面，`<Drawer>`(vaul) on 移动 |

## 触摸与移动适配（硬规范）

- **触摸目标 ≥ 44×44px**（`--tap-target`）：按钮/图标钮 `min-h-11 min-w-11`；相邻可点元素间距 ≥8px。
- **安全区**：全屏/固定底栏加 `padding-bottom: var(--safe-bottom)`；固定顶栏加 `padding-top: var(--safe-top)`。启用 `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`。
- **无 hover 依赖**：任何 hover 才出现的信息，移动端必须有等价的常显/点击态。
- **输入体验**：表单输入框 `font-size ≥16px`（防 iOS 缩放）；用语义 `inputMode`/`autoComplete`。
- **横竖屏**：关键操作不假设方向；避免固定高度导致横屏溢出。

## 超宽屏 / 大屏

- 内容容器封顶：`max-w-screen-xl mx-auto`（或 `--container-max`），避免正文行宽失控。
- 阅读型正文 `max-w-[65ch]`（`--measure`）。
- 仪表盘可用 `2xl:` 增加列数，而非无限拉伸卡片。

## 常用响应式配方（Tailwind）

```tsx
// 自适应网格：1→2→4 列
<div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">…</div>

// 侧栏+内容：移动隐藏侧栏，桌面并排
<div className="flex flex-col lg:flex-row">
  <aside className="hidden lg:block lg:w-64 shrink-0">…</aside>
  <main className="flex-1 min-w-0">…</main>
</div>

// 固定底部 TabBar（移动）+ 安全区
<nav className="fixed inset-x-0 bottom-0 md:hidden flex h-16
                pb-[var(--safe-bottom)] border-t bg-background">…</nav>

// 容器居中封顶
<div className="mx-auto w-full max-w-screen-xl px-4 md:px-6 lg:px-8">…</div>
```

## 自查清单

- [ ] 移动优先：默认样式即移动样式，用 `md:`/`lg:` 增强
- [ ] `md`(768) 处侧栏/导航/多列已正确切换
- [ ] 触摸目标 ≥44px，相邻可点元素有间距
- [ ] 固定顶/底栏已加 safe-area padding
- [ ] 无仅 hover 可达的信息
- [ ] 表格在移动端降级为卡片
- [ ] 内容容器在超宽屏封顶居中
- [ ] 375 / 768 / 1024 / 1440 四档实测无溢出
