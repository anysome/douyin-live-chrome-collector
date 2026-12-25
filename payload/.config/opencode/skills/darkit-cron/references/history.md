# 执行历史持久化

子包 `github.com/darkit/cron/history`。默认不记录历史；通过 `WithHistoryRecorder` 挂上 Recorder 才启用。

## 启用

```go
import "github.com/darkit/cron/history"

// 基于文件的存储（每任务每天一个 .jsonl 文件）
storage, err := history.NewFileStorage("/var/lib/myapp/cron-history")
if err != nil { log.Fatal(err) }

recorder, err := history.NewHistoryRecorder(storage)   // 返回 (*HistoryRecorder, error)
if err != nil { log.Fatal(err) }
c := cron.New(cron.WithHistoryRecorder(recorder))
```

每次任务执行结束（含重试收尾）会异步写入一条 `ExecutionRecord`：id、taskID、start/end、duration、success、retryCount、error。

## 查询与清理（通过 Cron）

```go
records, err := c.QueryHistory(history.RecordFilter{
	TaskID:      "report",   // 空表示全部任务
	StartTime:   &from,      // 可选时间范围（*time.Time）
	EndTime:     &to,
	SuccessOnly: false,
	FailedOnly:  false,
	Limit:       50,
	Offset:      0,
})

count, err := c.CountHistory(history.RecordFilter{TaskID: "report"})
deleted, err := c.CleanupHistory(before)   // 删除 before 之前的历史，返回删除条数
```

## 语义与注意

- **查询是内存内过滤+排序**：`Query` 会把时间范围内匹配的记录全部读入内存再排序分页。历史很大时，即便 `Limit` 很小也会加载整个范围——大历史场景注意收窄时间范围，或定期 `CleanupHistory`。文件侧只能靠 `CleanupHistory` 手动淘汰，无自动容量上限。
- **排序稳定**：按 StartTime 降序、以记录 id 作次级键的全序，分页边界确定。
- **超长错误串安全**：单条记录（含 `Error` 字段）最大 10MB，超大错误不会导致整天文件被丢弃。
- **写入无 fsync**：进程崩溃可能丢失页缓存中最近的记录；强持久场景需自行评估或实现自定义 Storage。
- **自定义存储**：实现 `history.Storage`/`history.Recorder` 接口即可接入 DB 等后端（接口定义见 `history/` 源码）。

## Recorder 生命周期

Recorder 有内部写队列与 goroutine，`Cron.Close()` 会驱动其收尾。若单独持有 Recorder，注意其 `Close()` 会等待队列写完再关存储——**存活期间不要在别处并发关闭其依赖**。
