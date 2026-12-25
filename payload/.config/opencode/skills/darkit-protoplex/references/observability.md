# 可观测性：指标与健康探针

## Prometheus 指标导出器

```go
exporter := protoplex.NewMetricsExporter(pm, 9091)  // 绑定独立端口
if err := exporter.Start(ctx); err != nil {         // 起 HTTP server；ctx 控制生命周期
	log.Fatal(err)
}
defer exporter.Stop()
```

默认在 `http://<host>:9091/metrics` 暴露 Prometheus 文本格式，覆盖：活跃连接、协议命中数（`protoplex_protocol_matches_total{protocol="..."}`）、入/出流量、连接池指标（活跃/空闲/复用/超时/等待直方图）、安全指标、内存池指标。

`Start()` 用 CAS 保证幂等，重复调用返回错误而非重复绑定端口。

配置项（经 YAML `metrics:` 或直接构造）：`enable_prometheus`、`metrics_path`（默认 `/metrics`）、`metrics_port`、`enable_pprof`。

> pprof（`enable_pprof: true`）会在指标端口挂 `/debug/pprof/*`，含可长时间占 CPU 的 profile 接口且无鉴权。**仅限内网/调试开启**，生产误开有 DoS 与信息泄露风险。

## 健康探针

```go
hc := protoplex.NewHealthChecker(pm, 8086)
if err := hc.Start(ctx); err != nil {
	log.Fatal(err)
}
defer hc.Stop()
```

暴露 Kubernetes 友好的探针端点：

- `/health/live`（liveness，进程存活即 `ALIVE`）
- `/health/ready`（readiness，关键子系统就绪）
- 详细健康报告端点（各子系统状态 + 运行时信息）

后台每 30s 刷新一次健康快照，探针端点读缓存。

> 详细健康端点会回显 goroutine 数、内存等运行时信息，属信息泄露面；生产环境建议对详细端点加访问控制。

## 程序内读指标

不想起 HTTP server 也能直接取结构化快照：

```go
m := pm.GetMetrics()   // ProtocolManagerMetrics
// m.ActiveConnections / m.ProtocolHits / m.CacheHitRate /
// m.ConnectionPool / m.Security / m.MemoryPool / m.ProtocolTraffic ...
```

`GetMetrics()` 并发安全，内部对 sync.Map 做 Range 生成私有副本，可高频调用。

## 与 SIGINT/优雅关闭配合

典型主函数：起 exporter + healthchecker，`RunServer` 在 ctx 上阻塞，收到 SIGINT 时 cancel ctx，`RunServer` 返回，随后 `defer` 依次 `Stop()`/`Close()`。完整示例见 `assets/examples/config_driven.go`。
