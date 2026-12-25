---
name: darkit-protoplex
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/protoplex` — a single-port protocol-multiplexing (protocol-demux) reverse proxy that sniffs the first bytes of each TCP connection and routes it to a per-protocol backend. Triggers on: building a protoplex proxy, `NewProtocolManager`/`RunServer`/`AddProtocol`, registering protocols (HTTP/TLS/SSH/MQTT/Redis/WebSocket/RTSP/RTMP/SIP/DNS/FTP/SMTP/SOCKS4/5/OpenVPN/RDP/TURN), zero-forwarding internal service adapters (`CreateInternalProtocol`), YAML config + hot-reload (`config.Open`/`ApplyConfig`), connection-pool tuning (`PoolConfig`), rate-limit/IP-allowlist/DDoS security (`SecurityConfig`), Prometheus metrics/health endpoints (`NewMetricsExporter`/`NewHealthChecker`), or distributed deployment (`DistributedManager`, load balancers, service registry). Use it even when the user just says 'route multiple protocols on one port', 'sniff protocol and proxy', or names the module without spelling out the API."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-protoplex

这个 Skill 的定位不是"全文 API 手册"，而是 **接入入口法阵**：

- 先帮你判断任务落在哪条能力链
- 只加载当前任务最小必要的 `references/` 文档
- 直接给可复制的上手模板（`assets/examples/`）
- 提前挡掉几个真实存在、极易踩的坑（协议优先级遮蔽、连接池语义、配置热重载）

模块路径 `github.com/darkit/protoplex`：**单端口协议分流反向代理**。它监听一个端口，对每条进来的 TCP 连接嗅探首包字节识别协议类型，再转发到该协议对应的后端。

## 何时触发

任务涉及以下任一场景即使用：

- 基于 `github.com/darkit/protoplex` 新建或修改分流代理服务
- 用 `NewProtocolManager` / `RunServer` / `AddProtocol` 组装服务
- 注册内置协议（HTTP/TLS/SSH/MQTT/Redis/WebSocket/RTSP/RTMP/SIP/DNS/FTP/SMTP/SOCKS4/5/OpenVPN/RDP/TURN/STUN）
- 用 **内部适配器**（`CreateInternalProtocol`）做零端口转发的进程内服务
- YAML 配置驱动 + 热重载（`config.Open` / `config.Load` / `pm.ApplyConfig`）
- 连接池调优（`PoolConfig` / `DefaultPoolConfig`）
- 接入限流 / IP 黑白名单 / DDoS 防护（`SecurityConfig`）
- 暴露 Prometheus 指标 / 健康探针（`NewMetricsExporter` / `NewHealthChecker`）
- 分布式部署（`DistributedManager`、负载均衡器、服务注册表、分布式配置）
- 为该模块写示例、文档、测试，或排查分流/转发异常

## 默认工作方式

1. 先从**调用方视角**理解任务，而不是从内部实现展开
2. 优先读 `references/` 里最贴近任务的**一个**文件，别一次性全读
3. 优先复用 `assets/examples/` 的模板，而不是凭记忆临时写
4. 需要核对真实行为时，再到当前 workspace 搜 live code 与测试

## 最小心智模型

记住 4 个对象，其余都是它们的配置面：

| 对象 | 职责 | 入口 |
|---|---|---|
| `ProtocolManager` | 中枢：持有协议表、连接池、安全、指标，跑 TCP accept 循环 | `NewProtocolManager(opts...)` |
| `Protocol` | 一条分流规则：匹配特征 + 优先级 + 目标后端 | `protocols.NewXxxProtocol(target)` |
| `ConnectionPool` | 到后端的连接复用池（自动挂在 manager 上） | `PoolConfig` |
| `SecurityManager` | 连接准入：限流 / 黑白名单 / DDoS | `SecurityConfig` |

一条连接的生命周期：

```
客户端 TCP 连入
  → SecurityManager.CheckConnection（黑白名单/限流/DDoS）
  → 读首包（IdentifyTimeout / IdentifyMinBytes 控制读多少、等多久）
  → 三级匹配识别协议（首字节 → 特征 → CustomValidator 深度校验）
  → 从 ConnectionPool 取到后端的连接
  → 双向零拷贝转发（或交给内部 handler，零网络转发）
```

## 30 秒上手

```go
package main

import (
	"context"
	"log"

	"github.com/darkit/protoplex"
	"github.com/darkit/protoplex/protocols"
)

func main() {
	pm := protoplex.NewProtocolManager(
		protoplex.WithMaxConnections(10000),
	)
	defer pm.Close() // 释放连接池、安全管理器、后台协程

	// 每个协议一条规则：识别到该协议就转发到对应 target
	pm.AddProtocol(protocols.NewHTTPWebDAVProtocol("127.0.0.1:8080"))
	pm.AddProtocol(protocols.NewSSHProtocol("127.0.0.1:22"))
	pm.AddProtocol(protocols.NewRedisProtocol("127.0.0.1:6379"))

	// 阻塞运行；ctx 取消即优雅关闭
	if err := pm.RunServer(context.Background(), ":9090"); err != nil {
		log.Fatal(err)
	}
}
```

完整可运行版本见 `assets/examples/basic_proxy.go`。

## 能力路由：先读哪个 reference

| 任务 | 读这个 |
|---|---|
| 有哪些内置协议、构造签名、如何自定义协议、**优先级/匹配语义与遮蔽坑** | `references/protocols.md` |
| YAML 配置结构、`config.Open` 监听、`ApplyConfig` 热重载、**配置里 priority 会覆盖内置值** | `references/config.md` |
| 进程内服务、零端口转发、把 `http.Handler` 挂上去 | `references/internal-adapter.md` |
| 限流、IP 黑白名单/CIDR、DDoS 防护、运行时增删名单 | `references/security.md` |
| Prometheus 指标、`/metrics`、健康探针、pprof、`GetMetrics()` | `references/observability.md` |
| 连接池参数含义与调优、优雅关闭、活跃/空闲配额 | `references/connection-pool.md` |
| 多节点、负载均衡策略、服务注册发现、分布式配置同步 | `references/distributed.md` |

## 五个最容易踩的坑（务必先看）

1. **协议优先级遮蔽**：共享首字节前缀的协议靠 `CustomValidator` 消歧，优先级只做 tie-break。HTTP 是无 validator 的泛化兜底，优先级必须**低于** WebSocket/RTSP 等专用协议，否则后者永远不可达。内置默认已排好（WebSocket/RTSP=11 > HTTP=10），**但用 YAML `priority` 字段会覆盖内置值**——配置里千万别把 http 设得比 websocket 高。详见 `references/protocols.md`。

2. **`target` 是"IP:PORT"裸地址**，不是 URL。`NewRedisProtocol("127.0.0.1:6379")`，不要写 `redis://...` 或 `http://...`。

3. **首包读取受 `IdentifyTimeout` / `IdentifyMinBytes` 约束**：客户端不先发数据的协议（如某些协议服务端先说话）需要相应放宽/调整，否则会因读不到首包而识别失败。

4. **`pm.Close()` 必须调用**：它关闭连接池、安全管理器、指标导出器和后台清理协程。漏掉会泄漏 goroutine 与连接。

5. **内部适配器 handler 里要自己 `defer conn.Close()`**：零转发模式下你直接拿到 `net.Conn`，生命周期归你管。见 `references/internal-adapter.md`。

## 核对真实行为

拿不准签名或语义时，别猜，直接搜当前 workspace：

```bash
grep -rn 'func NewProtocolManager\|func (pm \*ProtocolManager)' .   # 主入口与方法
grep -rn 'func New.*Protocol' protocols/                            # 协议构造
```

源码即真理源，示例/文档漂移时以 live code 为准。
