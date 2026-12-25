---
name: darkit-certmagic
description: CertMagic（github.com/caddyserver/certmagic 的本地 fork）自动 HTTPS/TLS 证书管理库接入指南。当需要给 Go 服务加自动 HTTPS、ACME 自动申请/续期证书(Let's Encrypt/ZeroSSL)、按需证书(on-demand TLS)、通配符证书、证书缓存与存储、OCSP stapling、DNS/HTTP/TLS-ALPN challenge，或对接本 fork 的自定义日志接口/域名策略/按需计划时，务必使用本 skill。它同时给出本 fork 相对上游的二开差异与安全约束。
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-certmagic — 自动 HTTPS / ACME 证书管理

本模块是 `github.com/caddyserver/certmagic`（Caddy 的证书管理核心）的**本地 fork**,在上游基础上有若干二开:移除 zap 改用自定义 `Logger` 接口、域名策略(DomainPolicy)、按需证书计划接口(OnDemand planning)、并发死锁/竞态修复。绝大部分 API 与上游一致。

## 最简用法

```go
package main

import "github.com/caddyserver/certmagic"

func main() {
	// 一行获得自动 HTTPS（自动申请+续期证书、OCSP stapling、自动 challenge）
	certmagic.DefaultACME.Email = "you@example.com"
	certmagic.DefaultACME.Agreed = true
	err := certmagic.HTTPS([]string{"example.com", "www.example.com"}, myHandler)
	if err != nil {
		log.Fatal(err)
	}
}
```

更细粒度：

```go
cfg := certmagic.NewDefault()
cfg.Storage = &certmagic.FileStorage{Path: "/var/lib/mycerts"} // 私钥落盘 0600、目录 0700、原子写
if err := cfg.ManageSync(ctx, []string{"example.com"}); err != nil { ... }
tlsConfig := cfg.TLSConfig() // 塞进 http.Server{TLSConfig: ...}
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| `Config` | 一套证书管理配置（存储、Issuer、OnDemand、Logger…）。`NewDefault()` / `New(cache, template)` |
| `Cache` | 内存证书缓存,握手时按 SNI 命中,后台维护(续期/OCSP 刷新) |
| `Issuer` | 证书签发者:`ACMEIssuer`(Let's Encrypt 等)、`ZeroSSLIssuer` |
| `Storage` | 证书/密钥/账户持久化,默认 `FileStorage`;接口支持分布式锁(集群多实例协调) |
| `OnDemandConfig` | 按需 TLS:握手时才为该 SNI 申请证书,受 Policy/allowlist 约束 |
| `Logger` | **本 fork 二开**:自定义结构化日志接口(替代上游 zap),`nil` 安全 |

## 关键方法

```go
// 托管域名（申请+续期）
cfg.Manage(ctx, domains)      // 异步
cfg.ManageSync(ctx, domains)  // 同步，返回前确保证书就绪
cfg.Unmanage(domains)

// 直接拿 TLS 配置 / listener
cfg.TLSConfig()
certmagic.HTTPS(domains, handler)
certmagic.TLS(domains)
certmagic.Listen(domains)     // 支持监听文件描述符（fd/N），见 solvers.go robustTryListen

// 手动获取/续期/吊销
cfg.ObtainCertSync(ctx, domain)
cfg.RenewCertSync(ctx, domain, false)
cfg.RevokeCert(ctx, domain, reason, interactive)
```

## 本 fork 二开与安全约束（重要）

- **自定义 Logger**：本 fork 用 `certmagic.Logger` 接口而非 zap。构造 `Config` 时若不经 `New/NewDefault`（直接 `Config{}` 字面量）需自己设 `Logger`,否则某些路径可能 nil；推荐总是走 `New*` 工厂(内部兜底 `defaultLogger`)。
- **按需证书默认 fail-open**：本 fork 的域名策略模型下,`OnDemand.Policy == nil` 且未经 `Manage` 填充 allowlist 时,会**放行任意握手 SNI** 触发按需签发。**生产务必显式配置 `OnDemand.Policy`**(DomainPolicy/DecisionFunc)或只对受管域名开按需,否则伪造 SNI 洪泛可耗尽账号级 ACME 限流预算、造成自 DoS。
- **私钥安全**：`FileStorage` 私钥/证书落盘 `0o600`、目录 `0o700`、原子写(temp+rename),随机源 `crypto/rand`,密钥不入日志——这条链路是干净的。
- **分布式部署**：多实例共享同一 `Storage`(如共享文件系统/自定义分布式存储)时,内建分布式锁避免重复签发;`releaseLock` 用 `context.WithoutCancel` 保证 ctx 取消后仍能解锁。
- **通配符**：按需签发只允许精确名或其**单层左通配父域**(`*.example.com`),无法从 `a.b.example.com` 越权拿 `*.example.com`。

## 参考文档

- `references/config-and-storage.md` — Config 字段、Issuer 配置、Storage 接口与分布式锁、OnDemand 策略、集群部署要点。

需要确认真实签名/行为时,到 workspace 读 `certmagic.go`、`config.go`、`handshake.go`、`acmeissuer.go`、`ondemand.go`、`ondemand_policy.go`、`filestorage.go`、`logger.go`。
