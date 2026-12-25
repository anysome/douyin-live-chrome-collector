# 协议分流、连接池、传输适配、realip

## 同端口协议分流（stream 子包，cmux 风格）

在同一个监听端口上按首包字节嗅探协议并分流到不同 handler：

```go
import "cnb.cool/zishuo/yamux/stream"

mux := stream.NewWithConfig(rootListener, cfg)
// 注册 matcher：TLS-SNI / ALPN / HTTP1 header / MCP 等
// 各 matcher 命中的连接交给对应子 listener
```

内置 matcher：TLS ClientHello（SNI/ALPN）、HTTP1（方法/header 字段）、MCP（Streamable HTTP）等。要点：

- **保留 sniff 超时**：`MatchReadTimeout` 设 0（禁用）时，不发数据的连接会让匹配 goroutine 无限阻塞、`Serve` 关停悬挂（sniff 阶段 slowloris）。生产给一个合理超时。
- **TLS matcher 匹配的是 record 层版本**：`TLS(tls.VersionTLS13)` 永远匹配不到（record 版本恒为 0x0301~0x0303）。按 SNI/ALPN 匹配，别按 TLS1.3 版本。
- **MCP header-only 模式**覆盖不到 initialize 首包（尚无 session id / 协议版本头）；配合 path 匹配（`MCPStreamableHTTP("/mcp")`）更可靠。
- sniff 有内存放大防护（32KB 上限），首包越界/nil 有边界保护。

## session 连接池负载均衡（balancer 子包）

对多个 yamux Session 做连接池 + 负载均衡：

```go
import "cnb.cool/zishuo/yamux/balancer"

strat, _ := balancer.NewStrategy("round_robin")   // 或 weighted / affinity / least_conn
pool := balancer.New(balancer.Config{Strategy: strat})
ref, _ := pool.Add(session, balancer.SessionOptions{...})
conn, _ := pool.Open(ctx, route)        // 按策略选 session 开流
stream, _ := pool.OpenStream(ctx, route)
pool.DrainSession(key, reason) / ResumeSession(key) / Remove(key) / CloseSession(key)
```

要点：

- **有状态策略每 Pool 独占实例**：Weighted/Affinity 内部以 sessionKey 为主键维护状态，而 session key 仅 Pool 内唯一。别把同一个有状态 Strategy 实例传给多个 Pool（跨 Pool 状态污染 / affinity 误解绑）。RoundRobin/LeastConn 无状态可共享。
- 池内有健康标记、失败退避、探测恢复；不健康 session 冷却后会被重新探测。

## 传输适配（websocket / kcp）

把 WebSocket / KCP 连接当作 yamux 的底层传输：

```go
import "cnb.cool/zishuo/yamux/websocket"   // 或 .../kcp
// 用适配器把 ws/kcp conn 包成 io.ReadWriteCloser，再 yamux.Server/Client
```

- **WebSocket 单读单写约束**：底层 gorilla/coder websocket 要求同一时刻单读单写；适配器已串行化，但接入自定义 FramedConn 时须保证 `WriteControl` 可与写路径并发。
- 默认只收二进制帧（文本帧按配置拒绝）。
- KCP 是 UDP-based，ctx 不感知拨号（KCP 特性），有超时兜底。

## realip：真实客户端 IP

```go
import "cnb.cool/zishuo/yamux/realip"

ip := realip.FromHTTPRequestWithPeerAddr(r, peerAddr, opts)
```

⚠️ **信任边界**（安全关键）：

- 从 `X-Forwarded-For`/`X-Real-IP`/厂商头解析客户端 IP，只有当**上游可信代理会剥离伪造值**时才可信。
- 通用反代（nginx/HAProxy/Envoy 默认）**不剥离**厂商 connecting-ip 头（CF-Connecting-IP、True-Client-IP 等），会原样透传攻击者伪造的值。
- **按实际 CDN 显式配置信任的头**，配好 `TrustedProxyCIDRs`（可信代理网段），别默认信任所有厂商头。
- 链式头（XFF）内置右向左逐跳剥离；单值头取最靠近本机的实例。基于 ClientIP 做 allowlist/限流/审计前务必确认信任链正确。
