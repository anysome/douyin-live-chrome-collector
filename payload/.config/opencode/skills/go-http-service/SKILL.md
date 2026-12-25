---
name: go-http-service
description: Go HTTP 服务开发模板。覆盖标准库 net/http、路由组织、middleware、context、graceful shutdown、配置管理与错误处理。当用户提到 Go API、net/http、handler、middleware、context、graceful shutdown、HTTP 服务时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go HTTP Service

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 新建服务 | Go API、net/http、server | 快速搭起可上线的 HTTP 服务骨架 |
| 路由与 middleware | handler、middleware、router | 统一请求链路、超时、日志与恢复策略 |
| 生命周期治理 | startup、shutdown、graceful | 保证服务启动、退出、资源释放有序 |
| 错误与配置 | config、timeout、error handling | 稳定约束配置读取、错误语义与超时边界 |

## 核心原则

```yaml
边界:
  - handler 只做解析、校验、调用与响应
  - service 收敛业务逻辑与超时边界
  - infrastructure 负责配置、server、storage、依赖初始化
可靠性:
  - 所有外部调用都要有 context 与 timeout
  - graceful shutdown 必须显式处理
  - 错误响应与日志字段要统一（详见 `go-observability`）
可维护性:
  - 用标准库先站稳，再决定是否引入框架
  - middleware 顺序要稳定可解释
  - 配置项要可追踪且有默认值策略
```

## 协同技能

- `go-context`：HTTP request context 透传、server/client timeout
- `go-error-handling`：HTTP 错误响应语义、错误包装与判断
- `go-observability`：metrics、tracing、request logging
- `go-microservice-resilience`：timeout、retry、circuit breaker、rate limit

## 标准 workflow

```text
1. 明确服务职责、路由边界与依赖项
2. 设计 server / handler / service / storage 结构
3. 定义配置、超时、日志、健康检查与优雅退出策略
4. 先搭基础路由，再补 middleware 与依赖初始化
5. 统一错误语义、日志字段、request id 与超时控制（日志字段由 `go-observability` 统一约束）
6. 验证启动、处理、关闭、超时、异常恢复路径
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。服务骨架、Go 1.22 路由代码、生命周期、错误码映射与配置清单见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 服务骨架

四层职责：`main`（配置/依赖/启停）、`handler`（解析/响应）、`service`（业务/超时边界）、`store/client`（外部依赖封装）。分层细节见 patterns.md。

### 2. 路由与 middleware

- 健康检查先立：`/healthz`、`/readyz`
- 通用 middleware 顺序固定：request id、logging、recover、timeout、auth
- 资源路由按业务聚合，不散落在 `main`
- `context.Context` 全链路透传，禁止偷开无控 goroutine
- Go 1.22+ `ServeMux` 已支持 `方法 + {路径变量}`，代码见 patterns.md

### 3. Server 生命周期

- 四个 timeout 齐全：`ReadHeaderTimeout` / `ReadTimeout` / `WriteTimeout` / `IdleTimeout`
- `Server.Shutdown(ctx)` 带超时窗口，监听 `SIGINT` / `SIGTERM`
- 关闭顺序：停止接流 → 等待进行中请求 → 释放依赖

### 4. 错误与配置

- 错误码统一映射（400/401/403/404/409/500），对照表见 patterns.md
- 配置至少覆盖：监听地址端口、超时项、下游依赖、日志级别、环境默认值

## 检查清单

- [ ] 路由、handler、service、依赖边界已明确
- [ ] middleware 顺序、用途与副作用已定义
- [ ] 所有外部调用都带 context 与 timeout
- [ ] graceful shutdown 与信号处理已设计
- [ ] 错误响应、日志字段、配置项已统一（日志字段约束见 `go-observability`）
- [ ] 健康检查、ready check、关键路径验证已覆盖

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 在 handler 堆业务逻辑 | 难测且边界混乱 | 下沉 service |
| 没有 timeout | 请求悬挂与资源泄漏 | 在 server 与 client 两侧显式设置 |
| goroutine 脱离 request context | 关闭不干净、任务悬空 | 显式透传 context 或用后台任务系统 |
| 只处理启动不处理退出 | 发布时丢请求 | 实现 graceful shutdown |

## 输出模板

```text
【服务骨架】main / handler / service / store
【路由】资源路径 + middleware 顺序
【超时】server timeout + downstream timeout
【退出】signal + shutdown window + cleanup order
【验证】启动 / 正常请求 / 超时 / 异常 / 优雅退出
```
