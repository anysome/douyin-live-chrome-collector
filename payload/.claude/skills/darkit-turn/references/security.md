# 安全：SSRF 防护、TLS、端口

TURN relay 天生是"代客户端连接任意 peer"的能力，若不设防会成为打内网的跳板（SSRF）与流量放大器。本模块有 secure-by-default，但有几个必须理解的点。

## Peer 拒绝列表（SSRF 防护核心）

`DefaultConfig` 默认拒绝以下危险网段，relay 不会连向它们：

```
0.0.0.0/8, 127.0.0.1/8, 10.0.0.0/8, 169.254.0.0/16（云元数据）,
172.16.0.0/12, 192.168.0.0/16, ::/128, ::1/128, fc00::/7, fe80::/10
```

- **`WithDenyPeers(cidrs...)` 是追加语义**：在默认防护基础上再增加，不会清空默认。这是 secure-by-default 的关键——用户"多拒绝一个网段"不会意外放开内网。
- **`WithReplaceDenyPeers(cidrs...)` 整体替换**：清除默认防护，仅用于确需 relay 到内网/环回的受控场景（本地测试、内网专用 relay）。生产慎用。
- **不配置任何 deny = 使用默认防护**（不是"允许全部"）。

## TLS 边界

- `WithTLS(cert, key)` = TURNS-over-TCP，只加密 TCP 通道；UDP relay/控制仍明文（无 DTLS）。
- MinVersion TLS 1.2，强 ECDHE-AEAD 套件，不设 InsecureSkipVerify，服务端不要求 mTLS（对 TURNS 是正确设计）。
- 要求 UDP 也加密时，需在网络层（如 IPsec/WireGuard）补充，或知晓 UDP 明文风险。

## 认证与禁用

- 生产务必启用认证（`WithExternalAuth` 或内部认证），别裸奔 relay。
- 禁用用户注意 `BlacklistTTL >= CredentialTTL`（模块会自动上调），否则禁用可被绕过。详见 `auth-and-users.md`。

## 端口与 DoS

- `WithPortRange` 限定 relay 端口，配合防火墙收敛暴露面。
- 端口范围必须非零且有序，直接构造 `RelayAddressGeneratorPortRange` 时自行保证（否则分配 panic）。
- 长期运行 + 高基数 userID（如按连接方动态签发）时，注意用户表/黑名单的清理（`CleanupInactiveUsers` / `StartCleanupRoutine`），避免内存无界增长。

## 日志

`slog` 只记录 peer/客户端地址，不记录共享密钥、私钥、证书内容。日志级别与格式经 `WithLogging` 配置。
