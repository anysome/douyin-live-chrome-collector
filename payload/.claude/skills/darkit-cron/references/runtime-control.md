# 运行时控制

`Cron` 的运行时方法都是并发安全的，可在 `Start()` 之后随时调用。

## 生命周期

```go
c.Start()                    // 启动调度循环（重复调用返回 "already running" 错误）
c.IsRunning() bool
c.Stop()                     // 立即停止调度循环（不等在途执行）
c.StopGracefully(timeout)    // 停止并等待在途执行完成，超时则提前返回
c.Close() error              // 停止并释放资源（幂等，defer 首选）
```

`Stop`/`StopGracefully` 之后可以再次 `Start()`（内部会重建 context 并按当前状态重算下次触发）。

## 单任务控制

```go
c.RunNow(id) error           // 立即额外触发一次（独立于调度计划）
c.Update(id, expr, opts...) error  // 改调度表达式/选项，立即重算下次触发
c.Pause(id) error            // 暂停（手动）
c.Resume(id) error           // 恢复
c.Remove(id) error           // 移除任务（取消其 ctx）
c.NextRun(id) (time.Time, error)
c.List() []string            // 所有任务 id
c.GetTask(id) (*TaskInfo, bool)
c.GetAllTasks() []*TaskInfo
```

## 批量控制

```go
c.PauseAll()
c.ResumeAll()
```

## 并发安全要点

- `RunNow` 与 `StopGracefully` 可安全并发调用：`RunNow` 触发的执行会被 `StopGracefully` 正确等待，不会遗漏，也不会触发 WaitGroup panic。
- `Update` 会立即唤醒任务循环重算下次触发点，并保护并发场景下不覆盖彼此的计划点。
- 暂停/恢复/更新/自动熔断都通过一个 wake 信号即时打断任务的休眠，无需等到下个 tick。

## 状态与统计

```go
c.GetStats(id) (*Stats, bool)         // 单任务：运行次数、成功/失败、时长等
c.GetAllStats() map[string]*Stats
```

Stats/TaskInfo 返回的是快照拷贝（map 字段如 Labels 已深拷贝），可安全读取，不会与内部状态共享引用。

## 常见误区

- `StopGracefully(0)` 表示无超时、一直等到所有在途执行结束。给一个合理超时避免被不响应 ctx 的任务无限拖住（并让任务尊重 ctx，见 `options.md`）。
- `Remove` 会取消任务 ctx（正在跑的执行会收到取消信号）；`MaxRuns` 跑满导致的自动过期，则会让最后一次在途执行**先跑完**再移除。
