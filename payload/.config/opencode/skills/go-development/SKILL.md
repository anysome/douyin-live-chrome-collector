---
name: go-development
description: Go 语言开发技能总入口。当用户提到宽泛的 Go 开发、Golang、Go 编程、Go 代码、Go 语言时，尚未明确具体场景，需要先做路由判断时路由到此。不用于具体技能的触发词。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# Go Development

此处不是单一 Go skill，而是 Go 开发高频场景的总入口。

## 路由范围

### 核心开发

- `go-http-service`：Go HTTP 服务、middleware、graceful shutdown
- `go-grpc-service`：proto、interceptor、deadline、metadata、streaming
- `go-concurrency`：goroutine、channel、worker pool、并发排障
- `go-context`：context 传播、deadline、cancel、timeout cascade、值传递
- `go-error-handling`：error chain、errors.Is/As、custom error、sentinel、panic/recover
- `go-generics`：type param、constraints、泛型容器/算法、slices/maps、何时用/不用
- `go-api-contract`：OpenAPI/Swagger、Go↔TS 类型共享、契约优先、client SDK、全栈类型同步

### 数据与中间件

- `go-data-access`：database/sql、事务、连接池、GORM 边界
- `go-sqlc-development`：sqlc、Go、SQL-first、query annotations、transactions、overrides、vet/verify、schema drift、CI
- `go-testing`：table-driven、httptest、benchmark、race
- `go-caching`：本地缓存(ristretto/LRU)、Redis、cache-aside、穿透/击穿/雪崩、一致性
- `go-messaging`：Kafka/NATS/RabbitMQ、消费者组、可靠投递、outbox、死信队列

### 架构与治理

- `go-project-layout`：cmd/internal/pkg、模块边界、多 binary、依赖治理
- `go-microservice-resilience`：timeout、retry、circuit breaker、bulkhead、fallback
- `go-observability`：metrics、tracing、logging、OpenTelemetry、pprof、性能诊断
- `go-performance`：逃逸分析、内存优化、GC 调优、benchmark 驱动、pprof 深度、热路径
- `go-security`：govulncheck、输入验证、SQL 注入防护、密钥管理、加密、常见漏洞

### 运行时与通信

- `go-scheduler-worker`：cron、后台任务、worker、重试、补偿、停机治理
- `go-websocket-realtime`：SSE/WebSocket、事件桥接、鉴权、连接治理

### Web 全栈

- `go-web-spa-embed`：Go + SPA(React/Vue) 全栈集成、go:embed 打包、SPA history fallback、dev/prod 模式、认证贯通、单二进制部署

### CGO 混合开发

- `go-cgo-development`：CGO 核心、#cgo 指令、C↔Go 类型映射、内存管理、pkg-config、调用现成 C 库(sqlite/ffmpeg/opencv)
- `go-cgo-c-binding`：封装自写 C/C++、extern "C"、opaque 句柄、cgo pointer rules、C→Go 回调、cgo.Handle、runtime.Pinner
- `go-cgo-cross-build`：CGO 跨平台交叉编译、CC/CXX、zig cc、pkg-config 交叉、静态链接、CI 矩阵

### 工具链

- `go-cli-tool`：cobra/urfave、命令树、子命令、配置(viper)、交互、shell 补全
- `go-release`：GoReleaser、版本注入(ldflags)、changelog、多平台发布、Homebrew/nfpm、签名

## 通用 Go 使用原则

1. 先按任务落到最具体的 Go 子 skill
2. 只组合真正相关的 1-2 个技能，避免上下文膨胀
3. 需要核对实现时，再回到当前 workspace 搜索 live code

## darkit 生态路由

当项目已使用 darkit 生态库时，优先路由到对应 darkit skill，不再走通用 Go skill：

### Web 与通信

- `darkit-gin`：增强型 Gin HTTP 框架、路由、中间件、鉴权、WebSocket
- `darkit-sse`：Server-Sent Events 服务端推送、Hub、广播、HMAC 鉴权
- `darkit-eventbus`：进程内事件总线、pub/sub、topic、filter、middleware、Pipe[T]

### 配置与日志

- `darkit-sysconf`：配置加载、functional options、env override、热重载、加密配置
- `darkit-slog`：结构化日志、JSON/Text、DLP 脱敏、多 writer 管道、动态级别

### 调度与生命周期

- `darkit-cron`：定时任务、JobRegistry、运行时控制、历史监控、事件钩子
- `darkit-minit`：应用初始化内核、依赖注入、健康检查、优雅停机
- `darkit-service`：跨平台守护进程、Windows 服务、systemd、launchd

### 工具与库

- `darkit-chisel`：二进制配置注入、编译后定制、Ed25519 签名、AES-CTR 混淆
- `darkit-process`：进程生命周期管理、拓扑依赖调度、资源限制、SSE 日志流
- `darkit-kv`：EdgeOne Pages KV SDK、RESP/TCP、TTL store、RBAC
- `darkit-machineid`：机器身份生成、容器绑定、证书授权工作流
- `darkit-nutsdb-orm`：NutsDB ORM、泛型查询构建器、自动索引、软删除
- `darkit-pprof`：pprof 性能分析、火焰图、SSE 实时监控、告警
- `darkit-rod`：浏览器自动化、CDP、爬虫、E2E 测试、截图/PDF
- `darkit-s3vfs`：S3 兼容文件系统、HTTP Range、虚拟文件句柄
- `darkit-selfupdate`：CLI 自动更新、GitHub/Gitea 发布下载、签名验证
- `darkit-stream`：视频流处理、RTSP/RTMP/SRT、GStreamer、硬件加速
- `darkit-vdk`：VDK 流媒体工具包、编解码、容器、转码、OpenTelemetry
- `darkit-yamux`：流多路复用、TCP/WebSocket 隧道、连接池、负载均衡
- `darkit-zcli`：zcli CLI 框架、Cobra 命令树、ServiceRunner、daemon 配置
- `darkit-zip`：ZIP 加密压缩、AES-256、LZMA/Zstandard、fs.FS 支持

## darkit 优先使用原则

1. 先按任务落到最具体的 Go 子 skill 或 darkit skill
2. 只组合真正相关的 1-2 个技能，避免上下文膨胀
3. 需要核对实现时，再回到当前 workspace 搜索 live code
4. darkit 优先于通用 Go：若项目已用 darkit 库，不走通用方法论

## Go 版本注意

各子 skill 已分别标注（1.21+ slog / 1.22+ sql.Null[T] / 1.22+ ServeMux 路径参数 / 1.20+ errors.Join）。本入口按目标 Go 版本统一约束：低于 1.21 时不要引入 `log/slog`，低于 1.22 时不要用泛型 `sql.Null[T]` / `iter.Seq`，低于 1.20 时用 `errors.Join` 替代。
