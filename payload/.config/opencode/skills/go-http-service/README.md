# Go HTTP Service Skill

## 模块名称与定位

`go-http-service` 是面向 Go HTTP 服务开发的高频 skill，用于统一组织 net/http 服务骨架、路由、middleware、context、graceful shutdown 与错误处理。

## 存在理由

Go 项目里 HTTP 服务几乎是最高频入口之一，但常见问题并不在“能跑起来”，而在生命周期、超时、配置、错误语义与可维护性边界。该 skill 提供一套稳定骨架，让 AI 更容易自动路由到正确实践。

## 核心职责

- 提供标准库 net/http 服务的分层与生命周期建议
- 约束路由组织、middleware 顺序、context 透传与超时边界
- 统一 graceful shutdown、健康检查与错误响应结构
- 帮助输出可直接进入实现与评审的服务骨架方案

## 非目标

- 不替代具体业务接口设计
- 不绑定某个第三方 router 或配置库
- 不覆盖 gRPC、消息消费或异步任务系统细节

## 依赖关系

- 核心入口：`SKILL.md`
- 示例与输出骨架：`references/examples.md`
- 协同 skill：`backend-api`、`go-testing`、`observability-debug`

## 快速使用

1. 打开 `SKILL.md`，先锁服务边界、路由、依赖与超时模型。
2. 读取 `references/examples.md`，快速生成服务骨架与 shutdown 方案。
3. 进入实现前先确认健康检查、日志字段、错误语义与退出顺序。
