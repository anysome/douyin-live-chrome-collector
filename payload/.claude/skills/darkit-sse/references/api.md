# sse API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [Hub 构造与选项](#hub-构造与选项)
2. [HTTP 服务](#http-服务)
3. [推送方法族](#推送方法族)
4. [LLM 流式](#llm-流式)
5. [鉴权与重放](#鉴权与重放)
6. [客户端](#客户端)
7. [Event 与 Store](#event-与-store)
8. [并发与运维注意](#并发与运维注意)

## Hub 构造与选项

`NewHub(opts ...HubOption) *Hub`。常用 `HubOption`：

| 选项 | 说明 |
| :--- | :--- |
| `WithContext(ctx, cancel)` | 绑定生命周期 context |
| `WithStore(Store)` | 事件存储（配合重放） |
| `WithEnableResendEvents()` | 开启 Last-Event-ID 重放 |
| `WithLogger(*slog.Logger)` | 日志 |
| `WithAuthCallback(func(*http.Request)(string,error))` | 解析规范化 uid |
| `WithAuthFunc(func(*http.Request, uid string) error)` | 附加校验 |
| `WithHMACAuth(secret string, tolerance time.Duration)` | HMAC 签名校验 |
| `WithMaxConnections(n)` | 最大连接数（软上限，TOCTOU 可短暂超出少量） |
| `WithPushBufferSize(n)` / `WithWorkerNum(n)` | 推送缓冲与并发 |
| `WithPushFailedHandleFn(func(uid string, *Event))` | 推送失败回调 |
| `WithOnConnectHook(func(uid string, topics []string))` | 连接钩子（**必须非阻塞**） |
| `WithOnDisconnectHook(func(uid string))` | 断开钩子（**必须非阻塞**） |

## HTTP 服务

- `(*Hub).ServeHandler(opts ...ServeOption) http.HandlerFunc`：从 request context 取 uid 后服务 SSE。
- `(*Hub).Serve(w, r, uid string, opts ...ServeOption)`：显式传 uid 直接服务。
- `(*Hub).PushEventHandler() http.HandlerFunc`：管理端推送端点，**自身不鉴权，需自行保护**。
- uid 中间件：`WithUserID(uid)`、`WithRequestUserID(extractor)`、`WithUserIDFromHeader(name)`、
  `WithUserIDFromQuery(key)`。
- `ServeOption`：`WithServeExtraHeaders(map[string]string)`、`WithServeCORSOrigin(origin)`。

## 推送方法族

```go
(*Hub).Push(uids []string, events ...*Event) error   // uids=nil 广播
(*Hub).Broadcast(event *Event) error
(*Hub).PushOne(uid string, event *Event) error
(*Hub).PushTo(event *Event, uids ...string) error
(*Hub).PushTopic(topic string, event *Event) error
(*Hub).PushTopics(topics []string, event *Event) error
(*Hub).PushHeartBeat(uid string)
(*Hub).OnlineClientsNum() int
(*Hub).Close()               // 发 close 事件并阻止客户端重连
(*Hub).CloseAllowReconnect() // 不发 close，允许客户端自行重连
(*Hub).PrintPushStats()
```

泛型助手（本仓库特有）：`PushTypedOne/PushTypedTo/PushTypedTopic/PushTypedBroadcast[T any](h *Hub, ...)`。

## LLM 流式

```go
(*Hub).NewLLMStream(uid string, opts ...StreamOption) *LLMStream // uid="" 返回 nil
(*LLMStream).Chunk(ctx context.Context, data any) error
(*LLMStream).Done(ctx context.Context) error
(*LLMStream).Error(ctx context.Context, err error) error
```

`StreamOption`：`WithStreamEventType(et)`；常量 `StreamDoneEventType` / `StreamErrorEventType`。
客户端聚合：`(*SSEClient).OnStream(func(data any, done bool))`。

## 鉴权与重放

- 鉴权链：`WithAuthCallback`（决定 uid）→ 可选 `WithAuthFunc` / `WithHMACAuth`。
  HMAC 用 Header `X-Timestamp` / `X-Signature`，服务端用 `hmac.Equal` 恒时比较（防时序攻击）。
- 重放：`WithEnableResendEvents()` + `WithStore(...)`；客户端带 `Last-Event-ID` header 或
  `?last_event_id=`，服务端补发该 ID 之后、同 `Event.Event` 类型的事件。
- 事件 ID 进程内严格单调、无碰撞，保证重放定位准确。

## 客户端

```go
NewClient(url string, opts ...ClientOption) *SSEClient
// ClientOption：
//   WithClientHeaders(map) / WithClientLogger(*slog.Logger)
//   WithClientReconnectTimeInterval(d)   // 初始退避间隔，默认 2s
//   WithClientMaxRetries(n)              // <0 无限、0 不重连、默认 5
//   WithClientMaxBackoff(d)              // 退避封顶，默认 30s
(*SSEClient).OnEvent(eventType string, cb func(*Event))
(*SSEClient).OnStream(handler func(data any, done bool))
(*SSEClient).Connect() error
(*SSEClient).Disconnect()
(*SSEClient).Wait() <-chan struct{}
(*SSEClient).GetConnectStatus() bool
```

## Event 与 Store

```go
type Event struct { ID, Event string; Data any; Retry int64 } // (*Event).CheckValid()
const DefaultEventType = "message"
func CloseEvent() *Event

type Store interface {
    Save(ctx context.Context, e *Event) error
    ListByLastID(ctx context.Context, eventType, lastID string, pageSize int) ([]*Event, string, error)
}
func NewMemoryStore() *MemoryStore
```

自实现 `Store` 可把事件落 Redis/DB 以支持多实例重放。

## 并发与运维注意

- **连接钩子在唯一事件循环内同步执行**：阻塞会冻结新连接注册，重活请 `go` 出去。
- **Push 后勿改 Data**：Serve goroutine 可能正在序列化，`cloneEvent` 只浅拷贝结构体、Data 底层共享。
- **PushEventHandler 不鉴权**：挂成端点必须自加鉴权。
- **客户端半开连接**：无空闲读超时，依赖服务端心跳（30s）与 OS TCP keepalive。
- 统计 `PushStats` 全 atomic；`topicIndex` 有锁保护；连接表基于 `sync.Map`——无裸并发访问。
- `Close()` 阻止重连；`CloseAllowReconnect()` 允许客户端自行重连（滚动升级场景）。
