# API 参考

## 挂载方式

```go
// 1) 标准库 ServeMux（前缀内部自动 StripPrefix）
pprof.Register(mux)                 // /debug/probe
pprof.Register(mux, "/monitor")     // 自定义前缀

// 2) 任意框架
pprof.Mount("/debug/probe", func(p string, h http.Handler) {
	r.Any(p+"/*any", gin.WrapH(h))
})

// 3) 直接拿 handler
h := pprof.Handler()                       // 默认实例、无前缀
h := pprof.HandlerWithPrefix("/debug/probe")
h := pprof.HandlerWithOptions(opts)

// 4) 自定义实例（可独立 Stop）
srv := pprof.NewServer(opts)
mux.Handle("/debug/probe/", srv.HandlerWithPrefix("/debug/probe"))
defer srv.Stop()
```

`NewServer` 会立即启动后台采集（stats、sysmon）与告警检查 goroutine；`Stop()` 停止它们，**幂等且并发安全**（内部 sync.Once）。默认实例通过 `getDefaultServer()` 懒加载单例，进程内共享。

## Options 与默认值

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| HistorySize | 20 | profile 历史保留条数 |
| StatsHistorySize | 300 | 运行时统计历史（≈5 分钟 @1s） |
| StatsInterval | 1s | 采集间隔；`ReadMemStats` 有 STW 开销，堆对象极多的服务建议调大 |
| SnapshotSize | 10 | 快照保留数 |
| SysMonHistorySize | 300 | 系统监控历史 |
| Version | "1.0.0" | 健康检查/版本端点回显 |
| ServiceName | "pprof-ui" | 服务名（用于告警与 metrics 标签） |

## 端点语义要点

- **原生 pprof**（`/pprof/profile`、`/pprof/trace`）直接复用标准库 handler,`seconds` 参数无硬上限——生产建议在反代层加超时并限制访问。
- **`/api/profile?type=heap`** 采集前会 `runtime.GC()`（获取最新堆快照）,高频请求会放大 STW,注意限流。
- **`POST /api/import`**：请求体 50MB 上限（MaxBytesReader）,gzip 解压后再限 256MB 防解压炸弹。
- **导出文件名**：`<type>-<timestamp>.pprof`,其中 `type` 经清洗（仅字母数字与 `-_.`），防 Content-Disposition 注入。
- **SSE 端点**（`/api/stats/stream`、`/api/sysmon/stream`、`/api/alerts/stream`）：连接期间占一个订阅者 + goroutine,退订随 `r.Context().Done()` 可靠回收;无订阅者上限,生产需靠鉴权/反代限制并发。
- **`/metrics`**：Prometheus exposition 格式,标签值已转义。

## 快照与对比

```go
POST /api/snapshots            {label, note} → 捕获当前 heap+goroutine 快照
GET  /api/snapshots            → 列表
GET  /api/snapshots/{id}/heap  → 该快照 heap 火焰图
GET  /api/snapshots/compare?id1=&id2=  → 两快照对比
GET  /api/diff?base=&current=  → 两个历史 profile 的火焰图 diff
```
