---
name: go-concurrency
description: Go 并发开发模板。覆盖 goroutine、channel、context cancel、worker pool、fan-in/fan-out、sync、并发陷阱与泄漏排查。当用户提到 Go 并发、goroutine、channel、worker pool、context cancel、死锁、数据竞争、泄漏时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Concurrency

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 并发建模 | goroutine、channel、pipeline | 选对并发结构，避免乱起 goroutine |
| 协作控制 | context、cancel、timeout、WaitGroup | 保证退出、取消与回收有序 |
| 吞吐提升 | worker pool、fan-out、fan-in | 提高并行度但不打爆资源 |
| 故障排查 | deadlock、race、leak、阻塞 | 快速定位并发病灶 |

## 核心原则

```yaml
收敛:
  - 每个 goroutine 都要知道何时退出
  - channel 只承载明确的生产者/消费者语义，context 用于取消/超时/链路控制
安全:
  - 共享状态优先消除，再考虑加锁；锁的持有范围要短
  - 不在未知情况下关闭别人创建的 channel
效率:
  - 先测瓶颈再加并发；并发数受 CPU、IO、下游容量约束
  - worker pool 先有背压，再谈吞吐
```

## 标准 workflow

```text
1. 明确任务是 CPU bound、IO bound 还是混合型
2. 确定并发模型：pipeline / worker pool / fan-out / fan-in / actor-like
3. 定义 goroutine 生命周期、取消路径与 channel 所有权
4. 补 context、WaitGroup、错误传播与结果收敛
5. 用 race、pprof、阻塞现象验证没有死锁、泄漏与争用放大
```

## 示例与参考

触发语句、推荐输入、输出骨架、常见误区见 [references/examples.md](references/examples.md)；并发工具表、模型选型、channel 关闭铁律见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 先判模型

- CPU 密集：并发数通常不超过核心数附近
- IO 密集：重点看下游限额、连接数与 timeout
- 流水线：适合分阶段处理与回压传播
- 批处理：适合 worker pool + result collector

### 2. 生命周期约束

至少明确：

- 谁创建 goroutine，谁负责 cancel
- 谁负责关闭 channel，谁负责收敛 error / result
- 超时或上游失败后如何停机

### 3. 常见工具

`context` / `WaitGroup` / `channel` / `Mutex` / `errgroup` / `semaphore` 等工具的作用与禁忌见 [references/patterns.md](references/patterns.md)。选型口诀：能消除共享状态就不加锁，能用消息传递就不共享。

### 4. 排障优先级

优先怀疑：

- goroutine 泄漏、channel 永久阻塞
- 锁竞争与热点临界区、race 导致的偶发错乱
- worker pool 开太大把 DB / RPC 打爆

## Go 版本注意

- **Go 1.22+**：for-loop 变量每轮迭代独立，闭包直接捕获即可，无需临时变量 `v := v`
- **Go 1.21+**：`sync.OnceValue` / `sync.OnceFunc` 惰性初始化；**Go 1.20+**：`context.WithCancelCause` / `context.Cause` 传递取消原因

## 协同技能

- `go-context`：goroutine 取消传播、timeout cascade
- `go-error-handling`：并发任务的错误聚合（errgroup、errors.Join）
- `go-observability`：goroutine 数、阻塞 profile、锁竞争 metrics

## 检查清单

- [ ] goroutine 的创建、退出、cancel 路径已明确
- [ ] channel 所有权、关闭者与缓冲策略已定义
- [ ] 共享状态是否能改为消息传递已评估
- [ ] 并发度与下游容量、timeout、背压已对齐
- [ ] race / block / leak 验证方式已定义，出错/超时/上游退出后的收敛路径可执行

## 常见病灶

goroutine 只启动不回收、多方都可能 close channel、共享 map 无保护、并发数按感觉拍、for-loop 变量共享（Go < 1.22）等典型病灶与修正方式见 [references/patterns.md](references/patterns.md)。

## 输出模板

```text
【模型】pipeline / worker pool / fan-out / fan-in
【生命周期】goroutine 创建者 + cancel + close owner
【约束】并发数 / timeout / 背压 / 下游限额
【风险】race / deadlock / leak / contention
【验证】race + timeout + leak + benchmark
```
