# Go Testing Skill

## 模块名称与定位

`go-testing` 是面向 Go 项目测试设计、回归验证与性能基线校核的 skill。

## 存在理由

Go 项目虽自带 `go test` 生态，但真实开发中容易出现测试层级混乱、过度集成、mock 失控或并发改动无 race 回归的问题。该 skill 提供统一测试骨架。

## 核心职责

- 设计 unit / integration / benchmark / race 策略
- 提供 table-driven、httptest、mock/stub 的使用边界
- 约束回归测试与 benchmark 基线
- 提高测试可读性、可重复性与定位效率

## 快速使用

1. 先在 `SKILL.md` 中确认测试层级与修改风险点。
2. 读取 `references/examples.md`，复用用例与回归结构。
3. 明确哪些依赖隔离，哪些保留真实交互。
