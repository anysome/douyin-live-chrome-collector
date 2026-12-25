---
name: darkit-cron
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/cron` — a Go cron/scheduled-task library with runtime control, retries, timeouts, concurrency limits, misfire policies, failure fuses, execution history, event hooks and an optional HTTP dashboard. Triggers on: building scheduled jobs, `cron.New`/`Schedule`/`ScheduleJob`/`RunNow`/`Update`/`Pause`/`Resume`/`StopGracefully`, cron expressions or `@every`/EverySecond..EveryMonth constants, JobOptions (Async, MaxConcurrent, MaxRuns, StartAt, MaxRetries, Timeout, MisfirePolicy, FailThreshold), Job/JobRegistry composition, execution history persistence (`history.Recorder`/QueryHistory), event hooks (`WithEventHook`), panic recovery (`WithPanicHandler`), or the dashboard subpackage (`github.com/darkit/cron/dashboard`). Use it even when the user just says 'schedule a Go task', 'run this every N minutes', 'add retries/timeout to a job', or names the module without spelling out the API."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-cron

本 Skill 是 `github.com/darkit/cron` 的 **接入入口法阵**，不是全文 API 手册：

- 先帮你判断任务落在哪条能力链
- 只加载当前任务最小必要的 `references/` 文档
- 直接给可复制的上手模板（`assets/examples/`）
- 提前挡掉几个真实存在、极易踩的坑（事件钩子 panic、异步任务与 ctx、dashboard 默认无鉴权）

模块定位：带**运行时控制**的 Go 定时任务调度器。一个 `Cron` 实例管理多个任务，每个任务按 cron 表达式或 `@every` 触发，支持重试/超时/并发限制/misfire 补偿/失败熔断/执行历史/事件钩子，另有独立的 HTTP dashboard 子模块。

## 何时触发

任务涉及以下任一场景即使用：

- 基于 `github.com/darkit/cron` 新建或修改定时任务
- 用 `cron.New` / `Schedule` / `ScheduleJob` / `ScheduleOnceAt` / `ScheduleLimited` 注册任务
- 配置 cron 表达式、`@every`、`EverySecond`..`EveryMonth` 常量、时区
- 运行时控制：`RunNow` / `Update` / `Pause` / `Resume` / `PauseAll` / `ResumeAll` / `Remove` / `StopGracefully`
- 配置 `JobOptions`：超时、重试、异步、并发数、misfire 策略、失败熔断、最大次数、起始时间、标签
- 用 `Job` / `JobRegistry` / `RegisterJob` 组织任务
- 执行历史持久化（`history.Recorder`、`QueryHistory` / `CountHistory` / `CleanupHistory`）
- 事件钩子（`WithEventHook`）、panic 恢复（`WithPanicHandler`）、监控统计（`GetStats`）
- 集成或排查 `github.com/darkit/cron/dashboard`
- 为该模块写示例、文档、测试，或排查调度/重试/停止异常

## 默认工作方式

1. 先从**调用方视角**理解任务，而不是从内部实现展开
2. 优先读 `references/` 里最贴近任务的**一个**文件，别一次性全读
3. 优先复用 `assets/examples/` 的模板，而不是凭记忆临时写
4. 需要核对真实行为时，再到当前 workspace 搜 live code 与测试

## 最小心智模型

```
cron.New(opts...)  →  *Cron（中枢：持有任务表、监控、可选历史/钩子）
   .Schedule(id, expr, handler, JobOptions{...})   注册任务
   .Start()                                         启动调度循环
   .RunNow(id) / .Update(id,...) / .Pause(id) ...   运行时控制
   .StopGracefully(timeout)                         优雅停止（等在途执行）
```

一次触发的生命周期：

```
timer 到点 → executeTask
  → 并发闸门（MaxConcurrent，超限则跳过）
  → 同步内联 或 异步 go run()（Async）
  → runTaskWithRetry：按 MaxRetries/Timeout 执行，每次 attempt 独立超时 ctx
  → 事件钩子（start/end）+ 监控统计 + 历史记录（均已 panic 隔离）
  → 失败达 FailThreshold → 自动熔断暂停
```

## 30 秒上手

```go
package main

import (
	"context"
	"log"

	"github.com/darkit/cron"
)

func main() {
	c := cron.New()
	defer c.Close()

	// 每分钟执行；handler 接收 ctx，务必尊重 ctx.Done() 以支持超时/取消
	err := c.Schedule("report", cron.EveryMinute, func(ctx context.Context) {
		log.Println("generating report...")
	})
	if err != nil {
		log.Fatal(err)
	}

	if err := c.Start(); err != nil {
		log.Fatal(err)
	}
	defer c.StopGracefully(5 * time.Second)

	select {} // 实际项目里换成信号等待
}
```

完整可运行版本见 `assets/examples/basic.go`。

## 能力路由：先读哪个 reference

| 任务 | 读这个 |
|---|---|
| 注册任务的各种姿势（handler / Job / 一次性 / 限次 / 全局 JobRegistry）、cron 表达式格式 | `references/registration.md` |
| JobOptions 全字段：超时、重试、异步、并发、misfire、失败熔断、起始/限次 | `references/options.md` |
| 运行时控制：RunNow/Update/Pause/Resume/Remove/StopGracefully 的语义与并发安全 | `references/runtime-control.md` |
| 执行历史持久化、查询、清理、自定义 Recorder | `references/history.md` |
| 事件钩子、panic 恢复、监控统计 | `references/hooks-and-observability.md` |
| HTTP dashboard 接入（独立子模块）与**默认无鉴权**风险 | `references/dashboard.md` |

## 五个最容易踩的坑（务必先看）

1. **handler 必须尊重 `ctx`**：`Timeout` 的实现是在独立 goroutine 里跑 handler，超时后调度侧返回，但**不响应 ctx 的 handler 仍在后台运行**；叠加重试会堆积多个孤儿 goroutine。写 handler 时循环里检查 `ctx.Done()`。

2. **事件钩子里别 panic、别关 channel**：钩子 panic 现已被隔离（只记录、不崩溃、不影响统计），但那次钩子的副作用会丢失。用 `NewEventChannelHook` 时，**任务仍可能触发期间不要 `close` 该 channel**（向已关闭 channel 发送会 panic，虽被兜底但丢事件）。

3. **`Async: true` 才是并发**：默认同步执行（handler 在调度 goroutine 上内联跑，会阻塞该任务的下次触发判断）。要并发/不阻塞就设 `Async: true`，并配 `MaxConcurrent` 限流。

4. **永不触发的表达式会报错**：注册一个没有未来触发点的表达式（如指向过去的一次性时刻）会返回 `schedule already expired` 错误，而不是静默添加。

5. **dashboard 默认无鉴权且这是独立模块**：`github.com/darkit/cron/dashboard` 有自己的 `go.mod`。`NewServer(c, addr)` 不设 API Key 时，删除/触发/暂停任务等接口**无认证**——生产必须 `WithAPIKey(...)`，跨域必须 `WithAllowedOrigins(...)`。见 `references/dashboard.md`。

## 核对真实行为

拿不准签名或语义时，别猜，直接搜当前 workspace：

```bash
grep -rn 'func New\|func (c \*Cron)' cron.go       # 构造与公开方法
grep -rn 'func .*scheduler.*execute\|runTaskWithRetry' scheduler.go  # 执行内核
```

源码即真理源，示例/文档漂移时以 live code 为准。
