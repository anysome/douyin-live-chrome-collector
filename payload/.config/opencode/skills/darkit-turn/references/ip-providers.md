# relay 对外地址来源（ipdns）

relay 必须知道自己对客户端广告的公网地址（XOR-RELAYED-ADDRESS）。三种来源，**必须至少配一种**，否则启动失败。

## 1. 静态 IP（最简单）

```go
turn.WithExternalIP("203.0.113.10")             // 单个
turn.WithExternalIP("203.0.113.10", "2001:db8::1") // v4 + v6
```

底层是 `ipdns.NewStatic(ips...)`。注意：**每个地址族只取最后一个**，传多个同族 IP 时前者被覆盖。

## 2. STUN 探测（NAT 后部署）

```go
turn.WithSTUNProbe("stun.l.google.com:19302")
```

底层 `ipdns.NewProber(stun, nat1to1)` 通过 STUN 往返探测公网映射地址。适合 relay 在 NAT/云环境、公网 IP 不固定或需运行时发现的场景。探测结果带缓存与失败退避。

## 3. DNS 域名解析

配置域名，运行时解析出 A/AAAA 记录作为 relay 地址（`ipdns.DNS`）。结果缓存 ~1 分钟，失败有退避。

## 4. 自定义 Provider

```go
turn.WithIPProvider(myProvider)   // 实现 ipdns.Provider 接口：Get() (v4, v6 net.IP, err error)
```

## 缓存与退避语义

- 静态：不变，无网络开销。
- STUN/DNS：成功结果缓存 TTL（STUN 有 cacheTTL，DNS ~1min），**失败也纳入退避窗口**（窗口内返回缓存错误，不高频重试打爆上游）。
- 并发调用经 singleflight 合并，同一时刻只发起一次真实解析/探测。

## 安全提示

STUN/DNS 解析出的地址若为私网/环回/链路本地（被投毒、误配、rebinding），会被广告为 relay 地址。生产建议：优先静态公网 IP；用 STUN/DNS 时确保来源可信。`Prober` 在 NAT1to1 模式下会对私网地址告警/拒绝。
