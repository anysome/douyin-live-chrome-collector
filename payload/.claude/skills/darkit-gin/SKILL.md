---
name: darkit-gin
description: 增强版 Gin Web 框架（github.com/darkit/gin）的接入与开发指南。当基于本框架新建或修改 HTTP 服务、设计 Engine/Router/Context 用法、接入 auth/middleware/pkg 能力、使用 Resource/CRUD/AutoRegister/RegexRouter、处理 Problem Details/SSE/NDJSON/cursor 分页/webhook、做上传/下载/导出/图片/脱敏/WebSocket、交付静态资源/SPA/ZIP/embed、配探针/OpenAPI/Swagger 时，务必使用本 skill。即使用户没点名框架，只要在本仓（module github.com/darkit/gin）里做上述任一件事，也应触发——它能防止被上游 Gin 旧语义或旧示例误导。
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-gin — 增强版 Gin 框架接入指南

`github.com/darkit/gin`（**go 1.25+**）是对上游 Gin 的增强封装：保留 Gin 兼容面的同时，提供更强的 `Engine`/`Router`/`Context`、内建认证、中间件治理、regex 路由、静态/SPA/ZIP 交付、OpenAPI 文档、探针、多种响应模式与一批 `pkg/*` 能力。

本 skill 的定位不是全文 API 手册，而是：**帮你快速判断任务落在哪个能力面 → 给出可复制的上手模板 → 用语义边界防止被旧心智误导**。

## 最小心智模型（先记这 6 块）

1. **Engine**：服务入口、Option、provider、生命周期
2. **Router**：路由注册、分组、regex、静态挂载、OpenAPI 路由文档
3. **Context**：参数、绑定、响应、文件、导出、认证、流式能力
4. **auth/**：登录、权限、session、token、JWT、OAuth2、签名
5. **middleware/**：请求治理、安全头、CORS、限流、幂等、恢复
6. **pkg/***：cache、swagger、routes、mail、sms、image、mask、export、circuitbreaker、retry、concurrency、diagnostic、lifecycle

## 快速上手

```go
package main

import "github.com/darkit/gin"

func main() {
	e := gin.Default() // requestID → Logger → Recovery
	e.GET("/ping", func(c *gin.Context) {
		c.JSON(200, gin.H{"msg": "pong"})
	})
	_ = e.Run(":8080")
}
```

## 当前必须遵守的语义边界（最容易踩的坑）

这些点最容易受上游 Gin 旧心智或旧文档影响，回答与实现时一律按本项目当前代码处理：

- `Param(key)` **只读路径参数**；聚合读取（path/query/form 等）用 `Input(key, def...)`；`ParamInt`/`ParamBool` 等增强 helper 底层也走 `Input(...)`。
- `Error(...)` 是上游 Gin 的错误**收集**语义；要返回统一错误响应用 `ErrorResponse(...)` 或 `Problem(...)`。
- `Negotiate(code, config)` 保持上游兼容；项目增强的自动内容协商用 `AutoNegotiate(...)`。
- `Use(...)` 只接**增强** `HandlerFunc`；要混用 `gin.HandlerFunc` 或标准 `http` middleware 用 `UseAny(...)`。
- `Static*` / `Embed*` 是**直接路由注册**；`Assets*` / `Site*` / `FallbackSite*` 是通过 `NoRoute` **受控兜底**，不是普通 catch-all。
- 带文档的路由用 `GETDoc/POSTDoc/...`，不再走 `GET(...).Doc(...)` 链路。
- **所有静态挂载 / NoRoute / RegexRouter 注册必须在 `Run`/`ServeHTTP` 之前完成**——这些引擎级字段在运行期热路径无锁读取，启动后再注册存在 data race。

## 任务路由

| 任务 | 参考 |
| --- | --- |
| 先判断框架有哪些真实能力 | 本文「最小心智模型」+ 到 workspace 搜 live code |
| Engine 初始化 / Option / provider | `engine.go`、`options.go` |
| Context 高频用法 | `context*.go` |
| 路由 / 版本化 / 自动注册 / regex | `router.go`、`auto_register.go`、`regex_router.go` |
| 认证登录流 / JWT / OAuth2 / 签名 | `references/auth-and-security.md`、`auth/`、`middleware/signature.go` |
| 中间件与安全治理 | `references/middleware-and-hardening.md`、`middleware/` |
| Problem Details / SSE / NDJSON / webhook / cursor 分页 / probes / OpenAPI | `context_*.go`、`router_probes.go`、`pkg/swagger` |
| 上传 / 下载 / 导出 / 图片 / 脱敏 / WebSocket | `context_upload.go`、`context_export.go`、`context_image.go`、`context_mask.go`、`context_websocket.go` |
| 静态资源 / SPA / ZIP / embed | `engine_static.go`、`router_static_ext.go`、`pkg/static` |

## Context 高频能力速查

```go
// 参数
c.Param("id")             // 仅路径参数
c.Input("page", "1")      // 聚合读取（path/query/form），带默认值
c.ParamInt("id")          // 增强 helper（底层走 Input）

// 绑定
var req LoginReq
c.ShouldBindJSON(&req)

// 响应
c.JSON(200, data)
c.ErrorResponse(400, "参数错误")     // 统一错误响应（不是 Gin 的 Error 收集）
c.Problem(404, "not found")          // RFC 7807 Problem Details
c.AutoNegotiate(200, data)           // 项目增强的自动内容协商

// 文件 / 流
c.SaveFile("file", "./uploads")      // 上传落盘（文件名/子目录已做穿越防护）
c.SaveImage("img", "./uploads")      // 上传+图片处理（解码前有像素上限预检）
c.StreamFile(path, name)             // 下载（注意 path 必须可信）
c.SSEvent(...)                        // SSE（字段已做 CRLF 清洗）

// 导出（大数据走 Stream 版本避免全量入内存；CSV 已防公式注入，Content-Disposition 文件名已清洗）
c.ExportCSV(rows) / c.StreamCSV(...)
c.ExportExcel(rows) / c.StreamExcel(...)

// 认证（详见 references/auth-and-security.md）
c.Login(loginID) / c.IsLogin() / c.CheckPermission("...")

// WebSocket（必须 defer ws.Close() 且要有读循环，否则 goroutine/fd 泄漏）
ws, _ := c.Upgrade()
defer ws.Close()
```

## localfs 之外的安全约定（务必知悉）

- **上传**：文件名/子目录经 `internal/pathutil.SafePath` 防穿越（拒绝 `..`、绝对路径、盘符、UNC）；默认文件名走 UUID。但 `StreamFile(path,...)` 直接透传路径，`path` 必须为可信来源，切勿直接喂用户参数。
- **图片**：`SaveImage`/图片处理在解码前用 `image.DecodeConfig` 做像素上限预检，抵御解码炸弹；处理失败会清理上传的临时源文件。
- **导出**：CSV 对以 `= + - @ Tab CR` 开头的单元格前置单引号防公式注入；`Content-Disposition` 文件名移除引号/控制字符防头注入。
- **静态服务**：勿把「可写/上传目录」直接静态挂载（`.svg`/`.html` 可构成存储型 XSS）。
- **认证**：token/nonce/apikey 全程 `crypto/rand`；same-token 与 client_secret 用常量时间比较；JWT 阻断 alg 混淆并拒绝弱默认密钥。生产环境务必 `SetTrustedProxies(真实反代 CIDR)`，否则 `ClientIP()` 维度的限流可被伪造 `X-Forwarded-For` 击穿。

## 错误处理

优先按本项目语义：
- 单个错误响应 → `c.ErrorResponse(code, msg)` 或 `c.Problem(...)`
- 错误收集（上游 Gin 语义）→ `c.Error(err)`（配合中间件统一处理）
- sentinel 错误在各 `pkg/*` 包内定义，用 `errors.Is` 匹配

## 参考文档

- `references/auth-and-security.md` — 认证登录流、JWT/OAuth2/签名中间件、权限判定、安全边界与已知硬化项。
- `references/middleware-and-hardening.md` — 内建中间件目录（CORS/限流/幂等/恢复/安全头/requestid）、加载顺序、安全配置建议。

## 读取策略

1. 先看本文与 `references/`，不要一次性把整个仓库文档塞进上下文。
2. 常见接入场景优先复用现成模式；需要确认真实签名/行为时再到 workspace 搜 live code（`engine.go`、`router.go`、`context*.go`、`options.go`、`auto_register.go`、`regex_router.go`、`middleware/`、`pkg/`）。
3. 回答先给接入方能直接用的结论，再补最小必要解释；优先「推荐写法」，其次才是「兼容旧写法」。
