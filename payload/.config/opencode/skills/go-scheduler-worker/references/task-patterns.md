# darkit 生态路由与任务模式详解 · Scheduler Worker

> SKILL.md 已给出一句话决策关键词。本文件展开**每条 darkit 路由的触发条件、核对清单**，以及任务模型的深入拆分。需要深入时再读。

## 何时直接用 `darkit/cron`

当项目已经使用 `github.com/darkit/cron`，或需求明确包含以下任一能力时，优先联动 `skills/darkit/cron/SKILL.md`：

- 需要 `RunNow`、`Update`、`Pause`、`Resume`、`StopGracefully` 这类运行时控制
- 需要 `history`、`monitor`、`dashboard`、事件钩子、失败熔断、`MisfirePolicy`
- 需要 `Job` / `RegisteredJob` / `JobRegistry` 这种可运维的任务注册模型
- 需要快速落地调度中心，而不是从零拼接 `cron`、状态记录与控制面
- 任务生命周期需要在线控制与运维可视化
- 任务定义会频繁调整，且需要 `Update` / `Pause` / `Resume`
- 需要持久化历史、统计、Hook 与 dashboard
- 当前团队已经在其他服务里复用 `darkit/cron`

如果只是接入或排障 `darkit/cron`，不要重复造轮子，直接继续读取：

- `skills/darkit/cron/SKILL.md`
- `skills/darkit/cron/references/quickstart.md`

## 何时联动 `darkit/eventbus`

当任务不是"单机定时执行就结束"，而是需要把结果异步广播给多个处理器时，联动 `skills/darkit/eventbus/SKILL.md`：

- scheduler 触发后要 fan-out 给多个 worker / handler
- worker 成功或失败后要发布领域事件
- 需要 topic、filter、middleware、tracer 或 `Pipe[T]` 这类事件流抽象
- 需要让定时任务、后台任务、通知与审计解耦
- 同一任务结果要驱动多个下游，例如通知、审计、缓存刷新
- 希望把同步 handler 拆成可组合的 topic / middleware / filter 流水线

## 何时走通用 Go skill

当项目尚未绑定 `darkit` 生态，或当前任务重点是通用 Go 设计取舍时，使用本 skill：

- 需要在 `time.Ticker`、cron、任务队列、worker pool 之间做方案选择
- 需要先梳理任务模型、幂等键、并发度、重试、背压与 shutdown 语义
- 需要给现有项目补调度 / worker 架构，而不是指定某个现成库
- 需要为后续是否接入 `darkit/cron` 或事件总线做前置设计

## 任务与触发源

先回答：

- 任务是固定周期、延迟执行、手动触发、队列消费，还是混合形态
- 任务输入是否可序列化，是否需要幂等键或去重窗口
- 任务执行结果是落库、发通知、发布事件，还是驱动下游编排
- 失败后是立即重试、延迟重试、人工补跑，还是进入死信 / 补偿表

## 执行模型与并发

至少明确：

- 是否需要单 flight、防重入、分片执行或租约锁
- worker 数、队列长度、拉取间隔、每批大小与 backpressure 策略
- 单任务 timeout、全链路 deadline 与 cancel 传播
- panic recovery、重试上限、指数退避与 poison message 处理

## 运维与优雅停机

重点考虑：

- 服务关闭时先停止接收新任务，再等待在途任务或触发超时收敛
- 是否支持 checkpoint、lease、心跳、重启恢复或重复执行检测
- 是否需要暴露运行指标：执行次数、失败率、重试次数、积压、延迟、跳过次数
- 是否需要补跑入口、人工 rerun、任务禁用与灰度启用
