# Go Project Layout Skill

## 模块名称与定位

`go-project-layout` 是面向 Go 项目目录结构、模块边界与依赖治理的高频 skill。

## 存在理由

Go 项目早期结构看似简单，但随着多 binary、monorepo、共享代码增长，常会演变成 `cmd` 过厚、`pkg` 膨胀、import cycle 和边界失控。该 skill 提供统一布局治理骨架。

## 核心职责

- 设计 `cmd/internal/pkg` 与 module 边界
- 规划单 binary、多 binary 与 monorepo 结构
- 收敛共享代码与依赖方向
- 帮助评估布局对测试、发布与协作的影响

## 快速使用

1. 先在 `SKILL.md` 中判断项目类型与入口点数量。
2. 读取 `references/examples.md`，复用目录与边界输出骨架。
3. 在重构前先定义共享代码抽离条件与依赖方向。
