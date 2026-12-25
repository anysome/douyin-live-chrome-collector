# HTTP Dashboard

子模块 `github.com/darkit/cron/dashboard`——**独立 go.mod**，需单独 `go get`：

```
require github.com/darkit/cron/dashboard vX.Y.Z
```

它对一个现有 `*cron.Cron` 暴露 REST 接口 + 内嵌 Web UI，用于查看/控制任务。

## 接入

```go
import "github.com/darkit/cron/dashboard"

c := cron.New()
// ... 注册任务、c.Start() ...

srv := dashboard.NewServer(c, "127.0.0.1:8080",
	dashboard.WithAPIKey("your-secret-key"),                 // 生产必设
	dashboard.WithAllowedOrigins([]string{"https://ops.example.com"}), // 需跨域时显式白名单
	dashboard.WithLogger(log.Default()),
)
if err := srv.Start(); err != nil {   // 幂等：重复 Start 返回错误
	log.Fatal(err)
}
defer srv.Stop()
```

## REST 接口

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/tasks` | 任务列表 |
| GET | `/api/tasks/{id}` | 任务详情 |
| DELETE | `/api/tasks/{id}` | 移除任务 |
| POST | `/api/tasks/{id}/run` | 立即触发 |
| POST | `/api/tasks/{id}/pause` | 暂停 |
| POST | `/api/tasks/{id}/resume` | 恢复 |
| PATCH | `/api/tasks/{id}/schedule` | 改调度表达式 |
| GET | `/api/stats` | 统计 |
| GET | `/api/history` | 历史（支持 taskId/successOnly/failedOnly/startTime/endTime/limit/offset） |

## ⚠️ 安全（务必看）

- **默认无鉴权**：不传 `WithAPIKey` 时上述接口（含 DELETE/触发/暂停）**无任何认证**。生产环境**必须**设置 API Key，否则任何能访问该端口的人都能删/停/触发任务。未设 Key 时 `Start()` 会打印醒目告警。
- **默认按仅同源处理 CORS**：未配 `WithAllowedOrigins` 时不下发跨域头，浏览器会拦截跨域读取。需要独立前端跨域访问时，用 `WithAllowedOrigins` 显式白名单，别依赖通配。
- **API Key 传递**：支持 `X-API-Key` 头、`Authorization: Bearer` 头，或 `?api_key=` 查询参数。优先用请求头——query 参数会落进访问日志/浏览器历史/Referer，泄露面更大。
- **绑定地址**：`NewServer(c, addr)` 的 addr 默认（空串）为 `:8080`（所有网卡）。仅内网/本机使用时显式绑 `127.0.0.1:8080`。
- history `limit` 有硬上限（1000）、写接口请求体有大小限制（1MB），防止内存 DoS。

## 生命周期

`Start()` 在后台 goroutine 起 HTTP server，幂等（重复调用返回错误，不泄漏监听器）。`Stop()` 优雅关闭（10s 超时）。dashboard 只读/调用 `*cron.Cron` 的导出方法，自身不持有可变共享状态。
