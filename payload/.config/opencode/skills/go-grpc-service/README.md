# Go gRPC Service Skill

## 模块名称与定位

`go-grpc-service` 是面向 Go gRPC 服务设计、实现与排障的 skill，用于统一 proto、分层、中间件、deadline、错误码与 streaming 策略。

## 存在理由

gRPC 在 Go 项目中高频使用，但常见问题不是“能不能跑”，而是契约漂移、handler 过厚、deadline 缺失、interceptor 混乱与 streaming 泄漏。此 skill 为 AI 提供一套稳定的服务设计骨架。

## 核心职责

- 设计 proto、字段演进与 RPC 类型边界
- 规划 handler / service / interceptor 分层
- 约束 metadata、deadline、status code、retry 与 health check
- 输出可直接进入实现、review 与排障的 gRPC 方案

## 非目标

- 不替代 proto / grpc-go 官方文档
- 不覆盖 service mesh 或跨语言生态全部细节
- 不承担具体业务规则设计

## 依赖关系

- 核心入口：`SKILL.md`
- 样板参考：`references/examples.md`
- 常与 `go-data-access`、`auth-security`、`observability-debug` 协同使用

## 快速使用

1. 先读 `SKILL.md`，确定 proto、分层与可靠性要求。
2. 再读 `references/examples.md`，套用 gRPC 服务骨架与错误语义模板。
3. 最后结合具体 proto、interceptor 链与 health check 收口实现。
