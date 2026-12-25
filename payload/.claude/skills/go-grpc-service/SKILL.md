---
name: go-grpc-service
description: Go gRPC 服务模板。覆盖 proto 设计、handler/service 拆分、interceptor、metadata、deadline、错误码、streaming 与 health check。当用户提到 Go gRPC、proto、interceptor、metadata、deadline、streaming、health check 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go gRPC Service

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 服务设计 | gRPC、proto、service | 定义稳定接口与消息契约 |
| 中间件治理 | interceptor、metadata、auth | 统一鉴权、日志、tracing、限流（日志字段由 `go-observability` 约束）|
| 调用可靠性 | deadline、retry、status code | 保持超时、错误码与失败语义稳定 |
| 长连接场景 | stream、bidirectional、health | 处理 streaming 与服务可用性 |

## 核心原则

```yaml
契约:
  - proto 字段演进向后兼容，status code 语义稳定，metadata 键值约定明确
边界:
  - handler 协议适配、service 业务规则、interceptor 横切关注点，三层不越界
可靠性:
  - 所有调用都要有 deadline
  - streaming 明确背压与关闭条件，health check / readiness 不能后补
```

## Go 版本注意

- **Go 1.21+**：interceptor 的 `logging` 字段统一走 `log/slog`，与 `go-observability` 协同
- **Go 1.20+**：`context.WithCancelCause` / `context.Cause` 在取消时携带并读取真实原因（`codes.Canceled`）

## 协同技能

- `go-context`：gRPC deadline 传播、metadata 透传
- `go-error-handling`：gRPC status code 映射、错误包装
- `go-observability`：grpc metrics、distributed tracing
- `go-microservice-resilience`：deadline budget、retry、breaker

## 标准 workflow

```text
1. 明确服务边界、proto 消息与 RPC 类型
2. 设计 handler / service / repository 分层，定义 interceptor 链
3. 统一 metadata、deadline、错误码与重试语义
4. 区分 unary / streaming 行为与关闭条件
5. 补 health check、reflection、灰度与回归验证
```

## 示例与参考

触发语句、推荐输入、输出骨架、常见误区见 [references/examples.md](references/examples.md)；分层表、interceptor 链顺序、错误码映射表、metadata 键约定见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. Proto 与契约设计

先回答：

- RPC 是 unary、server stream、client stream 还是 bidi stream
- message 字段是否预留向后兼容空间
- 是否需要 `oneof`、分页 token、幂等请求 ID
- 是否暴露内部枚举或数据库字段语义

### 2. Handler / Service / Interceptor

分层职责表与 interceptor 链顺序见 [references/patterns.md](references/patterns.md)。核心边界：handler 只做协议转换，service 承载业务规则，interceptor 处理横切关注点，三层互不越界。

### 3. Deadline、Metadata 与错误码

至少明确（错误码映射表、metadata 键约定见 patterns.md）：

- 调用方默认 deadline 与超时边界
- metadata 中 trace / auth / tenant / locale 等键约定
- status code 映射是否覆盖参数、鉴权、前置条件、超时等语义
- 重试只对可重试错误与幂等 RPC 生效

### 4. Streaming 与 Health

重点考虑：

- stream 何时建立、结束、半关闭，消息积压时如何背压与断开
- server 是否提供 `grpc.health.v1.Health`，readiness / liveness 与业务依赖的关系

## 检查清单

- [ ] proto、字段演进与 RPC 类型已明确
- [ ] handler / service / interceptor 边界已定义
- [ ] metadata、deadline、错误码语义已固定
- [ ] streaming 关闭条件与背压策略已说明
- [ ] health check、recovery、trace / log / metrics 已补齐（log 字段见 `go-observability`）
- [ ] 幂等、重试与回归验证范围已明确

## 常见病灶

handler 过厚、deadline 缺失、metadata 乱用、streaming 无关闭语义等典型病灶与修正方式见 [references/patterns.md](references/patterns.md)。

## 输出模板

```text
【服务】proto + RPC 类型 + 兼容约束
【分层】handler / service / interceptor
【可靠性】deadline / status code / retry
【运行性】streaming / health / recovery
【验证】happy path + timeout + auth + stream close
```
