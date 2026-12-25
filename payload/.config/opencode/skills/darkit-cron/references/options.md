# JobOptions：任务行为配置

每个注册方法末尾接 `opts ...JobOptions`。字段：

```go
type JobOptions struct {
	Timeout       time.Duration     // 单次执行超时，0 表示不限
	MaxRetries    int               // 最大重试次数；-1 无限重试，0 不重试
	RetryInterval time.Duration     // 重试间隔，0 表示立即重试
	Async         bool              // true=每次触发在独立 goroutine 执行（并发/不阻塞）
	MaxConcurrent int               // 最大并发执行数；>0 时超限的触发被跳过
	MisfirePolicy MisfirePolicy     // 错过触发点的补偿策略
	MaxCatchUp    int               // MisfireCatchUp 的最大补跑次数，0=默认 5
	FailThreshold int               // 连续失败阈值，达到即自动暂停（熔断）
	FailWindow    time.Duration     // 统计失败的时间窗口，0=不限窗口
	PauseDuration time.Duration     // 熔断后自动暂停时长
	StartAt       time.Time         // 首次执行时间，零值=默认首次调度
	MaxRuns       int               // 最大计划执行次数，0=不限
	Labels        map[string]string // 任务标签元数据（用于监控/dashboard）
}
```

## 超时（Timeout）—— 重要语义

超时通过「在独立 goroutine 里跑 handler + `select` 等待 ctx.Done 或完成」实现。**超时后调度侧返回并进入重试/收尾，但那个跑 handler 的 goroutine 不会被强杀**——Go 无法强制中断 goroutine。

后果：**不响应 ctx 的 handler 超时后仍在后台运行**；若同时 `MaxRetries>0`，每次超时重试都会再起一个 goroutine，同一任务堆积多个「孤儿」执行。

对策：handler 内主动检查 `ctx.Done()`（轮询/传递 ctx 给下游 IO），使超时能真正中止工作。

## 重试

- `MaxRetries`：失败后重试次数。`-1` 无限、`0` 不重试。
- `RetryInterval`：重试间隔。每次 attempt 使用独立的超时 ctx，前次取消不污染后续。
- handler 返回非 nil error（或 panic，panic 会被 recover 并计为失败）触发重试。

## 并发（Async + MaxConcurrent）

- 默认 `Async:false`：同步内联执行，会占住该任务的调度 goroutine 直到本次跑完。
- `Async:true`：每次触发 `go run()`，不阻塞后续触发判断。
- `MaxConcurrent > 0`：并发执行数上限，超限的触发**被直接跳过**（记 skip），不排队。
- `MaxConcurrent = 0`：不限并发。

## Misfire 策略

调度器停顿/负载导致错过触发点后的补偿方式（`MisfirePolicy`，配合 `MaxCatchUp`）。默认策略下不追补；`CatchUp` 类策略会补跑最多 `MaxCatchUp` 次（0 视为 5）。具体枚举值到 workspace 搜 `type MisfirePolicy`。

## 失败熔断（FailThreshold / FailWindow / PauseDuration）

连续失败达到 `FailThreshold`（可选在 `FailWindow` 窗口内统计）即自动 `Pause`，暂停 `PauseDuration` 后自动恢复。熔断触发会立即唤醒任务循环使暂停即时生效。

## 起始与限次（StartAt / MaxRuns）

- `StartAt`：首次执行时间。零值走默认首次调度。
- `MaxRuns`：最大计划执行次数，跑满后任务自动过期并被移除。也可用 `ScheduleLimited*` 系列方法表达。
