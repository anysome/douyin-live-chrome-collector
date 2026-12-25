---
name: go-scheduler-worker
description: Go 调度与后台任务模板。覆盖 cron、worker pool、任务编排、幂等、重试、超时、优先级、补偿、优雅停机与运维观测。当用户提到 Go 定时任务、scheduler、后台 worker、任务队列、cron job、异步任务、补偿任务、优雅停机时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Scheduler Worker

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 定时调度 | cron、定时任务、周期同步 | 设计稳定的触发、重试与运行时控制 |
| 后台执行 | worker、job、queue、消费 | 组织并发、背压、幂等与失败补偿 |
| 混合编排 | scheduler + worker、批处理 | 打通定时触发、任务投递与异步处理链 |
| 事件协同 | publish、subscribe、异步事件 | 用事件总线解耦调度触发与下游处理 |
| 运维治理 | graceful shutdown、监控、补跑 | 保证任务可观测、可暂停、可恢复、可止血 |

## darkit 复用路由（决策关键词）

先按场景一句话定位，命中即优先联动对应 darkit skill，不重复造控制面；完整触发条件与接线核对见 [references/task-patterns.md](references/task-patterns.md)：

- **运行时可控调度**（需要 `RunNow`/`Update`/`Pause`/`Resume`/`StopGracefully`、history/monitor/dashboard、失败熔断、`JobRegistry`）→ `skills/darkit/cron/SKILL.md`；只是接入或排障也直接读它，别重写控制面
- **结果 fan-out / 事件解耦**（一次触发驱动多下游：通知、审计、缓存刷新，需要 topic/filter/middleware/`Pipe[T]`）→ `skills/darkit/eventbus/SKILL.md`
- **未绑 darkit / 通用取舍**（在 `time.Ticker`、cron、queue、worker pool 间选型，或先梳理任务模型再决定是否接入）→ 本 skill

## 核心原则

```yaml
任务模型: 先区分触发器/载荷/执行器/结果处理；定时任务≠后台任务，边界要清楚
可靠性: 每个 job 要有幂等键/超时/重试/失败去向；失败补偿优先设计，补跑不能事后再补
并发控制: 并发度/队列长度/背压/优先级显式约束；shutdown 先停接流再等在途收敛
复用优先: 能落到 darkit/cron 就不重写控制面；需异步事件解耦时优先联动 darkit/eventbus
```

## Go 版本注意

- **Go 1.22+**：`time.Duration` 字面量可直接相加（`3*time.Second + 500*time.Millisecond`）
- **Go 1.21+**：`log/slog` 替代 `log.Println` 写 job 事件（`slog.Int("retry", n)` / `slog.Duration("elapsed", d)`）
- **Go 1.20+**：`context.WithCancelCause` 让 cron 取消时记录原因（"SIGTERM" / "manually paused"）

## 协同技能

- `go-concurrency`：worker pool、goroutine 生命周期、背压
- `go-context`：job timeout、cancel 传播、shutdown 信号
- `go-error-handling`：job 错误处理、重试、补偿策略

## 标准 workflow

```text
1. 判断任务属于定时触发、后台消费、批处理还是事件驱动
2. 先决定直接复用 darkit/cron / darkit/eventbus，还是走通用 Go 设计
3. 定义 job schema：输入、幂等键、超时、重试、状态流转、补偿方式
4. 设计执行模型：queue、worker 数、并发限制、优先级、背压、死信
5. 设计 shutdown、补跑、观测与告警：lag、失败率、耗时、积压、跳过次数
6. 验证 happy path、重复执行、超时、panic、暂停恢复与重启恢复
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。darkit 生态路由的完整触发条件与任务模型深入拆分见 [references/task-patterns.md](references/task-patterns.md)。

## 设计拆分

### 1. 任务与触发源

先回答：任务是固定周期 / 延迟执行 / 手动触发 / 队列消费还是混合形态；输入是否可序列化、是否需要幂等键或去重窗口；结果是落库 / 发通知 / 发事件还是驱动下游编排；失败后立即重试 / 延迟重试 / 人工补跑还是进死信补偿表。详见 [references/task-patterns.md](references/task-patterns.md)。

### 2. 执行模型与并发

至少明确：是否需要单 flight / 防重入 / 分片 / 租约锁；worker 数、队列长度、拉取间隔、每批大小与 backpressure；单任务 timeout、全链路 deadline 与 cancel 传播；panic recovery、重试上限、指数退避与 poison message 处理。

> darkit 分层判定直接沿用顶部「darkit 复用路由」的决策关键词，完整判定清单见 [references/task-patterns.md](references/task-patterns.md)。

### 3. 运维与优雅停机

重点：服务关闭先停收新任务再等在途收敛或超时；是否支持 checkpoint / lease / 心跳 / 重启恢复 / 重复执行检测；是否暴露执行次数、失败率、重试次数、积压、延迟、跳过次数；是否需要补跑入口、人工 rerun、禁用与灰度启用。

## 检查清单

- [ ] 已判断该任务应直接复用 `darkit/cron`、联动 `darkit/eventbus`，还是走通用 Go 方案
- [ ] 任务输入、幂等键、状态流转、超时与重试策略已定义
- [ ] 并发度、队列长度、优先级、背压与 shutdown 语义已明确
- [ ] 失败补偿、死信 / 跳过 / 人工补跑路径已设计
- [ ] 指标、日志字段（详见 `go-observability`）、告警阈值与运维入口已说明
- [ ] 已覆盖重复触发、panic、超时、暂停恢复、重启恢复验证

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 用定时任务偷偷跑长事务 | 发布卡死、失败难补偿 | 将触发与执行拆开，任务异步化 |
| 只有 cron 表达式，没有幂等键 | 重复执行造成脏写 | 明确幂等键与去重窗口 |
| worker 只加并发不做背压 | 积压外溢、下游雪崩 | 明确队列长度、拒绝策略与限流 |
| shutdown 直接退出 | 在途任务中断、状态漂移 | 先停接流，再等待收敛或优雅超时 |
| 已在用 darkit/cron 还重写控制逻辑 / 事件型任务硬耦合 handler | 重复造轮子、扩展脆弱 | 联动 `skills/darkit/cron/SKILL.md` 或 `darkit/eventbus/SKILL.md` |

## 输出模板

```text
【任务类型】scheduler / worker / queue / event-driven
【复用决策】direct darkit/cron | darkit/eventbus | generic Go
【任务模型】输入 / 幂等键 / timeout / retry / 补偿
【执行模型】queue / worker / concurrency / backpressure / shutdown
【运维】metrics / 日志（字段见 `go-observability`）/ 告警 / rerun / pause-resume
【验证】happy path + duplicate + timeout + panic + restart recovery
```
