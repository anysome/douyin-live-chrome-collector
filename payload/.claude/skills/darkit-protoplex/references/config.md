# 配置驱动与热重载

两种玩法：**代码内 Options** 或 **YAML 配置文件 + 热重载**。生产建议后者。

## 代码内 Options

`NewProtocolManager(opts ...Option)` 接受：

```go
protoplex.WithMaxConnections(n int)          // 最大并发连接
protoplex.WithBufferSize(size int)           // 转发缓冲区字节数
protoplex.WithIdentifyTimeout(d Duration)    // 读首包最长等待
protoplex.WithIdentifyMinBytes(n int)        // 识别所需最小字节数
protoplex.WithCacheTTL(d Duration)           // 协议识别缓存 TTL
protoplex.WithDialTimeout(d Duration)        // 连后端超时
protoplex.WithSecurityConfig(sc SecurityConfig)
```

## AppConfig 与 YAML 结构

`protoplex.AppConfig` 顶层字段：

```yaml
server:
  address: "0.0.0.0:9090"
  max_connections: 10000
  buffer_size: 32768
  identify_timeout: 5s
  identify_min_bytes: 1
  cache_ttl: 5m
  dial_timeout: 10s

protocols:                       # 每条对应一个 ProtocolSpec
  - name: "HTTP"
    type: "http"                 # 工厂键，见下表
    target: "127.0.0.1:8080"     # 裸 IP:PORT
    priority: 0                  # 0 = 用内置默认优先级（推荐）
    enabled: true

connection_pool:                 # 对应 PoolConfig，见 connection-pool.md
  max_idle_conns: 10
  max_active_conns: 100
  idle_timeout: 5m
  connection_timeout: 10s
  max_conn_lifetime: 30m
  enable_health_check: true

security:                        # 见 security.md
  enable_rate_limit: true
  rate_limit:
    requests_per_second: 100
    burst_size: 200
    window_size: 1m
    cleanup_interval: 5m
  ip_whitelist: ["10.0.0.0/8"]
  ip_blacklist: []
  enable_ddos_guard: true

metrics:                         # 见 observability.md
  enable_prometheus: true
  metrics_path: "/metrics"
  metrics_port: 9091
  enable_pprof: false
```

`protoplex.DefaultAppConfig()` 返回一份带合理默认值的 `*AppConfig`，改几个字段即可用。

### `type` 支持的工厂键（含别名）

`http`(=`webdav`/`http/webdav`/`http-webdav`)、`websocket`(=`ws`)、`tls`(=`https`)、`mqtt`、`redis`、`ssh`、`dns`、`ftp`、`smtp`、`sip`、`socks5`、`socks4`、`rtsp`、`rtmp`、`rdp`、`openvpn`、`turn`(=`stun`/`stun/turn`)。

自定义协议先 `protoplex.RegisterProtocol("name", factory)` 注册，YAML 才能引用（见 `protocols.md`）。

## ⚠️ 配置里的 priority 会覆盖内置默认值

`CreateProtocolFromSpec` 里：`if spec.Priority > 0 { protocol.Priority = spec.Priority }`。

也就是说 YAML 写了非零 `priority` 就**顶掉**内置优先级。这会重新引入协议遮蔽坑（见 `protocols.md`）：如果你给 `http` 配 `priority: 10`、给 `websocket` 配 `priority: 9`，WebSocket 又不可达了。

**建议**：要么所有协议 `priority: 0`（全用内置默认，已排好序），要么手动保证 **websocket/rtsp > http**。

## 从文件加载（一次性）

```go
import "github.com/darkit/protoplex/config"

cfg, err := config.Load("config.yaml")   // -> *protoplex.AppConfig
// ... 用 cfg 构造 manager、逐条 CreateProtocolFromSpec
config.Save("config.yaml", cfg)          // 回写
config.WriteExample("config.example.yaml") // 生成带默认值的示例
```

把 spec 变成协议：

```go
for _, spec := range cfg.Protocols {
	if !spec.Enabled {
		continue
	}
	if p := protoplex.CreateProtocolFromSpec(spec); p != nil {
		pm.AddProtocol(p)
	}
}
```

## 热重载（`config.Open` + `ApplyConfig`）

`config.Open` 返回一个会监听文件变化的 `*config.Manager`：

```go
cm, err := config.Open("config.yaml")   // 内部起 watcher 协程
if err != nil { log.Fatal(err) }
defer cm.Close()                          // 停 watcher

// 首次应用
pm.ApplyConfig(cm.Current())

// 订阅后续变更，运行时零中断热更新
go func() {
	for newCfg := range cm.Watch() {
		pm.ApplyConfig(newCfg)   // 重建协议表/连接池/安全/指标，双缓冲不中断活跃连接
	}
}()
```

`config.Open` 的可选项：`config.WithPollInterval(d)`、`config.WithReloadDelay(d)`。

`Manager` 方法：`Current()` 取当前配置、`Watch()` 拿变更通道、`Reload()` 手动重载、`Save()` 回写、`Path()`、`Close()`。

`pm.ApplyConfig(appCfg)` 会：更新 server 参数、重建 binary 缓冲池、更新安全配置、**双缓冲重建连接池**（旧池后台优雅关闭，不中断在途连接）、重建协议匹配器。全程持写锁，与热路径的读取并发安全。
