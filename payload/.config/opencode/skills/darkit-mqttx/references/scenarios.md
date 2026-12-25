# darkit-mqttx 场景模板索引

所有代码模板以 **`.go.tmpl`** 后缀存放在 `templates/` 目录。文件内含示例占位值（broker 地址、认证、ClientID、topic 等），复制后替换占位即可使用。这些是模板而非可直连的生产代码。

## 使用方式

1. 按场景在下表找到对应 `.go.tmpl` 文件。
2. 复制到你的项目（如 `cmd/mqttx-demo/main.go`）。
3. 替换占位值：`broker.example.com`、`username/password`、`ClientID`、topic filter、文件/Redis 地址等。
4. `go mod tidy && go run .`。

## 模板清单

| # | 场景 | 文件 | 何时用 |
|---|------|------|--------|
| 1 | 生产骨架 | `templates/01-production-skeleton.go.tmpl` | 任何新项目的起点：信号监听 + 优雅关闭 |
| 2 | Route 四模式 | `templates/02-route-patterns.go.tmpl` | 对比 Handle/HandleTo/Listen/ListenTo 选哪个 |
| 3 | 多 handler 精确管理 | `templates/03-multi-handler.go.tmpl` | 同 topic 多消费者、按 ID 增删 |
| 4 | 跨会话转发 | `templates/04-forwarder.go.tmpl` | 边缘→云、A 会话消息搬到 B 会话 |
| 5 | TLS / 双向 TLS | `templates/05-tls-mtls.go.tmpl` | 安全连接、mTLS、证书热重载 |
| 5b | Payload 加密 | API 直接使用 `PayloadEncryption(key)` | 发布自动加密，订阅自动解密 |
| 6 | 文件持久化 | `templates/06-file-persistence.go.tmpl` | 单机进程重启后恢复订阅 |
| 7 | Redis 持久化 | `templates/07-redis-persistence.go.tmpl` | 多实例共享会话状态 |
| 8 | 共享订阅 | `templates/08-mqtt5-shared-subscription.go.tmpl` | 消费者组负载均衡（broker 需支持 `$share`） |
| 9 | Prometheus 指标 | `templates/09-prometheus-endpoint.go.tmpl` | 对接监控（counter/gauge/延迟 summary） |
| 10 | 事件监听 | `templates/10-event-listening.go.tmpl` | 监控连接/断开/状态变化 |
| 11 | 错误恢复 + 熔断 | `templates/11-error-recovery.go.tmpl` | 处理发布失败、熔断降级 |

## 各模板的关键参数与注意点

**1. 生产骨架**：`KeepAlive(60)` / `Timeouts(10,30)` / `WaitForAllSessions(30s)` 是健康默认；`m.Close()` 是终态。

**2. Route 四模式**：同步用 `Handle`（无队列，最快）；异步用 `Listen`（channel，满则丢/死信）。所有 Route 必须 `defer Stop()`。

**3. 多 handler**：`SubscribeWithID` 拿 subID；`UnsubscribeByID` 只解绑单个，最后一个移除才取消 broker 订阅；对不存在的 subID 是 no-op。

**4. 转发器**：`TopicMap` 精确映射（通配源未命中则保留原 topic）；`BufferSize` 默认 100，高频调大；`DeadLetter` 可选。

**5. TLS**：双向用 `EnhancedTLSConfig`，单向用 `SecureConnect`；`WithAutoReload(true, 1m)` 启用证书热重载；客户端证书仅支持 PEM。

**5b. Payload 加密**：调用 `PayloadEncryption(key)` 即可。上游仍正常 `Publish/Subscribe`，MQTTX 负责 payload 自动加解密；topic 不加密。

**6/7. 持久化**：仅持久化**订阅列表**与会话元信息；务必 `CleanSession=false` + `ResumeSubs=true` + 稳定 `ClientID`；file 模式会启用 Paho file store，QoS 离线投递仍靠 broker。

**8. 共享订阅**：参数顺序 `(group, topic, handler, qos)`；会订阅 `$share/<group>/<topic>`，不需要 `WithMQTT5`，但 broker 必须支持共享订阅。

**9. Prometheus**：`Export`（管理器级）+ `ExportWithSession`（会话级）；延迟走 summary（p50/p90/p95/p99）。

**10. 事件**：`OnEvent` 返回取消函数必须 `defer` 调用；派发同步，慢处理请 `go` 出去。

**11. 错误恢复**：`IsTemporary` 判可重试；`errors.Is(err, ErrCircuitOpen)` 判熔断；`ErrorStats()` / `ActiveErrors()` 观测状态。

## 找不到合适模板？

按 API 自由组合，参考 `references/api-reference.md` 查签名，`references/pitfalls.md` 查边界与坑。或在项目 `examples/` 目录找更多完整示例（benchmark / advanced_routing / mqtt5_auth 兼容 helper 等）。
