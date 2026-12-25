# Config、Issuer、Storage 与集群部署

## Config 常用字段

```go
type Config struct {
	RenewalWindowRatio float64          // 剩余寿命低于该比例时续期（默认 ~1/3）
	MustStaple         bool
	Issuers            []Issuer         // 签发者，按序尝试
	Storage            Storage          // 持久化后端，默认 FileStorage
	OnDemand           *OnDemandConfig  // 按需 TLS
	Logger             Logger           // 本 fork 自定义日志接口
	// ...
}
```

推荐通过工厂创建，内部会兜底 Logger、Cache 等：

```go
cache := certmagic.NewCache(certmagic.CacheOptions{
	GetConfigForCert: func(cert certmagic.Certificate) (*certmagic.Config, error) {
		return cfg, nil
	},
})
cfg := certmagic.New(cache, certmagic.Config{Storage: myStorage})
```

## Issuer

```go
// ACME（Let's Encrypt / 任意 ACME CA）
acme := certmagic.NewACMEIssuer(cfg, certmagic.ACMEIssuer{
	CA:     certmagic.LetsEncryptProductionCA, // 或 Staging 调试
	Email:  "you@example.com",
	Agreed: true,
	// DNS01Solver / DisableHTTPChallenge / DisableTLSALPNChallenge ...
})
cfg.Issuers = []certmagic.Issuer{acme}

// ZeroSSL
zero := certmagic.NewZeroSSLIssuer(cfg, certmagic.ZeroSSLIssuer{APIKey: "..."})
```

- CA URL 对非 internal 主机强制 HTTPS。
- ACME 有 per-account 请求限流(RateLimitEvents/Window),集群共享账户时注意预算。

## Storage 接口与分布式锁

```go
type Storage interface {
	Lock(ctx, key) error
	Unlock(ctx, key) error
	Store(ctx, key, value) error
	Load(ctx, key) ([]byte, error)
	Delete(ctx, key) error
	Exists(ctx, key) bool
	List(ctx, prefix, recursive) ([]string, error)
	Stat(ctx, key) (KeyInfo, error)
}
```

- 默认 `FileStorage{Path}`:私钥 0600、目录 0700、原子写(temp+rename)。
- **多实例集群**:所有实例配同一个共享 Storage(共享 FS 或自定义分布式实现),内建锁保证同一域名不被并发重复签发。
- 存储 key 到路径的映射经 `Safe`(小写化 + 去 `..` + 剥离非 `\w@.-` 字符)防目录穿越;**自定义 Storage 或新增 key 构造点时务必复用 `Safe`**。
- `FileStorage.CleanStaleLocks` 建议只在进程重启/离线维护时调用(在线调用有误删刚刷新锁的 TOCTOU 窗口)。

## OnDemand 策略（生产必配）

```go
cfg.OnDemand = &certmagic.OnDemandConfig{
	// 二选一：DecisionFunc 或结构化 Policy
	DecisionFunc: func(ctx context.Context, name string) error {
		if !myAllowlist(name) {
			return fmt.Errorf("domain not allowed: %s", name)
		}
		return nil // 返回 nil 才允许为该 SNI 签发
	},
}
```

**默认 fail-open 警告**:不配 Policy/DecisionFunc 且未经 `Manage` 填充受管名单时,任意握手 SNI 都会触发按需签发。生产环境必须显式约束,否则:
- 伪造 SNI 洪泛耗尽账号级 ACME 限流预算,饿死合法域名;
- 消耗 storage 锁 / goroutine,形成自 DoS。

## 后台维护

- Cache 启动后台 goroutine 定期扫描:临近过期续期、OCSP staple 刷新、ARI(ACME Renewal Info)刷新。
- 续期任务经内部 jobManager 异步执行,带指数退避重试(最长 30 天)。
- 优雅停止:释放 Config/Cache 时后台 goroutine 随 stop 信号退出。
