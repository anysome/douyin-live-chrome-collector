# 连接池：语义与调优

manager 到每个后端 target 维护一个连接池，自动复用 TCP 连接以降低建连开销。绝大多数场景不用直接碰 `ConnectionPool`，只需通过 `PoolConfig`（代码）或 YAML `connection_pool:` 调参。

## PoolConfig

```go
protoplex.DefaultPoolConfig = protoplex.PoolConfig{
	MaxIdleConns:            10,               // 每 target 最大空闲连接
	MaxActiveConns:          100,              // 每 target 最大活跃连接（配额上限）
	IdleTimeout:             5 * time.Minute,  // 空闲多久后回收
	ConnectionTimeout:       10 * time.Second, // 建连超时
	KeepAliveInterval:       30 * time.Second, // TCP keepalive
	MaxConnLifetime:         30 * time.Minute, // 连接最长寿命，超过不再复用
	EnableHealthCheck:       true,             // 起后台健康检查协程
	HealthCheckInterval:     time.Minute,
	GracefulShutdownTimeout: 60 * time.Second, // 热重载时旧池优雅关闭超时
}
```

CLI 入口通过 `protoplex.DefaultPoolConfig = cfg.Pool` 把 YAML 的池配置生效到全局默认，再由 manager 使用。

## 语义要点

- **活跃配额是硬上限**：每 target 的活跃连接由信号量（`permits` 通道，容量 = `MaxActiveConns`）控制。取连接前先申请配额，配额耗尽时 `GetConnection` 会阻塞等待（受传入 ctx 超时约束），并记录等待时长直方图。
- **空闲复用**：连接用完归还到空闲池（未超寿命/未超空闲超时/健康），下次同 target 优先复用。
- **健康判定基于时间**：`IdleTimeout` / `MaxConnLifetime` 到期即淘汰。注意它**不做主动探活 read/write**——后端 RST 但未超时的连接仍可能被复用一次后失败，调用方应对首个请求失败有重试预期。
- **优雅关闭**：热重载重建连接池时，旧池后台驱逐空闲连接、等待活跃连接自然结束（上限 `GracefulShutdownTimeout`），不中断在途转发。

## 调优建议

| 症状 | 调整 |
|---|---|
| 高并发下 `GetConnection` 等待多、`wait_timeouts` 上升 | 调大 `MaxActiveConns` |
| 后端连接数被打满 | 调小 `MaxActiveConns` / `MaxIdleConns` |
| 复用率低、频繁建连 | 调大 `MaxIdleConns`、`IdleTimeout` |
| 后端有连接寿命上限（如 LB 60s 断连） | 把 `MaxConnLifetime` 设得比它短 |
| 短连接洪峰后内存回收慢 | 调小 `IdleTimeout` |

## 直接使用（少见）

自定义拓扑时可独立建池：

```go
cp := protoplex.NewConnectionPool(protoplex.DefaultPoolConfig)
defer cp.Close()
conn, err := cp.GetConnection(ctx, "127.0.0.1:6379")
// 用完 conn.Close() 归还（不是真关，是回池）
metrics := cp.GetMetrics()
cp.CloseIdleConnections()  // 主动驱逐空闲，优雅关闭前减少等待
```

> 注意：池化连接的 `Close()` 语义是"归还"而非"真关"，且已做幂等保护——重复 Close 不会导致配额重复归还或空闲池重复项。真正想关闭底层 socket，需拿到并关闭底层 `net.Conn`。
