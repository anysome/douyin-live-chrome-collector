---
name: darkit-yamux
description: "Use this skill whenever code integrates, configures, or debugs `cnb.cool/zishuo/yamux` — a Go stream multiplexing library (hashicorp/yamux-compatible) that runs many bidirectional net.Conn streams over one transport, plus a cmux-style protocol matcher (HTTP1/TLS-SNI/ALPN/MCP sniffing on the same port), a session balancer/connection pool with affinity/weighted/round-robin strategies, WebSocket and KCP transport adapters, and real-client-IP extraction. Triggers on: multiplexing connections in Go, `yamux.Server`/`yamux.Client`/`Session.Open`/`OpenStream`/`Accept`/`Ping`, cmux-style protocol routing (`stream.NewWithConfig`, TLS/HTTP1 matchers), `balancer.Pool` session pooling, websocket/kcp yamux transport, or realip header parsing. Use it even when the user just says 'multiplex streams over one connection in Go', 'route HTTP and TLS on one port', 'connection pool with affinity', or names the module without spelling out the API."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-yamux

本 Skill 是 `cnb.cool/zishuo/yamux` 的 **接入入口法阵**，不是全文 API 手册：

- 先帮你判断任务落在哪条能力链
- 只加载当前任务最小必要的 `references/` 文档
- 直接给可复制的上手模板（`assets/examples/`）
- 提前挡掉几个真实存在的坑（Stream 读写并发约束、协议匹配超时、realip 信任边界）

模块定位：**Go 流多路复用库**（与 hashicorp/yamux API 兼容）。在一条传输连接上跑多路双向 `net.Conn` 流；另有 cmux 风格协议匹配（同端口嗅探 HTTP1/TLS-SNI/ALPN/MCP）、session 连接池负载均衡（亲和/加权/轮询）、WebSocket 与 KCP 传输适配、真实客户端 IP 提取。

## 何时触发

任务涉及以下任一场景即使用：

- 基于 `cnb.cool/zishuo/yamux` 在单连接上多路复用
- `yamux.Server` / `yamux.Client` / `Session.Open` / `OpenStream` / `Accept` / `Ping` / `GoAway` / `Close`
- Stream 读写（net.Conn 语义）、半关闭、流控、deadline
- cmux 风格协议路由（`stream` 子包：TLS/HTTP1/MCP matcher，同端口分流）
- session 连接池 `balancer.Pool`（affinity/weighted/round-robin）
- WebSocket / KCP 作为 yamux 传输
- realip 从 HTTP 头解析真实客户端 IP
- 为该模块写示例、文档、测试

## 默认工作方式

1. 先从调用方视角理解任务；2. 优先读 `references/` 里最贴近任务的一个文件；3. 优先复用 `assets/examples/`；4. 核对真实行为时再搜 live code。

## 最小心智模型

```
// 服务端：在一条底层 conn 上开会话，Accept 多路流
sess, _ := yamux.Server(conn, yamux.DefaultConfig())
for {
    stream, err := sess.Accept()   // 返回 net.Conn（*Stream）
    go handle(stream)
}

// 客户端：Open 多路流
sess, _ := yamux.Client(conn, yamux.DefaultConfig())
stream, _ := sess.Open()           // net.Conn
stream.Write(...); stream.Read(...)
```

- **Session** = 一条底层连接上的多路复用会话；**Stream** = 其中一路，实现 `net.Conn`。
- 服务端 `Accept`/`AcceptStream`，客户端 `Open`/`OpenStream`；两端都能 Open/Accept。
- 与 hashicorp/yamux API 兼容，迁移成本低。

## 30 秒上手

```go
package main

import (
	"io"
	"log"
	"net"

	yamux "cnb.cool/zishuo/yamux"
)

func serve(conn net.Conn) {
	sess, _ := yamux.Server(conn, yamux.DefaultConfig())
	defer sess.Close()
	for {
		stream, err := sess.AcceptStream()
		if err != nil {
			return
		}
		go func(s net.Conn) { defer s.Close(); io.Copy(s, s) }(stream) // echo
	}
}

func main() { _ = serve; log.Println("see assets/examples/basic.go") }
```

完整可运行版本见 `assets/examples/basic.go`。

## 能力路由：先读哪个 reference

| 任务 | 读这个 |
|---|---|
| Session/Stream 用法、配置、流控、Ping、优雅关闭、迁移自 hashicorp/yamux | `references/mux.md` |
| 同端口协议分流（cmux 风格）、session 连接池负载均衡、realip、websocket/kcp 传输 | `references/routing-and-transports.md` |

## 五个最容易踩的坑（务必先看）

1. **单个 Stream 的 Write 不可重入/不可多 goroutine 并发**：可以并发 Read + Write + Close（分别在不同 goroutine），但**多个 goroutine 同时 Write 同一个 Stream 是未定义的**。每个 Stream 的写入口收敛到单 goroutine。

2. **Stream 是 net.Conn，用完必须 Close**：漏 Close 会占用流配额（受 AcceptBacklog / synCh 约束），最终 Open 阻塞。

3. **协议匹配的 sniff 超时**：cmux 风格 `stream` 子包按首包字节分流。`MatchReadTimeout` 设为 0（禁用超时）时，不发数据的连接会让匹配 goroutine 无限阻塞、关停悬挂。生产保留一个合理超时防 slowloris。

4. **realip 信任边界**：从 `X-Forwarded-For`/厂商头解析客户端 IP 只有在**上游可信代理会剥离伪造值**时才可信。通用反代（nginx/HAProxy 默认）不剥离厂商 connecting-ip 头——按实际 CDN 显式配置信任的头，并配好 `TrustedProxyCIDRs`，别默认信任所有头。

5. **balancer 有状态策略每个 Pool 独占实例**：Weighted/Affinity 策略内部以 sessionKey 为主键维护状态，session key 仅 Pool 内唯一。**别把同一个有状态 Strategy 实例传给多个 Pool**（会跨 Pool 污染/误解绑），每个 Pool 用独立实例。

## 核对真实行为

```bash
grep -rn 'func Server\|func Client\|func (s \*Session)' session.go   # 会话 API
grep -rn 'func (s \*Stream)' stream.go                               # 流 API
```

源码即真理源，示例/文档漂移时以 live code 为准。
