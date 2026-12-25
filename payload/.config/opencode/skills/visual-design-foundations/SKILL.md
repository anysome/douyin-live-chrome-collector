---
name: visual-design-foundations
description: Single source of truth for design tokens, responsive rules, and modern layout patterns across all UI work. Use when establishing design tokens, building style guides, making layouts responsive (PC + mobile), applying modern layout patterns (Bento Grid, dashboard, command palette), or improving visual hierarchy, dark mode, and accessibility. Aesthetic anchor: Linear/Vercel minimal-premium × shadcn neutral-professional. Stack: React + shadcn/ui + Tailwind.
user-invocable: false
---

# Visual Design Foundations

**统一设计基底（single source of truth）**：所有 UI 技能（`ui-ux-pro-max` / `designing-ops-console` / `designing-shadcn` / `applying-ui-design-system`）的 design token、响应式规则与现代布局范式的唯一来源。审美锚点 **Linear/Vercel 极简高级 × shadcn 中性专业**；技术栈 **React + shadcn/ui + Tailwind**。

## When to Use

- 为项目建立 / 审计 design tokens 与 style guide
- 让页面兼容 PC 与移动端（响应式断点、布局切换、safe-area）
- 套用现代高热点布局（Bento Grid、Dashboard、Command Palette、移动 TabBar…）
- 改善视觉层级、排版、间距、暗色模式、可访问性

## 统一 Token（唯一来源，勿各自重定义）

**[references/design-tokens.css](references/design-tokens.css)** —— 生产级 CSS 变量：OKLCH 语义色板（shadcn 命名）、圆角、分层阴影（subtle/colored/glass）、8pt + fluid 间距、fluid 字阶（clamp）、动效 `--duration-*`/`--ease-*`、`--z-*` 层级、`--bp-*` 断点、`--safe-*` 安全区、暗色翻转、`prefers-reduced-motion` 降级。文末含 Tailwind v4 `@theme` / v3 config 映射。

> 其它 UI 技能应引用本文件作为 token 来源，不要复制或另起一套，避免冲突。

## 响应式系统（PC + 移动）

**[references/responsive-system.md](references/responsive-system.md)** —— 断点体系（sm–2xl 语义）、移动优先策略、PC↔移动布局切换决策树（侧栏→抽屉、表格→卡片、Dialog→Bottom Sheet）、触摸目标 ≥44px、safe-area、超宽屏容器。

## 现代布局范式

**[references/layout-patterns.md](references/layout-patterns.md)** —— 8 个高热点范式，每个带 React+shadcn 骨架与响应式切换：Bento Grid、卡片流/Masonry、Sidebar+Content、Dashboard 网格、移动底部 TabBar、Command Palette（⌘K）、Split Panel、Hero+Feature。

## 深入参考

- 排版系统（字阶/配对/节奏）：[references/typography-systems.md](references/typography-systems.md)
- 色彩系统（对比/语义/暗色）：[references/color-systems.md](references/color-systems.md)
- 间距与图标：[references/spacing-iconography.md](references/spacing-iconography.md)

## 核心原则

```yaml
一致性:
  - 用语义 token 命名（按用途，非外观），杜绝 magic number
  - 单一 token 来源（design-tokens.css），跨技能不重定义
排版:
  - 每字族限 2-3 字重；正文行宽 ≤65ch；标题用 fluid clamp
可访问性:
  - 正文对比 ≥4.5:1（WCAG AA），大字 ≥3:1
  - 每个交互组件覆盖 hover / focus-visible / active / disabled / loading
响应式:
  - 移动优先：默认即移动样式，用 md:/lg: 增强，不用 max-* 反向覆盖
  - md(768) 是移动↔桌面主分界；触摸目标 ≥44px
暗色:
  - 规划先行（用语义 token 翻转），不做事后补丁
```

## 常见病灶

| 病灶 | 修正 |
|------|------|
| token 各技能各定义 | 统一引用 design-tokens.css |
| 硬编码色值/间距 | 换语义 token |
| 桌面优先反向覆盖 | 改移动优先 + 渐进增强 |
| 仅 hover 可达信息 | 移动端补常显/点击态 |
| 缺 focus / loading / empty 态 | 补齐交互状态 |
| 暗色事后硬补 | 用语义 token 提前规划 |

## 检查清单

- [ ] token 来自 design-tokens.css 单一来源，无重定义
- [ ] 响应式移动优先，md 断点布局正确切换
- [ ] 触摸目标 ≥44px，固定栏加 safe-area
- [ ] 对比达 WCAG AA，交互状态齐全
- [ ] 暗色模式经语义 token 规划
- [ ] 375 / 768 / 1024 / 1440 四档实测无溢出
