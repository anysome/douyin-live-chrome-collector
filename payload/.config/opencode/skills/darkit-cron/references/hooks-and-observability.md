# 事件钩子、panic 恢复与监控

## Cron 构造 Option 一览

```go
cron.New(
	cron.WithLogger(logger),                 // 自定义 Logger（接口见源码）
	cron.WithContext(ctx),                    // 根 context，取消即停整个调度器
	cron.WithHistoryRecorder(recorder),       // 执行历史（见 history.md）
	cron.WithEventHook(hook),                 // 任务事件回调
	cron.WithPanicHandler(handler),           // 自定义 panic 处理
)
```

## 事件钩子（WithEventHook）

```go
type EventHook func(Event)
type Event struct {
	TaskID   string
	Start    time.Time
	End      time.Time     // 零值表示这是"开始"事件
	Success  bool
	Error    string
	Retries  int
	Duration time.Duration
}
```

每个任务执行触发两次钩子：开始（`End.IsZero()`）与结束。内置便捷钩子：

```go
cron.NewEventLoggerHook(logger)   // 仅在结束时打日志
cron.NewEventChannelHook(ch)      // 把 Event 推到 chan（满则丢弃，非阻塞）
```

**钩子编写铁律**（见 SKILL.md 坑 #2）：

- 钩子 panic 已被隔离：只记录、不打崩进程、不影响任务统计与历史。但那次钩子的副作用会丢失，别把关键逻辑只放钩子里。
- 用 `NewEventChannelHook(ch)` 时，**任务仍可能触发期间不要 `close(ch)`**：向已关闭 channel 发送会 panic（虽被兜底但丢事件）。正确做法是先停调度器再关 channel。
- 钩子应快速返回，别在钩子里做重 IO/阻塞——它在执行收尾路径上同步调用。

## panic 恢复（WithPanicHandler）

```go
type PanicHandler interface {
	HandlePanic(taskID string, panicValue any, stack []byte)
}
c := cron.New(cron.WithPanicHandler(cron.NewDefaultPanicHandler(logger)))
```

任务 handler、事件钩子、异步执行路径的 panic 都会被 recover 并交给 PanicHandler（未设则用默认处理器打日志）。同步与异步任务的 panic 语义一致，均不会逃逸打崩进程。

`cron.SafeCall(taskID, fn, handler)` 可复用为通用的「带 recover 执行」工具。

## 监控统计

```go
stats, ok := c.GetStats("report")   // *Stats：运行次数、成功/失败、时长、是否运行中等
all := c.GetAllStats()              // map[string]*Stats
```

统计快照是拷贝，可安全并发读取。任务的 `Labels`（JobOptions）会带入统计与 dashboard，便于分组过滤。
