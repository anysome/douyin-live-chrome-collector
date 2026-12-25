---
name: darkit-mqttx
description: github.com/darkit/mqttx 高性能多会话 MQTT 客户端库的权威使用指南与代码模板。当需要在 Go 项目中集成 MQTT——连接 broker、发布/订阅消息、管理多个 MQTT 会话、跨会话转发消息、TLS/双向 TLS、会话状态持久化（内存/文件/Redis）、共享订阅、MQTT 5 兼容 helper、Prometheus 指标暴露、Payload 加密、错误恢复与熔断、Route 消息路由——都必须先查阅本技能获取准确的 API 签名、可直接复制的代码模板和避坑要点。只要上下文出现 mqttx、darkit/mqttx、Go 写 MQTT 客户端、多会话 MQTT 管理、消息转发器、MQTT 路由/订阅等场景，就应触发本技能；项目部分 API 与 README 文档示例存在差异，凭记忆或照搬 README 容易写出编译不过或行为异常的代码，务必以本技能为准。
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-mqttx 使用指南

`github.com/darkit/mqttx` 是基于 Eclipse Paho 的高性能多会话 MQTT 客户端库，提供 Builder 模式配置、多会话管理、消息路由（Route）、跨会话转发（Forwarder）、自动重连、TLS、Payload 加密、持久化、事件系统、熔断器与 Prometheus 指标。

本技能帮助你（或你协助的开发者）**快速写出正确、可编译、符合最佳实践的 mqttx 调用代码**。

## 何时读哪些文件

- **本文件（SKILL.md）**：永远先读。含 30 秒上手、核心 API 速查、选型决策、必知避坑。
- **`references/api-reference.md`**：需要查某个类型的完整方法签名/字段时读（Manager/Session/Route/Forwarder/Options/Errors/Events/Metrics/MQTT5/Security/Store 全量清单）。
- **`references/scenarios.md`**：需要找现成代码模板时读——它是索引，按场景列出对应的 `templates/*.go.tmpl` 文件。
- **`templates/*.go.tmpl`**：可直接复制的代码模板（生产骨架、Route 四模式、多 handler、转发器、TLS/mTLS、文件/Redis 持久化、共享订阅、Prometheus、事件、错误恢复）。复制后替换占位值即可。
- **`references/pitfalls.md`**：遇到行为异常、资源泄漏、重复订阅、重连怪象，或想确认边界语义时读——含已知的所有坑与最佳实践详解。

---

## 30 秒上手（最小可用示例）

```go
package main

import (
	"fmt"
	"log"
	"time"

	"github.com/darkit/mqttx"
)

func main() {
	m := mqttx.NewSessionManager()
	defer m.Close()

	// Builder 模式配置会话（AddSession 内部已包含连接，无需单独 ConnectAll）
	opts, err := mqttx.QuickConnect("demo", "tcp://broker.example.com:1883").
		Auth("user", "pass").
		KeepAlive(60).
		AutoReconnect().
		Build()
	if err != nil {
		log.Fatal(err)
	}

	if err := m.AddSession(opts); err != nil {
		log.Fatal(err)
	}
	// 等待所有会话就绪（异步连接，必须等）
	if err := m.WaitForAllSessions(30 * time.Second); err != nil {
		log.Fatal(err)
	}

	// 订阅：Route 模式，返回 *Route，defer Stop 解绑（关键，否则订阅泄漏）
	route := m.Handle("sensors/+/temp", func(msg *mqttx.Message) {
		fmt.Printf("收到 %s: %s\n", msg.Topic, msg.PayloadString())
	})
	defer route.Stop()

	// 发布
	sess, _ := m.Session("demo")
	_ = sess.Publish("sensors/room1/temp", []byte("23.5"), 1)

	time.Sleep(5 * time.Second)
}
```

> ⚠️ `manager.ConnectAll()` **不存在**。`AddSession` 已经做了 init+connect，连接就绪靠 `WaitForAllSessions` / `WaitForSession` 等待。

---

## 核心 API 速查

### Manager（会话管理器，一切入口）

```go
m := mqttx.NewSessionManager()
defer m.Close()                       // 关闭管理器（终态，之后 AddSession 返回 ErrManagerClosed）

m.SetLogger(myLogger)                 // 注入自定义 Logger（传 nil 用默认）

// 会话生命周期
m.AddSession(opts)                    // 添加并连接（错误返回）
m.RemoveSession(name)                 // 断开 + 移除 + 清理熔断器
m.Session(name)                       // 取 *Session
m.ListSessions()                      // []string
m.DisconnectSession(ctx, name)        // 仅断开，保留会话对象
m.DisconnectAll()                     // 断开全部

// 等待就绪（异步连接后的同步点）
m.WaitForSession(name, timeout)
m.WaitForAllSessions(timeout)

// 发布
m.PublishTo(session, topic, payload, qos)                 // error
m.PublishRetainedTo(session, topic, payload, qos)         // 保留消息
m.PublishToAll(topic, payload, qos)                       // []error（每个会话一条）
m.PublishRetainedToAll(topic, payload, qos)

// 订阅（底层）
m.SubscribeTo(session, topic, handler, qos)
m.SubscribeAll(topic, handler, qos)
m.UnsubscribeTo(name, topic)
m.UnsubscribeAll(topic)

// 消息路由（推荐用法，见下文"Route 四模式"）
m.Handle(topic, handler)                                  // → *Route
m.HandleTo(session, topic, handler)                       // → (*Route, error)
m.Listen(topic)                                           // → (chan *Message, *Route)
m.ListenTo(session, topic)                                // → (chan *Message, *Route, error)

// 事件 & 指标 & 健康
m.OnEvent(eventType, handler)                             // 返回取消订阅函数
m.Metrics()                                               // map[string]any
m.HealthCheck(ctx)                                        // → *ManagerHealthReport
```

### Session（单会话操作）

```go
sess.Publish(topic, payload, qos)                         // QoS 默认语义
sess.PublishWithContext(topic, payload, qos, retained)    // 显式 retained
sess.Subscribe(topic, handler, qos)                       // 同 topic 可多次注册多 handler
id, _ := sess.SubscribeWithID(topic, handler, qos)        // 返回 subID，用于精确解绑
sess.Unsubscribe(topics...)                               // 移除该 topic 全部 handler + broker 取消
sess.UnsubscribeByID(topic, subID)                        // 仅解绑单个 handler；非最后一名不影响 broker
sess.IsConnected() / sess.Status() / sess.SessionStatus()
sess.Metrics() / sess.ResetMetrics()
sess.PrometheusMetrics()                                  // Prometheus 文本格式
sess.Reconnect(ctx)                                       // 手动重连
```

### Route 四模式（消息处理，重点）

| 模式 | 签名 | 适用 |
|------|------|------|
| `Handle` | `(topic, func(*Message)) *Route` | 全会话，**同步回调** |
| `HandleTo` | `(session, topic, handler) (*Route, error)` | 特定会话，同步回调 |
| `Listen` | `(topic) (chan *Message, *Route)` | 全会话，**channel 异步** |
| `ListenTo` | `(session, topic) (chan *Message, *Route, error)` | 特定会话，channel 异步 |

**所有 Route 都必须 `defer route.Stop()`**——`Stop()` 会按订阅 ID 精确解绑，不影响同 topic 的其他消费者；`Listen`/`ListenTo` 的 channel 会在 `Stop()` 时关闭，消费者 `for msg := range ch` 能正常退出（不会泄漏 goroutine）。

### Forwarder（跨会话/跨主题转发）

```go
registry := mqttx.NewForwarderRegistry(m)
cfg := mqttx.ForwarderConfig{
    Name:          "edge-to-cloud",
    SourceSession: "edge",
    SourceTopics:  []string{"sensors/+/temp"},
    TargetSession: "cloud",
    TopicMap:      map[string]string{"sensors/room1/temp": "cloud/temp/room1"}, // 精确映射；未命中则原 topic
    QoS:           1,
    BufferSize:    100,
    Enabled:       true,        // true 时 Register 自动 Start
    DeadLetter:    &mqttx.DeadLetterPolicy{Enabled: true, MaxEntries: 100}, // 可选死信
}
f, _ := registry.Register(cfg)
registry.AllMetrics()           // map[name]map[string]any
registry.StopAll()
```

### 错误处理（结构化错误）

```go
if mqttx.IsTemporary(err) { /* 可重试 */ }
if mqttx.IsTimeout(err)   { /* 超时类 */ }

err := mqttx.NewConnectionError("连接失败", cause).
    WithSession("demo").
    WithContext("retry", 3)

// 判等用 errors.Is（MQTTXError 实现了 Is/Unwrap）
errors.Is(err, mqttx.ErrNotConnected)
```

### Builder（流畅配置）

```go
// 三个入口
mqttx.NewSessionBuilder("name")              // 空白配置
mqttx.QuickConnect("name", "tcp://host:1883")// 快速 TCP
mqttx.SecureConnect("name", "ssl://host:8883", "/path/ca.crt") // TLS

// 常用链式方法
b := mqttx.QuickConnect("s", "tcp://h:1883").
    Auth("u", "p").
    KeepAlive(60).
    AutoReconnect().               // 或 DisableReconnect()
    ReconnectConfig(2, 120, 1.5).  // initialSec, maxSec, backoffFactor
    Timeouts(10, 30).              // connectSec, writeSec
    Performance(16, 5000).         // bufferSizeKB, maxPendingMsgs
    PersistentSession(true).       // 开持久化
    FileStorage("/var/lib/mqttx"). // 或 RedisStorage(addr) / RedisStorageWithOptions(opts)
    Subscribe("topic/+", 1, handler).
    EnhancedTLS(tlsCfg).           // 增强 TLS（含证书热重载）
opts, err := b.Build()             // 校验 + 返回 *Options
```

---

## 关键选型决策

**怎么订阅？**
- 单次、一次性 → `session.Subscribe`
- 多会话 / 通配分发 / 需要统一管理生命周期 → `m.Handle` / `m.Listen`（Route）
- 跨会话搬运数据（A 的消息发到 B）→ `Forwarder`
- 同 topic 多消费者 → 直接多次 `SubscribeWithID` 或多个 `Handle`，引用计数自动管理 broker 订阅

**QoS 怎么选？**
- `0`：最多一次，火忘（日志、遥测高频低价值）
- `1`：至少一次，可能重复（默认推荐，业务侧需幂等/去重）
- `2`：恰好一次，最慢（命令、计费、不可重复）

**存储怎么选？**
- `memory`（默认）：最快，进程重启丢
- `file`：单机持久化订阅列表（原子写）
- `redis`：多实例共享会话元信息与订阅列表

**异步连接的理解**：`AddSession` 立即返回，连接在后台进行。任何 `Publish`/`Subscribe` 前务必 `WaitForSession`/`WaitForAllSessions`，否则可能拿到 `ErrNotConnected`。

---

## 必知避坑（Top，详见 `references/pitfalls.md`）

1. **Route 必须 `defer route.Stop()`**，否则订阅与 goroutine 泄漏。
2. **持久化只保存订阅列表**，QoS 1/2 离线消息的可靠性要靠 broker 端 `CleanSession=false` + Paho 自带 Store，本库的 `SessionState` 不存消息体。
3. **重连退避由 Paho 内部控制**（受 `MaxReconnectInterval` 上限约束）；`BackoffFactor` 配置项保留但不再参与计算。
4. **`UnsubscribeByID` 对不存在的订阅是 no-op**，不会误取消 broker 上他人的订阅——可安全重试或重复调用。
5. **`Close()` 是终态**：之后 `AddSession` 返回 `ErrManagerClosed`。需要复用就新建 Manager。
6. **README 文档两处错误**（以本技能为准）：`ConnectAll` 不存在；`SubscribeShared` 参数顺序是 `(group, topic, handler, qos)`。
7. **`Listen` 消费者**：`for msg := range ch` 在 `route.Stop()` 后会正常退出；但别在 `Stop` 后再向 channel 发送。通道满时消息进死信（若启用）或丢弃并记 `MessagesDropped`。

---

## 进阶

- 完整方法/字段清单 → `references/api-reference.md`
- 场景模板索引 → `references/scenarios.md`（指向 `templates/` 下具体文件）
- 直接复制的代码模板 → `templates/*.go.tmpl`
- 行为异常/边界语义排查 → `references/pitfalls.md`

写代码时，**优先从 `templates/` 复制最接近场景的 `.go.tmpl`** 再改占位值，比从零写更不容易踩坑。所有模板基于真实 `examples/` 与源码验证，API 准确。
