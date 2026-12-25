# 安全：限流 / IP 名单 / DDoS

准入检查在每条连接被识别**之前**执行（`SecurityManager.CheckConnection`）。通过 `WithSecurityConfig` 或 YAML `security:` 配置，运行时也可增删名单。

## SecurityConfig

```go
sc := protoplex.SecurityConfig{
	EnableRateLimit: true,
	RateLimit: protoplex.RateLimitConfig{
		RequestsPerSecond: 100,      // 每 IP 令牌速率
		BurstSize:         200,      // 突发容量
		WindowSize:        time.Minute,   // 连接计数滚动窗口
		CleanupInterval:   5 * time.Minute, // 过期记录清理周期
	},
	IPWhitelist:     []string{"10.0.0.0/8", "192.168.1.5"}, // 精确 IP 或 CIDR
	IPBlacklist:     []string{"1.2.3.4"},
	EnableDDoSGuard: true,
}

pm := protoplex.NewProtocolManager(protoplex.WithSecurityConfig(sc))
```

准入判定顺序（任一拒绝即断开）：

1. **黑名单**（精确 IP 或 CIDR 命中即拒）
2. **临时阻塞列表**（限流/DDoS 触发后临时封禁）
3. **白名单**（命中即放行，跳过后续限流/DDoS）
4. **速率限制**（每 IP 令牌桶；持续超限会被临时阻塞 15 分钟）
5. **DDoS 防护**（窗口内连接数远超阈值判定攻击，临时阻塞 30 分钟）

白名单/黑名单同时支持精确 IP（`192.168.1.5`）和 CIDR 网段（`10.0.0.0/8`），CIDR 在初始化时预解析缓存。

## 运行时管理（独立 SecurityManager）

`WithSecurityConfig` 内部会建一个 `SecurityManager`。若要在运行时增删名单或查状态，可自己持有一个：

```go
sm := protoplex.NewSecurityManager(sc)
defer sm.Close()   // 停清理协程

sm.AddToWhitelist("203.0.113.9")
sm.AddToBlacklist("1.2.3.4")
sm.RemoveFromWhitelist("203.0.113.9")
sm.BlockIP("5.6.7.8", 10*time.Minute)   // 手动临时封禁
sm.UnblockIP("5.6.7.8")

status := sm.GetIPStatus("1.2.3.4")     // map：是否黑白名单/阻塞/连接计数/令牌
stats := sm.GetSecurityStats()          // 总量指标 + 连接数分布
m := sm.GetMetrics()                    // 结构化指标快照
sm.UpdateConfig(newSC)                  // 热更新安全配置
```

所有方法并发安全（细粒度分域锁）。

## 与热重载协同

YAML `security:` 变更经 `pm.ApplyConfig` 会调用 `SecurityManager.UpdateConfig`，重建黑白名单、按需清空限流器。无需重启。
