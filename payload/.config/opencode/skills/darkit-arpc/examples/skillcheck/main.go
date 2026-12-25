// Command skillcheck 仅用于编译期校验 darkit-arpc 技能文档中出现的 API 是否真实存在。
// 它不做断言、不实际起服务，通过 `go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"context"
	"errors"
	"net"
	"time"

	"github.com/lesismal/arpc"
	"github.com/lesismal/arpc/codec"
)

type Req struct{ Name string }
type Resp struct{ Msg string }

func main() {
	ctx := context.Background()

	// 服务端
	svr := arpc.NewServer()
	svr.Handler.Handle("/echo", func(c *arpc.Context) {
		var req Req
		_ = c.Bind(&req)
		_ = c.Write(&Resp{Msg: req.Name})
		_ = c.Body()
		_ = c.WriteWithTimeout(&Resp{}, time.Second)
		c.Set("k", 1)
		_, _ = c.Get("k")
		_ = c.Values()
		_ = c.Error(errors.New("x"))
		_ = c.Client
		_ = c.Message
	})
	svr.Handler.Use(func(c *arpc.Context) { c.Next() })
	svr.Handler.BeforeRecv(func(net.Conn) error { return nil })
	svr.Handler.BeforeSend(func(net.Conn) error { return nil })
	go func() { _ = svr.Run("127.0.0.1:0") }()
	defer svr.Stop()

	// 编解码
	codec.DefaultCodec = &codec.GobCodec{}
	_ = &codec.JSONCodec{}

	// 全局调优
	arpc.SetBatchRecv(true)
	arpc.SetBatchSend(true)
	arpc.SetAsyncResponse(true)
	arpc.SetSendQueueSize(1024)
	arpc.SetRecvBufferSize(8192)
	arpc.SetSendBufferSize(8192)
	arpc.SetAsyncExecutor(func(f func()) { go f() })

	dialer := func() (net.Conn, error) { return net.DialTimeout("tcp", "127.0.0.1:8888", time.Second) }

	// 客户端
	client, err := arpc.NewClient(dialer)
	if err != nil {
		return
	}
	defer client.Stop()
	client.Codec = codec.DefaultCodec
	client.Handler.Handle("/push", func(c *arpc.Context) {})
	stop := client.Keepalive(30 * time.Second)
	defer stop()

	// 原生调用
	var rsp Resp
	_ = client.Call("/echo", &Req{Name: "a"}, &rsp, 5*time.Second)
	_ = client.CallWith(ctx, "/echo", &Req{}, &rsp)
	_ = client.CallContext(ctx, "/echo", &Req{}, &rsp)
	_ = client.CallAsync("/echo", &Req{}, func(c *arpc.Context, err error) {
		var r Resp
		_ = c.Bind(&r)
	}, 5*time.Second)
	_ = client.Notify("/event", &Req{}, arpc.TimeZero)
	_ = client.NotifyWith(ctx, "/event", &Req{})
	_ = client.NotifyContext(ctx, "/event", &Req{})

	// 泛型助手
	_, _ = arpc.Call[Req, Resp](client, "/echo", Req{Name: "g"}, 5*time.Second)
	_, _ = arpc.CallContext[Req, Resp](ctx, client, "/echo", Req{})
	_ = arpc.CallAsync[Req, Resp](client, "/echo", Req{}, func(r Resp, err error) {}, 5*time.Second)
	_ = arpc.Notify[Req](client, "/event", Req{}, arpc.TimeForever)
	_ = arpc.NotifyContext[Req](ctx, client, "/event", Req{})

	// 连接池
	pool, err := arpc.NewClientPool(dialer, 4)
	if err == nil {
		_ = pool.Next()    // 轮询取一条
		_ = pool.Get(0)    // 按索引取
		_ = pool.Size()
		defer pool.Stop()
	}
	_, _ = arpc.NewClientPoolFromDialers([]arpc.DialerFunc{dialer})

	// 错误
	_ = errors.Is(err, arpc.ErrClientTimeout)
	_ = arpc.ErrClientStopped
	_ = arpc.ErrClientReconnecting
	_ = arpc.ErrClientOverstock
}
