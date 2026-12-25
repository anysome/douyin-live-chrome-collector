---
name: darkit-sse
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that provides
  Server-Sent Events (SSE) using this sse module (cnb.cool/zishuo/sse) — a
  zero-dependency SSE library with a Hub, per-user and topic broadcast, HMAC/
  custom auth, Last-Event-ID replay, an LLM streaming helper, push statistics,
  and a reconnecting SSEClient. Trigger on: pushing real-time events to browsers
  or clients over SSE, building an SSE endpoint in net/http, streaming LLM tokens
  to a frontend (LLMStream), broadcasting to topics, authenticating SSE
  connections, resuming a dropped stream via Last-Event-ID, or consuming SSE from
  Go with auto-reconnect. Also use when someone mentions sse.NewHub, ServeHandler,
  PushEventHandler, LLMStream, SSEClient, or "server push / EventSource in Go".
  Emphasize protecting the push endpoint and non-blocking connect hooks.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-sse

`sse`（`cnb.cool/zishuo/sse`）是零依赖的 Server-Sent Events 库：一个 `Hub` 管理所有连接，
支持按用户/主题推送、广播、HMAC 或自定义鉴权、`Last-Event-ID` 断线重放、LLM 逐帧流式、
推送统计，以及一个带自动重连的 `SSEClient`。纯标准库。

> 导入：`import sse "cnb.cool/zishuo/sse"`。

## 服务端快速上手

```go
hub := sse.NewHub()

mux := http.NewServeMux()
// uid 从中间件注入到 request context；ServeHandler 会取出它作为连接标识
mux.Handle("/sse", sse.WithUserIDFromQuery("uid")(hub.ServeHandler()))

go func() {
    for range time.Tick(time.Second) {
        _ = hub.Broadcast(&sse.Event{Event: "tick", Data: time.Now().Unix()})
    }
}()
http.ListenAndServe(":8080", mux)
```

浏览器端就是标准 `new EventSource("/sse?uid=alice")`。

## 推送

```go
hub.PushOne("alice", &sse.Event{Event: "msg", Data: payload})   // 单用户
hub.PushTo(&sse.Event{Event: "msg", Data: payload}, "a", "b")   // 指定多用户
hub.PushTopic("room-1", &sse.Event{Event: "msg", Data: payload}) // 主题订阅者
hub.Broadcast(&sse.Event{Event: "msg", Data: payload})           // 所有在线
```

**泛型类型安全助手**（本仓库特有，免手写 Event）：

```go
sse.PushTypedOne(hub, "alice", "msg", MyPayload{...})
sse.PushTypedTopic(hub, "room-1", "msg", MyPayload{...})
sse.PushTypedBroadcast(hub, "msg", MyPayload{...})
```

`Event.Data` 会按 Hub 的编码（默认 JSON）序列化。**Push 之后不要再修改传入的 Data**——
Serve goroutine 可能正在序列化它，并发改写会触发 data race。

## LLM 流式

向前端逐帧推送大模型输出：

```go
stream := hub.NewLLMStream("alice") // uid 为空返回 nil，记得判空
for token := range tokens {
    _ = stream.Chunk(ctx, token)    // 逐帧
}
_ = stream.Done(ctx)                // 正常结束帧
// 出错时：stream.Error(ctx, err)
```

客户端用 `SSEClient.OnStream(func(data any, done bool))` 聚合接收。

## 鉴权

```go
hub := sse.NewHub(
    // 从请求解析出规范化 uid（决定这条连接归属谁）
    sse.WithAuthCallback(func(r *http.Request) (string, error) {
        return verifyTokenAndGetUID(r)
    }),
    // 可选：HMAC 校验（Header X-Timestamp / X-Signature，hmac.Equal 恒时比较）
    sse.WithHMACAuth(secret, 5*time.Minute),
)
```

## 断线重放（Last-Event-ID）

开启存储后，客户端带 `Last-Event-ID`（header 或 `?last_event_id=`）重连时，服务端补发该 ID 之后的事件：

```go
hub := sse.NewHub(
    sse.WithEnableResendEvents(),
    sse.WithStore(sse.NewMemoryStore()), // 或自实现 Store 落 Redis 等
)
```

事件 ID 由框架生成，进程内严格单调、无碰撞，保证重放定位准确。按 `Event.Event`（类型）分桶重放。

## 客户端（Go 消费端）

```go
client := sse.NewClient("http://localhost:8080/sse?uid=alice",
    sse.WithClientMaxRetries(-1),               // 无限重连（默认 5 次）
    sse.WithClientMaxBackoff(30*time.Second),
)
client.OnEvent("msg", func(e *sse.Event) { /* 处理 */ })
if err := client.Connect(); err != nil { /* ... */ }
defer client.Disconnect()
<-client.Wait() // 阻塞直到断开
```

## ⚠️ 关键约束

- **`PushEventHandler()` 自身不鉴权**：它解析 JSON body 就向指定 uid 推送。若把它挂成 HTTP 端点，
  **必须**自行加鉴权中间件，否则任何人可伪造推送。
- **连接钩子必须非阻塞**：`WithOnConnectHook`/`WithOnDisconnectHook` 在唯一的事件循环 goroutine 内
  同步执行；里面做 DB 写等阻塞操作会冻结整个 Hub 的新连接注册。重活请自行 `go` 出去。
- **Push 后勿改 Data**：见上，避免与序列化并发。
- **客户端半开连接**：默认无空闲读超时，依赖服务端心跳（30s）与 OS TCP keepalive；
  极端静默丢包场景可能延迟感知断线。

## 进一步阅读

- `references/api.md` — 全部 HubOption/ServeOption/ClientOption、Push 方法族、
  LLMStream、鉴权与重放细节、Event/Store、统计与并发注意事项、常见坑。
