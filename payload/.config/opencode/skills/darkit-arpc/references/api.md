# arpc API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [服务端](#服务端)
2. [客户端构造](#客户端构造)
3. [客户端调用方法族](#客户端调用方法族)
4. [泛型助手](#泛型助手)
5. [超时常量与错误](#超时常量与错误)
6. [Context](#context)
7. [中间件与消息编码器](#中间件与消息编码器)
8. [连接池](#连接池)
9. [全局调优](#全局调优)
10. [扩展模块](#扩展模块)
11. [常见坑](#常见坑)

## 服务端

- `arpc.NewServer() *Server`
- `svr.Handler.Handle(method string, cb HandlerFunc, args ...any)`：注册路由；`HandlerFunc = func(*Context)`。
- `svr.Run(addr string) error`：监听并阻塞服务。
- `svr.Serve(ln net.Listener) error`：用现成 listener 服务（TLS/Unix/KCP 等自建 listener）。
- `svr.Stop() error`：停止。
- `svr.Handler`：服务端 Handler，可挂中间件/coder/连接钩子。

## 客户端构造

- `arpc.NewClient(dialer DialerFunc, args ...any) (*Client, error)`；`DialerFunc = func() (net.Conn, error)`。
- `arpc.NewClientWithOptions(dialer, optionFns ...ClientOption)`。
- 断线自动重连由框架管理；重连期间调用返回 `ErrClientReconnecting`。
- `client.Keepalive(interval) func()`：开启心跳，返回停止函数。
- `client.Codec`：该连接的编解码器（默认取全局 `codec.DefaultCodec`）。
- `client.Handler`：客户端 Handler，可注册被服务端反向调用的方法。
- `client.Stop()`：关闭。

## 客户端调用方法族

| 方法 | 语义 |
| :--- | :--- |
| `Call(method, req, &rsp, timeout, args...)` | 同步调用，阻塞至响应或超时 |
| `CallWith(ctx, method, req, &rsp, args...)` | `CallContext` 的别名 |
| `CallContext(ctx, method, req, &rsp, args...)` | context 控制的同步调用 |
| `CallAsync(method, req, handler, timeout, args...)` | 异步，`handler = func(*Context, error)` |
| `Notify(method, data, timeout, args...)` | 通知，无响应 |
| `NotifyWith` / `NotifyContext(ctx, method, data, args...)` | context 控制的通知 |
| `PushMsg(msg *Message, timeout)` | 底层：把消息入发送队列 |

响应解码：`Call` 的 `&rsp` 支持 `*string`、`*[]byte`，其余走 codec.Unmarshal。

## 泛型助手（本仓库特有，见 generic.go）

```go
func Call[Req, Resp any](c *Client, method string, req Req, timeout time.Duration, args ...any) (Resp, error)
func CallContext[Req, Resp any](ctx context.Context, c *Client, method string, req Req, args ...any) (Resp, error)
func CallAsync[Req, Resp any](c *Client, method string, req Req, handler func(Resp, error), timeout time.Duration, args ...any) error
func Notify[Req any](c *Client, method string, data Req, timeout time.Duration, args ...any) error
func NotifyContext[Req any](ctx context.Context, c *Client, method string, data Req, args ...any) error
```

Req/Resp 传值类型；内部自动取地址。CallAsync 回调直接拿解码后的 Resp。

## 超时常量与错误

- `TimeZero = 0`：非阻塞入队，队列满返回 `ErrClientOverstock`。
- `TimeForever = 1<<63 - 1`：无限等待。
- 普通正值：等待至超时返回 `ErrClientTimeout`。

常见错误：`ErrClientTimeout`、`ErrClientStopped`、`ErrClientReconnecting`、`ErrClientOverstock`、
`ErrClientInvalidTimeoutZero`（Call 传 0 超时）、`ErrClientInvalidTimeoutLessThanZero`、
`ErrClientInvalidAsyncHandler`、`ErrClientInvalidContext`、`ErrClientInvalidDialer`、
`ErrClientInvalidPoolSize/PoolDialers`、`ErrInvalidRspMessage`、`ErrTimeout`（异步回调超时）。
用 `errors.Is` 判定。

## Context

| 方法 | 说明 |
| :--- | :--- |
| `Bind(&v) error` | 解码请求；错误消息时返回该错误；支持 `*string`/`*[]byte`/codec |
| `Body() []byte` | 原始请求字节 |
| `Write(v) error` | 写响应（TimeForever） |
| `WriteWithTimeout(v, d) error` | 带超时写响应 |
| `Error(err) error` | 写错误响应 |
| `Get(key) (any, bool)` / `Set(key, val)` / `Values()` | 请求级键值 |
| `Next()` | 中间件链中调用下一个 |
| `Client` | 当前连接的 `*Client`（反向调用） |
| `Message` | 底层消息对象 |

## 中间件与消息编码器

- `handler.Use(cb HandlerFunc)`：追加中间件；框架在每个中间件后自动 `ctx.Next()`，
  执行顺序为注册顺序，最后才是路由处理函数。中间件里可做鉴权、日志、panic 恢复、埋点。
- `handler.UseCoder(coder MessageCoder)`：消息级编码器，成对作用于**发送编码 / 接收解码**
  （如 gzip、加密）。多个 coder 按注册顺序叠加，收发对称。
- `handler.BeforeRecv/BeforeSend(func(net.Conn) error)`：连接级钩子（如设置 deadline）。

客户端与服务端各有独立 Handler，需分别配置且保持 coder 对称。

## 连接池

- `NewClientPool(dialer, size)`：单地址 size 条连接，轮询取用。
- `NewClientPoolFromDialers(dialers)`：多地址各一条。
- `NewClientPoolWithOptions` / `NewClientPoolFromDialersWithOptions`：接 `ClientOption`。
- `pool.Next() *Client`：轮询取一条连接；`pool.Get(index int) *Client`：按索引取；
  `pool.Size()`、`pool.Handler()`、`pool.Stop()`。

## 全局调优（作用于默认 Handler）

`SetBatchRecv(bool)` / `SetBatchSend(bool)`（批量收发合并 syscall）、`SetAsyncResponse(bool)`、
`SetRecvBufferSize(n)` / `SetSendBufferSize(n)`、`SetSendQueueSize(n)`、
`SetAsyncExecutor(func(func()))`（自定义协程池执行 handler）、`SetHandler(h)`（整体替换全局 Handler）、
`SetLogger(...)`。这些影响后续新建的 Client/Server。

## 扩展模块

独立模块 `github.com/lesismal/arpcex`（目录 `extension/`）：

- `codec/msgpack`：msgpack 编解码器。
- `micro/etcd`、`micro/redis`：服务注册与发现（`Register`/`Discovery`）。
- 协议示例：kcp、quic、utp、websocket、tls、unixsocket 等自建 listener 接 `Serve`。

主模块内：`arpc/edgehub`（边缘节点 + 控制面 + 网关）、`arpc/arpchttp`（arpc handler 暴露为 HTTP）。

## 常见坑

- **两端 codec 不一致**：默认 JSON，一端换 Gob/msgpack 另一端必须同步，否则解码失败。
- **coder 不对称**：发送端加了 gzip coder，接收端也必须加对应解码 coder。
- **Call 传 0 超时**：返回 `ErrClientInvalidTimeoutZero`；要非阻塞用 `Notify`/`PushMsg` + `TimeZero`。
- **忘记 defer client.Stop()**：连接与心跳 goroutine 泄漏。
- **在 handler 里阻塞**：默认同步执行会阻塞该连接的读循环；重活用 `go` 或 `SetAsyncExecutor`。
- **服务端反向调用**：用 `ctx.Client` 拿到连接；客户端需先 `Handle` 注册被调方法。
- **泛型 Resp 用指针类型**：应传值类型（如 `RespT` 而非 `*RespT`），内部会自动取地址。
