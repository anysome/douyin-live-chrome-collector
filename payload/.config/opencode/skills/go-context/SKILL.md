---
name: go-context
description: Go Context 模板。覆盖 context 传播、deadline、cancel、value、timeout cascade、goroutine 安全与请求链路追踪。当用户提到 Go context、context cancel、deadline、timeout、context value、context 传播时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Context

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 超时控制 | timeout、deadline、WithTimeout | 为操作设置时间边界 |
| 取消传播 | cancel、WithCancel、goroutine | 优雅取消正在进行的操作 |
| 链路追踪 | traceID、requestID、WithValue | 传递请求范围元数据 |
| 值传递 | user、tenant、locale、auth | 传递请求 scoped 值 |

## 核心原则

```yaml
传播:
  - context 作为第一个参数从最外层显式传入
  - 不存储 context，不作为结构体字段
超时:
  - 所有外部调用都要有 timeout，预留余量不直接用总预算
  - 调用链 timeout 逐层递减
取消:
  - 创建 goroutine 时传递可取消的 context，取消后立即退出
  - 不要忽略 <-ctx.Done()
值传递:
  - 仅用于请求范围数据，不用作可选参数或函数参数
  - key 使用自定义类型，避免冲突
```

## Go 版本注意

- **Go 1.21+**：`log/slog` 可通过 `slog.NewLogLogger` 接入 context 派生的 logger；与 `go-observability` 协同
- **Go 1.20+**：`context.WithCancelCause` / `context.Cause` 传递取消原因；`ctx.Err()` 只返回字符串，`context.Cause(ctx)` 返回真正的 error
- **Go 1.18+**：泛型可用，但 context API 仍是非泛型（按设计：context 是接口，不是数据结构）

## 协同技能

- `go-concurrency`：goroutine 取消传播、WaitGroup 与 context 结合
- `go-http-service`：HTTP request context 透传、server timeout
- `go-grpc-service`：gRPC deadline 传播、metadata 中的 traceID
- `go-error-handling`：context cancel 导致的错误判断与包装

## 标准 workflow

```text
1. 明确 context 生命周期：请求、后台任务、长连接
2. 选类型（Background/WithCancel/WithTimeout/WithValue）+ 定 timeout 预算分配
3. 设计取消策略：何时取消、取消后如何清理
4. 决定值传递内容：traceID、userID、tenant 等
5. 验证超时、取消、值传递的正确性
```

## 示例与参考

- 三块正误代码模式（Timeout 预算 / 取消传播 / Value 传递）见 [references/patterns.md](references/patterns.md)
- 典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)

## 设计拆分

### 1. Context 类型选择

| 类型 | 用途 | 生命周期 |
|------|------|----------|
| `context.Background()` | 主入口、初始化 | 进程级 |
| `context.TODO()` | 未确定时占位 | 临时 |
| `context.WithCancel` | 可手动取消 | 显式调用 cancel |
| `context.WithTimeout` / `WithDeadline` | 超时/指定时间点自动取消 | 到期或 cancel |
| `context.WithValue` | 传递请求 scoped 值 | 同请求 |

### 2. 三块先问清楚（正误代码见 patterns.md）

- **Timeout 预算（§1）**：总预算如何分配、是否逐层递减、每个 cancel 是否 `defer` 防泄漏、子操作是否误用总预算
- **取消传播（§2）**：goroutine 是否 `select` 监听 `<-ctx.Done()`、取消后是否立即退出、是否需 `WithCancelCause` 传原因
- **Value 传递（§3）**：key 是否用自定义类型、传的是否请求范围数据、有没有把可选参数越界塞进 context

## 检查清单

- [ ] context 作为函数第一个参数，不存储在结构体中
- [ ] 所有外部调用都有 timeout/deadline，预算逐层递减不重复分配
- [ ] goroutine 监听 ctx.Done()，可立即退出
- [ ] value key 使用自定义类型，避免冲突
- [ ] 取消后资源正确释放（连接、文件、goroutine）

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 结构体存储 context | 生命周期混乱 | 显式传递 context |
| 子操作用总预算 timeout | 超时失效、资源泄漏 | 逐层递减分配 |
| goroutine 不监听 context | 无法取消、泄漏 | select ctx.Done() |
| 用 string 做 context key | 冲突、意外覆盖 | 自定义类型 key |
| 用 context 传可选参数 / 取消后不清理资源 | API 不清晰、连接泄漏 | 改用函数参数；defer cleanup + ctx.Done() |

## 输出模板

```text
【生命周期】request / background / long-running
【类型】Background / WithCancel / WithTimeout / WithValue
【预算】总 timeout + 子操作分配
【取消】触发条件 + 清理逻辑
【值传递】traceID / userID / tenant 等
【验证】超时生效 / 取消传播 / 资源释放
```
