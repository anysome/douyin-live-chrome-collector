---
name: go-microservice-resilience
description: Go 微服务韧性模板。覆盖 timeout、retry、circuit breaker、bulkhead、fallback、幂等、降级与故障传播控制。当用户提到 Go 微服务韧性、超时重试、熔断、隔舱、降级、故障传播时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Microservice Resilience

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 调用保护 | timeout、retry、deadline | 防止慢依赖拖垮请求链 |
| 故障隔离 | circuit breaker、bulkhead | 阻断故障传播与资源耗尽 |
| 降级兜底 | fallback、degrade、graceful degradation | 关键路径先活下来 |
| 一致性与幂等 | idempotency、duplicate request | 防止重试放大副作用 |

## 核心原则

```yaml
边界:
  - timeout 先于 retry；retry 只对可重试错误与幂等操作生效
  - 熔断与隔舱围绕下游依赖与资源池设计
韧性:
  - 先止血再恢复部分能力；降级要可观测、可回滚
  - 故障信号必须向上游明确传播
一致性:
  - 写操作先明确幂等策略，fallback 不能伪造成功
  - 批量失败要说明补偿与重放路径
```

## Go 版本注意

- **Go 1.20+**：`context.Cause(ctx)` 在熔断触发时区分真实错误（`context.DeadlineExceeded` vs 自定义 `ErrBreakerOpen`），供 retry 决策
- **Go 1.21+**：熔断与 retry 的 metrics/log 统一走 `log/slog`，与 `go-observability` 协同

## 协同技能

- `go-http-service`：HTTP client timeout、retry、breaker
- `go-grpc-service`：gRPC deadline、retry、status code 映射
- `go-error-handling`：错误分类（可重试/不可重试）、fallback 语义

## 标准 workflow

```text
1. 画出调用链、依赖图与关键用户路径
2. 定义 timeout budget、deadline 传递与重试边界
3. 为高风险下游补 circuit breaker / bulkhead / rate limit
4. 设计 fallback（只读 / 缓存 / 静态）与写路径幂等、去重、补偿策略
5. 验证单点故障、级联超时、部分失败与恢复路径
```

## 示例与参考

触发语句、推荐输入、输出骨架、常见误区见 [references/examples.md](references/examples.md)；降级类型表、timeout/retry/breaker 参数基线、熔断状态机见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. Timeout 与 Retry

至少明确（参数基线见 patterns.md）：

- 整体请求 budget 与每个下游调用 timeout 多大
- 哪些错误可重试，重试次数与退避策略如何
- 是否区分读请求与写请求

### 2. 熔断与隔舱

建议先回答：

- 熔断围绕哪个依赖或资源池
- 触发阈值、半开策略与恢复条件是什么
- 线程池 / 连接池 / goroutine 池如何隔离
- 峰值流量下是否需要 rate limit 或 shed load

### 3. 降级与 Fallback

优先区分只读降级、缓存兜底、静态兜底、快速失败四类，各自适用场景与风险见 [references/patterns.md](references/patterns.md)。核心：绝不伪造成功，下游彻底不可用时快速失败并向上游透传。

### 4. 幂等与故障传播

至少说明：

- 幂等键、去重窗口、唯一约束与部分失败时的补偿动作
- trace / metrics / log 如何标出故障传播来源
- 哪些错误要透传，哪些错误要包装

## 检查清单

- [ ] timeout budget 与 deadline 传递已定义
- [ ] retry 范围、次数、退避与幂等边界已明确
- [ ] circuit breaker / bulkhead / rate limit 策略已说明
- [ ] fallback / 降级路径与用户可见行为已定义，写路径幂等、补偿、去重策略已准备
- [ ] 故障演练与恢复验证路径可执行

## 常见病灶

没 timeout 直接重试、对写请求盲目重试、fallback 假装成功、熔断只配阈值不配恢复等典型病灶与修正方式见 [references/patterns.md](references/patterns.md)。

## 输出模板

```text
【调用链】关键依赖 + timeout budget
【保护】retry / breaker / bulkhead / rate limit
【降级】fallback / readonly / cache / fast-fail
【一致性】幂等键 + 补偿 + 去重窗口
【验证】单点故障 + 级联超时 + 恢复演练
```
