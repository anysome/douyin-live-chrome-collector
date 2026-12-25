# 内部适配器：零端口转发

普通模式下 protoplex 识别协议后把连接转发到**另一个后端地址**。内部适配器让你**直接在本进程处理**该协议的连接——识别到协议后，不做任何网络转发，直接把 `net.Conn` 交给你的 handler。适合：网关内嵌轻量服务、协议探测/蜜罐、把已有 `http.Handler` 挂到分流端口。

## 核心类型

```go
type InternalServiceHandler func(net.Conn)   // 你的处理函数，拿到裸连接
type ProtocolCreateFunc func(target string, establish ...protocols.EstablishConnection) *protocols.Protocol
```

`ProtocolCreateFunc` 正是每个 `protocols.NewXxxProtocol` 的签名，所以可以直接把构造函数当参数传。

## 一行式注册（最常用）

```go
pm.AddProtocol(protoplex.CreateInternalProtocol(
	protocols.NewRedisProtocol,   // 用哪个协议的匹配规则
	handleRedis,                  // 命中后由谁处理
))

func handleRedis(conn net.Conn) {
	defer conn.Close()            // ⚠️ 生命周期归你，务必自己关
	conn.Write([]byte("+PONG\r\n"))
}
```

`CreateInternalProtocol(createFunc, handler)` 内部用一个占位 target 构造协议，并把 handler 包成 `EstablishConnection` 挂上去。识别命中后 manager 调用 handler 而非走连接池转发。

## 把 http.Handler 直接挂上去

```go
mux := http.NewServeMux()
mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
	w.Write([]byte("ok"))
})

// 识别到 HTTP 就用这个 handler 在进程内服务，零转发
pm.AddProtocol(protoplex.CreateInternalHTTPProtocolWithHandler(mux))
```

底层原理：`CreateHTTPHijackHandler(handler http.Handler) InternalServiceHandler` 把标准 `http.Handler` 适配成劫持裸连接、解析 HTTP 请求、回写响应的处理器；`CreateInternalHTTPProtocolWithHandler` 是它 + HTTP 协议识别的组合封装。

需要更底层控制时可单独用：

```go
raw := protoplex.CreateInternalHTTPProtocolWithHandler(mux)          // 便捷组合
h := protoplex.CreateHTTPHijackHandler(mux)                         // 只要 handler 适配器
p := protoplex.CreateInternalProtocol(protocols.NewHTTPWebDAVProtocol, h) // 自己组合
```

## handler 里的注意事项

1. **必须 `defer conn.Close()`**——没有连接池托底，忘了就泄漏 fd。
2. handler 在独立 goroutine 里跑，**不要阻塞太久也别 panic**（panic 会被上层 recover 记指标，但仍应避免）。
3. 首包已被读走用于识别；HTTP 劫持适配器会把首包重新拼回请求解析，自定义 handler 若需要首包，用带 `initialData` 的 `EstablishConnection` 形式自行构造协议。
4. 内部协议同样参与三级匹配和优先级排序，**优先级遮蔽坑照样适用**（见 `protocols.md`）。

## 混用

内部适配器与普通转发协议可以在同一个 manager 里共存：一部分协议进程内处理，另一部分转发到外部后端。

```go
pm.AddProtocol(protoplex.CreateInternalHTTPProtocolWithHandler(mux)) // HTTP 进程内
pm.AddProtocol(protocols.NewRedisProtocol("127.0.0.1:6379"))         // Redis 转发外部
```
