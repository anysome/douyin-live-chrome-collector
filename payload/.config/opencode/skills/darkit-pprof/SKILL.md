---
name: darkit-pprof
description: Go 应用监控探针库 cnb.cool/svn/pprof 的接入指南——一个 drop-in http.Handler，提供内嵌 profiling UI、运行时统计、SSE 实时流、快照对比、profile diff、导入导出与 webhook 告警。当需要给 Go 服务加 pprof/性能分析面板、运行时监控、火焰图、内存/goroutine 快照对比、Prometheus 指标导出、健康检查、告警 webhook，或把这些挂到 net/http/Gin/Echo/Chi/Fiber 时，务必使用本 skill。它同时给出这个库最关键的安全部署约束（默认无鉴权，严禁裸挂公网）。
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-pprof — Go 监控探针 http.Handler

`cnb.cool/svn/pprof` 是一个零依赖、UI 内嵌（`go:embed`）的监控探针库：把一个 `http.Handler` 挂到你的服务上，即可获得 profiling 面板 + 原生 pprof 端点 + 运行时统计 SSE + 快照/diff + Prometheus 指标 + 健康检查 + webhook 告警。

## 快速上手

```go
package main

import (
	"net/http"
	"cnb.cool/svn/pprof"
)

func main() {
	mux := http.NewServeMux()
	// 挂到 /debug/probe（前缀只需写一次，内部自动 StripPrefix）
	pprof.Register(mux)
	// 你的业务路由...
	http.ListenAndServe(":8080", mux)
}
```

框架接入（前缀字面量只写一次）：

```go
pprof.Mount("/debug/probe", func(p string, h http.Handler) {
	r.Any(p+"/*any", gin.WrapH(h))          // Gin
	// e.Any(p+"/*", echo.WrapHandler(h))    // Echo
	// app.All(p+"/*", adaptor.HTTPHandler(h)) // Fiber
})
```

## ⚠️ 安全部署约束（最重要，务必先读）

这个库**默认不做任何鉴权**——这是所有 pprof 类工具的固有特性（同标准库 `net/http/pprof`）。挂上去的端点会暴露：

- `/pprof/heap`、`/pprof/goroutine`：**进程堆内存与所有 goroutine 栈**,极可能夹带 DB 密码、JWT/token、API key、用户 PII。
- `/pprof/profile`、`/pprof/trace`：CPU/trace 采集,可被 `?seconds=` 拉长 + 高频请求做资源 DoS。
- `POST /api/runtime/gc`、`/api/runtime/free-heap`：强制 STW GC,可被反复触发做性能自伤。
- `POST /api/alerts/config` + `/api/alerts/test`：配置并触发 webhook——若不加保护即是 SSRF 入口。

**因此**:
1. **绝不能把这个 handler 裸挂公网。** 生产环境必须放在鉴权后面——IP allowlist / mTLS / 反代 Basic Auth / 只 bind 内网。
2. 在你自己的路由层给挂载前缀套一层鉴权中间件（本库不提供 AuthFunc,由调用方负责）。
3. webhook 告警的 URL 若允许运行时配置,注意 SSRF 面（本库已禁止跟随重定向,但仍建议只允许受信告警平台域名 + 屏蔽内网/云元数据地址）。

## 核心 API

```go
// 挂载
pprof.Register(mux *http.ServeMux, prefix ...string)   // 默认 /debug/probe
pprof.Mount(prefix string, register func(prefix string, handler http.Handler))
pprof.Handler() http.Handler                            // 默认实例
pprof.HandlerWithPrefix(prefix string) http.Handler
pprof.HandlerWithOptions(opts Options) http.Handler

// 自定义实例
srv := pprof.NewServer(opts pprof.Options)
srv.Handler()  // http.Handler
srv.Stop()     // 停止后台采集与告警检查（幂等，并发安全）
```

### Options

```go
type Options struct {
	HistorySize       int           // profile 历史保留数，默认 20
	StatsHistorySize  int           // 统计历史保留数，默认 300（5 分钟）
	StatsInterval     time.Duration // 采集间隔，默认 1s（高吞吐服务建议调大，ReadMemStats 有 STW 开销）
	SnapshotSize      int           // 快照保留数，默认 10
	SysMonHistorySize int           // 系统监控历史保留数，默认 300
	Version           string
	ServiceName       string
}
```

## 主要端点

| 端点 | 用途 |
| --- | --- |
| `/pprof/*` | 原生 pprof（heap/goroutine/profile/trace/allocs/block/mutex/…），兼容 `go tool pprof` |
| `/api/profile?type=` | 采集指定类型 profile（cpu/heap/…），存入历史 |
| `/api/flamegraph?type=` | 火焰图 JSON（支持 `?history=<id>` 或 `?data=` |
| `/api/history`、`/api/diff` | profile 历史列表 / 两个 profile 对比 |
| `/api/export/{id}`、`POST /api/import` | 导出/导入 profile（import 有 50MB 上限 + 解压后 256MB 上限防解压炸弹） |
| `/api/stats`、`/api/stats/stream` | 运行时统计 / SSE 实时流 |
| `/api/sysmon`、`/api/sysmon/stream` | 系统监控 / SSE |
| `/api/snapshots`、`/api/snapshots/compare` | 快照捕获/列表/对比（含 goroutine/heap 火焰图） |
| `/api/alerts/*` | 告警配置/活跃/历史/测试/SSE 流 |
| `/metrics` | Prometheus 指标导出（无前缀，遵循 Prometheus 约定） |
| `/api/health`、`/health` | 健康检查 |
| `POST /api/runtime/gc`、`/free-heap` | 手动触发 GC / 归还内存（高开销，排障用） |

## 参考文档

- `references/api.md` — 完整 API、Options、端点语义、Server 生命周期。
- `references/alerting.md` — webhook 告警配置、模板变量、SSRF 注意事项。

需要确认真实签名/行为时,到 workspace 直接读 `handler.go`、`alert.go`、`stats.go`、`sysmon.go`、`profile.go`、`history.go`。
