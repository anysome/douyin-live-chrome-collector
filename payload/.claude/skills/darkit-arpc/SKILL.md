---
name: darkit-arpc
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that uses the
  arpc module (github.com/lesismal/arpc) — a lightweight, high-performance,
  bidirectional RPC framework where both client and server can call each other,
  with pluggable codecs, middleware, connection pools, streaming, pub/sub, and
  service discovery. Trigger on: building an arpc server (arpc.NewServer,
  Handler.Handle, Run/Serve), calling methods from a client (Call / CallContext
  / CallAsync / Notify), the type-safe generic helpers (arpc.Call[Req,Resp]),
  client pools, custom codecs (JSON/Gob/msgpack) or middleware/coders,
  server-push / notify, streaming, or the edgehub / micro (etcd/redis) service
  discovery extensions. Also use when someone mentions arpc, lesismal/arpc,
  arpc.Context.Bind/Write, bidirectional RPC in Go, or "call the client from the
  server". Prefer this skill over generic net/rpc or gRPC advice for this repo.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-arpc

`arpc`（`github.com/lesismal/arpc`）是轻量、高性能的 Go RPC 框架，最大特点是**双向调用**：
服务端可以主动 Call/Notify 客户端，客户端也能 Call 服务端。可插拔编解码、中间件、连接池、
流式、发布订阅，配合 `edgehub` 与 `micro`（etcd/redis）扩展做服务发现。

> 要求 Go 1.24+。导入：`import "github.com/lesismal/arpc"`。扩展在独立模块
> `github.com/lesismal/arpcex`（目录 `extension/`）。

## 快速上手

**服务端**：注册路由，`Run` 起监听。

```go
svr := arpc.NewServer()
svr.Handler.Handle("/echo", func(ctx *arpc.Context) {
    var req string
    _ = ctx.Bind(&req)   // 解码请求
    _ = ctx.Write(req)   // 写回响应
})
svr.Run("localhost:8888") // 阻塞；或 svr.Serve(ln) 自带 net.Listener
```

**客户端**：用 dialer 建连，`Call` 请求。

```go
client, err := arpc.NewClient(func() (net.Conn, error) {
    return net.DialTimeout("tcp", "localhost:8888", 3*time.Second)
})
if err != nil { /* ... */ }
defer client.Stop()

var rsp string
err = client.Call("/echo", "hello", &rsp, 5*time.Second) // req, &rsp, timeout
```

## 泛型类型安全调用（首选，本仓库特有）

避免 `any` 与手动管理 `&rsp`，直接以类型参数约束请求/响应（无需代码生成）：

```go
rsp, err := arpc.Call[ReqT, RespT](client, "/echo", req, 5*time.Second)

rsp, err := arpc.CallContext[ReqT, RespT](ctx, client, "/echo", req)

err := arpc.CallAsync[ReqT, RespT](client, "/echo", req,
    func(rsp RespT, err error) { /* 回调直接拿解码后的 rsp */ }, 5*time.Second)

err := arpc.Notify[ReqT](client, "/event", req, time.Second)          // 无需响应
err := arpc.NotifyContext[ReqT](ctx, client, "/event", req)
```

`Req`/`Resp` 传**值类型**（结构体等），内部自动取地址交给底层 Unmarshal。

## 双向：服务端调用客户端

arpc 的 `Context` 持有连接，服务端可反向 Call/Notify 发起方：

```go
svr.Handler.Handle("/subscribe", func(ctx *arpc.Context) {
    c := ctx.Client            // 取回该连接对应的 Client
    _ = c.Notify("/push", payload, time.Second) // 服务端主动推送
})
```

客户端同样用 `Handle` 注册被服务端调用的方法：

```go
client.Handler.Handle("/push", func(ctx *arpc.Context) { /* 处理服务端推送 */ })
```

## Context 常用方法

| 方法 | 说明 |
| :--- | :--- |
| `Bind(&v)` | 解码请求体到 v；请求为错误消息时返回该错误 |
| `Write(v)` / `WriteWithTimeout(v, d)` | 写回响应 |
| `Error(err)` | 回一个错误响应 |
| `Body()` | 原始请求字节 |
| `Get(key)` / `Set(key, val)` | 请求级上下文键值 |
| `Client` | 当前连接的 `*Client`（用于反向调用） |

## 编解码

默认 `JSONCodec`。可切换或自定义：

```go
import "github.com/lesismal/arpc/codec"
codec.DefaultCodec = &codec.GobCodec{}      // 全局默认
// 或每个 Client：client.Codec = ...
// msgpack（扩展模块）：github.com/lesismal/arpcex/codec/msgpack
```

两端 codec 必须一致，否则解码失败。

## 中间件与消息编码器

- `svr.Handler.Use(func(ctx *arpc.Context){ ... ctx.Next() ... })`：路由中间件（鉴权、日志、恢复）。
- `svr.Handler.UseCoder(coder)`：消息级编码器（如 gzip 压缩、加密），成对作用于收发。
- `svr.Handler.BeforeRecv/BeforeSend(func(net.Conn) error)`：连接级钩子。

客户端 `client.Handler` 同样支持这些。

## 连接池

高并发下复用连接：

```go
pool, err := arpc.NewClientPool(dialer, 10) // 10 条连接
c := pool.Next()                            // 轮询取一条 *Client（或 pool.Get(i) 按索引）
_ = c.Call("/echo", req, &rsp, time.Second)
```

`NewClientPoolFromDialers` 支持多地址；`*WithOptions` 变体接 `ClientOption`。

## 全局调优（默认 Handler）

`SetBatchRecv/SetBatchSend`（批量收发）、`SetAsyncResponse`、`SetRecvBufferSize/SetSendBufferSize`、
`SetSendQueueSize`、`SetAsyncExecutor`（自定义协程池）、`SetHandler`（替换全局 Handler）。
详见 `references/api.md`。

## 扩展：服务发现与边缘网关

- `github.com/lesismal/arpcex/micro`：`etcd`/`redis` 后端的服务注册与发现。
- `arpc/edgehub`：边缘节点 + 控制面 + 网关（`controlplane`/`gateway`/`registry`/`edge`）。
- `arpc/arpchttp`：把 arpc handler 暴露为 HTTP。

## 进一步阅读

- `references/api.md` — Client/Server 完整方法族、超时与错误语义（TimeZero/TimeForever、
  ErrClient*）、中间件/coder 执行顺序、连接池选项、全局调优项、流式与 pub/sub、
  扩展模块清单与常见坑。
