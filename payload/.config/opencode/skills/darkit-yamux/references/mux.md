# 多路复用：Session 与 Stream

包 `cnb.cool/zishuo/yamux`。与 hashicorp/yamux API 兼容。

## 建立会话

```go
cfg := yamux.DefaultConfig()   // *Config，可改字段
sess, err := yamux.Server(conn, cfg)   // 服务端（conn 为任意 io.ReadWriteCloser / net.Conn）
sess, err := yamux.Client(conn, cfg)   // 客户端
```

两端都能 Open 和 Accept；Server/Client 只决定 streamID 奇偶与初始角色。

## Session API

```go
sess.Open() (net.Conn, error)                  // 开一路流（返回 net.Conn）
sess.OpenStream() (*Stream, error)             // 开一路流（返回 *Stream）
sess.OpenContext(ctx) / OpenStreamContext(ctx) // 带取消
sess.Accept() (net.Conn, error)                // 接受对端开的流
sess.AcceptStream() (*Stream, error)
sess.AcceptStreamWithContext(ctx)

sess.Ping() (time.Duration, error)             // 测 RTT / keepalive
sess.GoAway() error                            // 通知对端不再接受新流（优雅下线）
sess.Close() error                             // 关闭整个会话及所有流
sess.IsClosed() / CloseChan()                  // 状态
sess.NumStreams() / Streams() / AcceptBacklog()
sess.Config()
```

## Stream 是 net.Conn

```go
s.Read(b) / s.Write(b)          // net.Conn 语义
s.WriteTo(w) / s.ReadFrom(r)    // 零拷贝转发
s.CloseWrite() / s.HalfClose()  // 半关闭（只关写方向，仍可读）
s.Close()                       // 关闭该流
s.SetDeadline / SetReadDeadline / SetWriteDeadline
s.StreamID() / s.Session() / s.IsClosed() / s.CloseChan()
```

## ⚠️ 并发约束

- **可以**在不同 goroutine 并发调用同一 Stream 的 Read、Write、Close。
- **不可以**多个 goroutine 同时 Write 同一个 Stream（Write 不可重入）。每个 Stream 的写入口收敛到单一 goroutine，或自行加锁。
- 每个 Stream 用完**必须 Close**，否则占用流配额（AcceptBacklog / synCh），最终 Open 阻塞。

## Config 关键字段

`DefaultConfig()` 后按需改：

- `AcceptBacklog`：未 Accept 的入站流积压上限（也决定并发 Open 的 synCh 配额）。
- `MaxStreamWindowSize`：单流接收窗口（流控）。
- `KeepAliveInterval` / `EnableKeepAlive`：心跳保活。
- `ConnectionWriteTimeout`：单次底层写超时（**别设 0**，否则慢连接会让 sendLoop 无限阻塞、goroutine 泄漏）。
- `StreamOpenTimeout` / `StreamCloseTimeout` / `StreamIdleTimeout`：流生命周期兜底（都关掉时，SYN-sent 后被本端 Close 的流配额可能泄漏，至少保留其一）。

## 优雅关闭

- 主动下线：先 `GoAway()`（对端停开新流）→ 等在途流处理完 → `Close()`。
- `Close()` 会关闭底层 conn 并强制关闭所有流，阻塞在 Read/Write 的 goroutine 会被唤醒返回终态。

## 从 hashicorp/yamux 迁移

API 基本兼容（`Server`/`Client`/`Open`/`Accept`/`Ping`/`Config`）。额外增强：`OpenContext`/`AcceptStreamWithContext`、`WriteTo`/`ReadFrom` 零拷贝、`HalfClose`、hooks、更细的 timeout 字段。改 import 路径即可，注意上面的 Config 字段差异。
