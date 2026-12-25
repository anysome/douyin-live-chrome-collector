# Go HTTP Service 模式细节

SKILL.md 设计拆分的完整代码块与配置项清单下沉于此，需要具体写法时复用。

## 服务骨架分层

至少明确四层职责：

- `main`：配置读取、依赖初始化、server 启停
- `handler`：HTTP 请求解析与响应输出
- `service`：业务逻辑与超时边界
- `store/client`：DB、cache、RPC 等外部依赖封装

## 路由与 middleware

建议先统一：

- 健康检查：`/healthz`、`/readyz`
- 通用 middleware：request id、logging、recover、timeout、auth（logging 字段由 `go-observability` 约束）
- 资源路由：按业务资源聚合，不要散落在 `main`
- `context.Context`：请求链路必须透传，不要偷开无控 goroutine

### Go 1.22+ 路由增强

```go
// ✅ 标准库 ServeMux 支持方法和路径变量
mux := http.NewServeMux()
mux.HandleFunc("GET /users/{id}", getUserHandler)
mux.HandleFunc("POST /users", createUserHandler)
mux.HandleFunc("GET /users/{id}/orders/{orderID}", getOrderHandler)
```

## Server 生命周期

至少覆盖：

- `ReadHeaderTimeout`、`ReadTimeout`、`WriteTimeout`、`IdleTimeout`
- `Server.Shutdown(ctx)` 的超时窗口
- 监听信号：`SIGINT` / `SIGTERM`
- 关闭顺序：停止接流 → 等待进行中请求 → 释放依赖

## 错误码映射

| 场景 | HTTP 状态码 |
|------|-------------|
| 参数错误 | `400` |
| 未认证 | `401` |
| 无权限 | `403` |
| 资源不存在 | `404` |
| 冲突 | `409` |
| 不可恢复内部错误 | `500` |

## 配置项清单

配置至少说明：监听地址 / 端口、超时项、下游依赖地址、日志级别（字段约定见 `go-observability`）、环境切换与默认值。
