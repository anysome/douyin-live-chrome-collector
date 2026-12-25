# Go Scheduler Worker Skill

## 模块名称与定位

`go-scheduler-worker` 是面向 Go 项目定时调度、后台 worker、批处理与异步任务编排的 skill。

## 存在理由

Go 项目里的任务系统最容易在三个地方失控：触发与执行混在一起、失败无法补偿、发布时无法优雅收敛。该 skill 用统一骨架约束 scheduler、worker、queue、幂等、重试、shutdown 与观测面。

## 核心职责

- 判断当前任务应直接复用 `darkit/cron`，还是先走通用 Go 方案
- 梳理 scheduler、worker、queue、event-driven 的边界
- 统一幂等、超时、重试、背压、补偿与 graceful shutdown 设计
- 在异步 fan-out 场景中提示联动 `skills/darkit/eventbus/SKILL.md`

## 快速使用

1. 先在 `SKILL.md` 中判断当前需求属于定时调度、后台 worker，还是事件驱动编排。
2. 如果项目已使用 `github.com/darkit/cron`，优先转向 `skills/darkit/cron/SKILL.md` 与 `skills/darkit/cron/references/quickstart.md`。
3. 如果任务结果要异步广播给多个处理器，联动 `skills/darkit/eventbus/SKILL.md`。
4. 最后读取 `references/examples.md`，复用任务模型、并发、补偿与 shutdown 输出骨架。
