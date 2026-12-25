# 认证与用户管理

## 两种认证

- **外部 REST 认证**（`WithExternalAuth(secret)`）：基于共享密钥的 HMAC 凭证（TURN REST API 风格），username = `timestamp:userID`，password = HMAC。配 `ServerManager` 管理用户。
- **内部认证**：不配 `WithExternalAuth` 时的默认路径，凭证绑定客户端 IP。

## ServerManager（外部认证用户生命周期）

```go
server, _ := turn.New(turn.WithExternalAuth("secret"), /* ... */).Start()
mgr := turn.NewServerManager(server, cfg)   // cfg 来自 builder.Config()

// 签发凭证
username, password, err := mgr.CreateUser("alice", clientIP)

// 禁用/启用
mgr.DisableUser("alice")   // 加入黑名单，凭证立即失效
mgr.EnableUser("alice")    // 解除黑名单，原凭证恢复

// 查询
info, err := mgr.GetUser("alice")
users := mgr.ListUsers()
stats := mgr.GetStats()

// 清理不活跃用户
n := mgr.CleanupInactiveUsers(inactiveTime)
mgr.StartCleanupRoutine(interval, inactiveTime)  // 后台定期清理

mgr.Stop(ctx)   // 停止
```

## ⚠️ 禁用与 TTL（安全要点）

外部认证下 `DisableUser` 靠**黑名单**生效（认证热路径查黑名单，不查用户表的 IsDisabled 标记）。两个 TTL：

- `CredentialTTL`（默认 24h）：签发的凭证有效期。
- `BlacklistTTL`（默认 24h）：黑名单条目有效期。

关键约束：**`BlacklistTTL` 会在 PrepareForStart 中被自动上调至不小于 `CredentialTTL`**。否则黑名单先到期而凭证仍有效，被禁用户可凭旧凭证重新通过认证（禁用绕过）。所以：

- 别把 `BlacklistTTL` 配得比 `CredentialTTL` 短以图"快速解禁"——会被自动上调并告警。
- 需要立即解禁用 `EnableUser`（主动清黑名单），而不是等黑名单到期。

## 凭证绑定客户端 IP

内部认证的凭证会绑定签发时的客户端 IP，异地复用会被拒，降低凭证被盗用的风险。
