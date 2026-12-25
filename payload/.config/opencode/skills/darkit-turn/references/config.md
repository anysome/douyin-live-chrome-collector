# 配置：函数式选项与启动

`turn.New(opts ...Option)` 返回 `*ServerBuilder`，链式调用 `.Start()` / `.StartTLS()` 启动。

## 全部选项（Option）

```go
turn.WithRealm(realm string)             // 认证领域（默认有兜底值）
turn.WithAddress(address string)         // 监听地址，如 "0.0.0.0:3478"
turn.WithPortRange(min, max uint16)      // UDP relay 端口范围
turn.WithTCPPortRange(min, max uint16)   // TCP relay(RFC 6062) 端口范围；不设则与 UDP 共用
turn.WithExternalIP(ips ...string)       // relay 对外广告的公网 IP（静态）
turn.WithIPProvider(p ipdns.Provider)    // 自定义地址来源（见 ip-providers.md）
turn.WithSTUNProbe(stunServer string)    // 用 STUN 探测对外 IP（NAT 后部署）
turn.WithExternalAuth(secret string)     // 启用 REST 外部认证（HMAC 共享密钥）
turn.WithTLS(certFile, keyFile string)   // 启用 TURNS-over-TCP（仅 TCP 加密）
turn.WithDenyPeers(cidrs ...string)      // 追加 peer 拒绝网段（见 security.md）
turn.WithReplaceDenyPeers(cidrs ...string) // 整体替换拒绝列表（清默认防护，谨慎）
turn.WithLogging(format, level string)   // 日志：format=text/json, level=debug/info/warn/error
turn.WithDebug()                         // 调试模式
```

## 启动

```go
b := turn.New(opts...)
server, err := b.Start()      // 明文 TURN/STUN（UDP + TCP）
server, err := b.StartTLS()   // TURNS（TCP 加密；UDP 仍明文）
cfg, err := b.Config()        // 只取解析后的配置，不启动
defer server.Stop()           // 或 server.Stop(ctx) 带超时
```

`Stop(ctx ...context.Context)` 支持传入超时 ctx；shutdown 在后台执行，ctx 到期即返回。

## 端口范围要点

- `WithPortRange(min, max)`：`min`/`max` 必须非零且 `min ≤ max`，否则被拒绝并回退默认。
- UDP 与 TCP 可分离：`WithTCPPortRange` 单独限定 RFC 6062 的 TCP relay 端口。
- 直接构造导出的 `RelayAddressGeneratorPortRange{...}` 时，务必保证 MinPort/MaxPort 非零且有序（否则 relay 分配会 panic）——优先走 `WithPortRange`。

## 默认配置

`turn.DefaultConfig()` 返回带合理默认值的 `Config`（含默认的 peer 拒绝列表、CredentialTTL/BlacklistTTL=24h 等）。`New()` 从它起步再应用选项。

## TLS 说明

`WithTLS(cert, key)` 仅对 TCP 生效（TURNS-over-TCP），MinVersion TLS 1.2 + 强 ECDHE-AEAD 套件。**同地址的 UDP 控制/relay 仍是明文**（无 DTLS）——要求全链路加密时需知晓，或在网络层补充。
