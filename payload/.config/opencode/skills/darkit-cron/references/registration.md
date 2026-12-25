# 任务注册

包 `github.com/darkit/cron`。构造：`c := cron.New(opts...)`（Option 见下）。

## 注册方法一览

所有方法签名末尾都接 `opts ...JobOptions`（见 `options.md`）。

| 方法 | 用途 |
|---|---|
| `c.Schedule(id, expr, handler func(ctx), opts...)` | 最常用：按表达式重复执行 handler |
| `c.ScheduleJob(id, expr, job Job, opts...)` | 用实现 `Job` 接口的对象 |
| `c.ScheduleJobByName(expr, job Job, opts...)` | id 取自 `job.Name()` |
| `c.ScheduleOnceAt(id, runAt time.Time, handler, opts...)` | 指定时刻执行一次 |
| `c.ScheduleJobOnceAt(id, runAt, job, opts...)` | 一次性 Job |
| `c.ScheduleLimited(id, expr, maxRuns, handler, opts...)` | 最多执行 maxRuns 次 |
| `c.ScheduleLimitedFrom(id, expr, startAt, maxRuns, handler, opts...)` | 从 startAt 起限次 |
| `c.ScheduleLimitedJob(id, expr, maxRuns, job, opts...)` | 限次 Job |
| `c.ScheduleLimitedJobFrom(...)` | 从指定时间起限次 Job |

注册后需 `c.Start()` 才开始调度。注册失败返回 error（重复 id、表达式非法、**无未来触发点**等）。

## handler 契约

```go
func(ctx context.Context) // 无返回值形式（Schedule）
```
或实现 `Job` 接口：
```go
type Job interface {
	Run(ctx context.Context) error
	Name() string
}
```

**handler 必须尊重 `ctx`**：`Timeout` / `Stop` / `Remove` 都通过取消 ctx 通知任务停止。忽略 ctx 的阻塞逻辑在超时后仍会后台运行（见 `options.md` 的超时语义与 SKILL.md 坑 #1）。

## cron 表达式

支持 5 段（标准）与 6 段（含秒）格式，以及 `@every` 描述符：

```
6 段：秒 分 时 日 月 周    例：* * * * * *（每秒）
5 段：分 时 日 月 周       例：0 * * * *（每分钟）
@every 30s / @every 5m / @every 1h30m
```

内置常量（`cron.` 前缀）：`EverySecond` `EveryMinute` `EveryHour` `EveryDay` `EveryWeek` `EveryMonth`。

## 全局 JobRegistry（可选）

用于在 `init()` 里预注册任务定义，再批量装入调度器：

```go
type MyJob struct{}
func (MyJob) Name() string            { return "cleanup" }
func (MyJob) Schedule() string        { return cron.EveryHour }
func (MyJob) Run(ctx context.Context) error { /* ... */ return nil }

func init() {
	cron.SafeRegisterJob(MyJob{})   // 失败只记日志，不 panic，适合 init
	// 或 cron.RegisterJob(MyJob{}) // 返回 error
}
```

`RegisteredJob` 接口 = `Job` + `Schedule() string`。设置全局 registry 日志用 `cron.SetRegistryLogger(logger)`（并发安全）。

内置便捷 Job：`cron.NewBackupJob(path)`、`cron.NewCleanupJob(target)`。
