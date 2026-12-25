# darkit-mqttx 避坑指南

按遇到的现象分类。每条都基于源码核实，含原因、正确做法、错误示例。

## 目录
- [资源与生命周期](#资源与生命周期)
- [连接与重连](#连接与重连)
- [订阅与消息分发](#订阅与消息分发)
- [持久化](#持久化)
- [README 文档与实际 API 的差异](#readme-文档与实际-api-的差异)
- [并发与线程安全](#并发与线程安全)
- [性能](#性能)

---

## 资源与生命周期

### P1. Route 不 Stop → 订阅和 goroutine 泄漏
**现象**：长期运行后 broker 侧订阅越来越多，或 goroutine 数上涨。
**原因**：`Handle/HandleTo/Listen/ListenTo` 返回的 `*Route` 持有订阅 ID，不 `Stop()` 就不会解绑。
**正确**：
```go
route := m.Handle("topic", handler)
defer route.Stop()   // 必须有
```
**错误**：把 `route` 直接丢弃，或只 `m.UnsubscribeAll` 而不 `route.Stop()`。

### P2. OnEvent 返回的取消函数不调用 → handler 泄漏
**现象**：事件 handler 持续累积，同一事件被多次处理。
**正确**：
```go
unsub := m.OnEvent(mqttx.EventSessionConnected, handler)
defer unsub()   // 必须保留返回值并调用
```

### P3. Close 是终态，之后不能复用
**现象**：`m.Close()` 后再 `AddSession` 返回 `ErrManagerClosed`。
**原因**：`Close` 设置 closed 标志并清空会话表，是有意为之的终态。
**正确**：需要重启就 `m = mqttx.NewSessionManager()` 新建。

### P4. 关闭顺序错误
**正确顺序**：先停订阅/转发器 → 再 Close。
```go
registry.StopAll()   // Forwarder
route.Stop()         // Route
m.Close()            // 最后：断开会话 + 释放存储
```
反着来可能导致 Close 后转发器仍向已关闭会话发消息。

---

## 连接与重连

### P5. AddSession 后不等就发布 → ErrNotConnected
**现象**：`AddSession` 返回 nil，但紧接着 `Publish` 报 `ErrNotConnected`。
**原因**：`AddSession` 是异步连接，立即返回，连接在后台完成。
**正确**：
```go
_ = m.AddSession(opts)
if err := m.WaitForAllSessions(30 * time.Second); err != nil { /* ... */ }
```

### P6. 以为有指数退避可调 BackoffFactor
**现象**：调 `BackoffFactor` 不影响实际重连节奏。
**原因**：重连退避由 Paho 内部控制（受 `MaxReconnectInterval` 上限约束）。`BackoffFactor` 字段保留（向后兼容/日志），但不再参与计算。
**正确**：用 `MaxReconnectInterval` 控制退避上限；如需更精细控制，自行包一层。

### P7. Disconnect 后状态被自动重连翻转（已修复但需理解）
**现象**（历史）：`AutoReconnect=true` 时 `Disconnect()` 后状态可能被 paho 后台重连翻回 connected。
**现状**：已加 `stateClosed` 守卫，`handleConnect` 会拒绝在已关闭会话上回调。但仍建议：要彻底停就 `Close()`/`RemoveSession()`，而非裸 `Disconnect()`。

---

## 订阅与消息分发

### P8. UnsubscribeByID 误取消他人订阅（已修复）
**历史问题**：对不存在的 subID 调用也会向 broker 发 Unsubscribe。
**现状**：`RemoveSubscriptionByID` 改为三态返回，`UnsubscribeByID` 对"topic 或 subID 不存在"是 no-op，**不会误取消 broker 上他人的订阅**——可安全重试或重复调用。
**含义**：多个 Route 订阅同一 topic，各自 `Stop()` 只解绑自己持有的 subID，互不影响。

### P9. Listen 消费者用 for-range 退出（已修复）
**历史问题**：`Stop()` 不关闭 messages channel，`for range` 永不退出，goroutine 泄漏。
**现状**：`Stop()` 会关闭 channel，消费者 `for msg := range ch` 能正常退出。但注意：`Stop` 后不要再向 channel 发送（发送方内部用 `safeSend` 已做 recover 兜底）。

### P10. 同步 handler 阻塞消息分发
**现象**：`Handle` 的回调里做了慢 IO，后续消息延迟。
**原因**：`Handle`/`HandleTo` 在 paho 回调线程同步执行。
**正确**：慢处理改用 `Listen`（channel 异步）+ worker 池，或在 handler 内 `go` 出去（注意并发安全）。

### P11. 通道满导致丢消息
**现象**：`Listen` 的 `MessagesDropped` 增长。
**原因**：消费者跟不上，channel（默认 100）满。
**正确**：调大 `RouteConfig.BufferSize`；或启用死信 `DeadLetterPolicy` 捕获丢弃；或改 `Handle`（同步，无队列）。

---

## 持久化

### P12. 以为 QoS 离线消息会持久化
**现象**：进程重启后，离线期间的 QoS 1/2 消息没被恢复。
**原因**：本库的 `SessionState` **仅持久化订阅列表与会话元信息**，不存消息体（`Messages/QoSMessages/RetainedMessages` 为预留空字段）。
**正确**：QoS 离线消息可靠性靠：
1. broker 端 `CleanSession=false`（让 broker 保留离线消息）
2. 客户端 `ClientID` 稳定（重连同 ID 恢复会话）
3. file 模式下启用的 Paho file store（客户端侧 in-flight 状态）

### P13. 持久化开了但 broker 仍 CleanSession
**现象**：重连后订阅列表恢复了，但 broker 不推送离线消息。
**正确**：`opts.ConnectProps.CleanSession = false` + `ResumeSubs = true`，二者配合才完整。

### P14. FileStore 路径与并发
**现状**：`FileStore` 已做原子写（临时文件 + rename）并对 sessionName sanitize 防目录穿越。会话名含 `/`、`\`、`:` 会被替换为 `_`。

---

## 历史文档与实际 API 的差异

> 旧版本 README/示例曾出现以下不一致；当前以代码、GoDoc 与本技能为准。

### D1. `manager.ConnectAll()` 不存在
README 快速开始用了它。**实际**：`AddSession` 内部已做 init+connect，无需也无此方法。连接就绪靠 `WaitForAllSessions` / `WaitForSession`。

### D2. `SubscribeShared` 参数顺序
README 写 `SubscribeShared(group, topic, qos, handler)`。**实际签名**：`SubscribeShared(group, topic string, handler MessageHandler, qos byte) error`——handler 在 qos 前，且返回 error。

### D3. Session 没有 `PublishRetained` 方法
保留消息用 `PublishWithContext(topic, payload, qos, retained=true)`。

### D4. 对象池公开 API 已精简
历史上有 `GetBuffer/PutBuffer/GetMetrics/GetTimer` 等，现已删除（无业务引用）。仅保留 `GetMessage/PutMessage`（`PooledMessage`，Forwarder 内部用）。外部无需关心。

---

## 并发与线程安全

### C1. Manager/Session 操作都是并发安全的
可多 goroutine 并发 `Publish`/`Subscribe`/`Session()` 等。

### C2. 用户 handler 内的共享状态要自己保护
库保证分发机制线程安全，但 handler 内访问业务共享变量（map、计数器等）需自行加锁或用原子。

### C3. event emit 同步且已 panic-safe
单个 handler panic 会被捕获，不会击穿到 `handleConnect` 等关键路径。但慢 handler 会阻塞事件派发——慢处理请 `go` 出去。

---

## 性能

### F1. 延迟统计已优化（采样）
`RecordLatency` 的聚合值（count/total/min/max）走原子无锁累加，samples 走采样环形缓冲（每 8 次采样一次）。高频消息路径上的锁竞争已消除。`Metrics()["latency"]` 提供各操作的 p50/p90/p95/p99。

### F2. QoS 选择影响吞吐
- QoS 0：最快（无 ACK）
- QoS 1：约 QoS 0 的 1/2~2/3（需 PUBACK）
- QoS 2：最慢（两轮握手）
高频遥测优先 QoS 0/1；命令/计费用 QoS 2。

### F3. 多会话广播用 PublishToAll
向所有会话发同一消息，用 `PublishToAll`（内部快照后并发）而非循环 `PublishTo`。

### F4. Forwarder 缓冲区
`ForwarderConfig.BufferSize` 默认 100。源端高频时调大，避免 `dropped` 增长；启用死信可观察丢弃。

---

## 遇到问题排查清单

1. **连不上**：检查 broker 地址协议前缀（`tcp://` / `ssl://` / `ws://`）、网络、认证；`AddSession` 的 err 和 `WaitForAllSessions` 的 err。
2. **收不到消息**：确认 `WaitForAllSessions` 通过；确认订阅的 topic filter 匹配发布 topic；通配符 `+` 单层、`#` 必须末尾。
3. **重复收到**：QoS 1 可能重复，业务侧做幂等；或升级 QoS 2。
4. **内存/goroutine 涨**：检查所有 `Route` 是否 `Stop()`、`OnEvent` 取消函数是否调用、`Listen` 消费者是否退出。
5. **重连风暴**：调 `MaxReconnectInterval` 上限；检查 broker 是否主动拒绝（认证/限流）。
6. **熔断打不开/打开不恢复**：用 `m.ErrorStats()["breaker_states"]` 查状态；`OnSuccess` 会自动恢复同类错误。
