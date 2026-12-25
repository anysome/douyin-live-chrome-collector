---
name: darkit-turn
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/turn` — a Go TURN/STUN relay server built on pion/turn v5, with functional-options config, RFC 5766 UDP relay + RFC 6062 TCP relay, port-range allocation, REST-style external auth (HMAC credentials), internal auth, per-peer deny lists (SSRF protection), TLS (TURNS-over-TCP), and a ServerManager for user lifecycle. Triggers on: building a TURN/STUN server, `turn.New`/`WithRealm`/`WithPortRange`/`WithExternalIP`/`WithExternalAuth`/`WithTLS`/`WithDenyPeers`, `ServerBuilder.Start`/`StartTLS`, `ServerManager` (CreateUser/DisableUser/CleanupInactiveUsers), `RelayAddressGeneratorPortRange`, ipdns providers (static IP / DNS / STUN probe), or relay allocation/permission/credential issues. Use it even when the user just says 'stand up a TURN relay in Go', 'STUN server with external IP', 'WebRTC TURN with auth', or names the module without spelling out the API."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-turn

本 Skill 是 `github.com/darkit/turn` 的 **接入入口法阵**，不是全文 API 手册：

- 先帮你判断任务落在哪条能力链
- 只加载当前任务最小必要的 `references/` 文档
- 直接给可复制的上手模板（`assets/examples/`）
- 提前挡掉几个真实存在、极易踩的安全坑（DenyPeers 覆盖、内网 relay、TTL 绕过）

模块定位：基于 pion/turn v5 的 **Go TURN/STUN relay 服务器**。函数式选项配置，支持 UDP relay(RFC 5766) + TCP relay(RFC 6062)、端口范围分配、REST 外部认证(HMAC)、内部认证、peer 拒绝列表(SSRF 防护)、TLS，并有 ServerManager 管理用户生命周期。

## 何时触发

任务涉及以下任一场景即使用：

- 基于 `github.com/darkit/turn` 搭建/修改 TURN/STUN relay
- `turn.New(opts...)` + `WithRealm/WithAddress/WithPortRange/WithExternalIP/WithExternalAuth/WithTLS/WithDenyPeers` 等选项
- `ServerBuilder.Start()` / `StartTLS()` 启动
- `ServerManager`：CreateUser/DisableUser/EnableUser/ListUsers/GetStats/CleanupInactiveUsers/StartCleanupRoutine/Stop
- 端口范围分配 `RelayAddressGeneratorPortRange`（UDP/TCP 分离）
- relay 对外地址来源：`ipdns` 的静态 IP / DNS 解析 / STUN 探测
- WebRTC 的 TURN 服务端、外部认证凭证、permission/channel、SSRF/内网 relay 排查
- 为该模块写示例、文档、测试

## 默认工作方式

1. 先从**调用方视角**理解任务，而不是从内部实现展开
2. 优先读 `references/` 里最贴近任务的**一个**文件，别一次性全读
3. 优先复用 `assets/examples/` 的模板
4. 需要核对真实行为时，再到当前 workspace 搜 live code 与测试

## 最小心智模型

```
turn.New(opts...)  →  *ServerBuilder
   .Start()     启动明文 TURN/STUN（UDP+TCP），返回 Server
   .StartTLS()  启动带 TLS 的 TURNS（仅 TCP 加密，UDP 仍明文）

ServerManager（可选，用于外部认证的用户管理）：
   NewServerManager(server, config)
   .CreateUser(userID, clientIP) → (username, password)  // 签发 HMAC 凭证
   .DisableUser(userID) / .EnableUser(userID)
   .StartCleanupRoutine(interval, inactiveTime)
```

- **relay 对外地址**由 `ipdns.Provider` 决定：静态 IP（`WithExternalIP`）、DNS 域名解析、或 STUN 探测（`WithSTUNProbe`）。客户端拿到的 XOR-RELAYED-ADDRESS 就来自它。
- **认证两种**：外部 REST 认证（`WithExternalAuth(secret)`，HMAC 凭证，配 ServerManager）或内部认证。
- **端口范围**：`WithPortRange(min,max)`（UDP）、`WithTCPPortRange(min,max)`（TCP relay，RFC 6062）。

## 30 秒上手

```go
package main

import (
	"log"
	"github.com/darkit/turn"
)

func main() {
	server, err := turn.New(
		turn.WithRealm("turn.example.com"),
		turn.WithAddress("0.0.0.0:3478"),
		turn.WithExternalIP("203.0.113.10"),       // relay 对外广告的公网 IP
		turn.WithPortRange(49152, 65535),          // relay 端口范围
		turn.WithExternalAuth("your-shared-secret"), // REST 认证共享密钥
		turn.WithDenyPeers("100.64.0.0/10"),        // 追加拒绝网段（默认已拒私网/环回）
	).Start()
	if err != nil {
		log.Fatal(err)
	}
	defer server.Stop()
	select {}
}
```

完整可运行版本见 `assets/examples/basic.go`。

## 能力路由：先读哪个 reference

| 任务 | 读这个 |
|---|---|
| 全部函数式选项、端口范围、地址来源、TLS 配置 | `references/config.md` |
| 外部认证、ServerManager 用户生命周期、凭证与禁用 | `references/auth-and-users.md` |
| relay 对外地址（静态/DNS/STUN）、ipdns 提供者 | `references/ip-providers.md` |
| 安全：DenyPeers/SSRF 防护、TLS 边界、端口耗尽 | `references/security.md` |

## 五个最容易踩的坑（务必先看）

1. **`WithDenyPeers` 是追加语义**：DefaultConfig 已默认拒绝环回/私网/链路本地/云元数据网段（防 relay 被用作 SSRF 打内网）。`WithDenyPeers` 在其基础上**追加**，不会清空默认防护。确需 relay 到内网/环回（如本地测试）用显式的 `WithReplaceDenyPeers` 整体替换。

2. **不配 ExternalIP/DNS/STUN 会启动失败**：relay 必须知道自己的对外地址。三选一：`WithExternalIP(ip)`、DNS 域名、`WithSTUNProbe(stunServer)`。

3. **禁用用户要注意 TTL**：外部认证下 `DisableUser` 靠黑名单，`BlacklistTTL` 会被自动上调到不小于 `CredentialTTL`，保证禁用在凭证有效期内不被绕过。别把 BlacklistTTL 配得很短以为能"快速解禁"。

4. **StartTLS 只加密 TCP**：`WithTLS` 是 TURNS-over-TCP，同端口的 UDP relay 仍是明文（无 DTLS）。要求全链路加密时需知晓这一点。

5. **端口范围必须非零且 min ≤ max**：直接构造 `RelayAddressGeneratorPortRange` 时 MinPort/MaxPort 为 0 会导致 relay 分配 panic；走 `WithPortRange` 有校验，但手写该导出类型要自行保证。

## 核对真实行为

```bash
grep -rn 'func New(opts\|func (b \*ServerBuilder)' builder.go   # 构造与启动
grep -rn 'func With' builder.go                                 # 所有选项
```

源码即真理源，示例/文档漂移时以 live code 为准。
