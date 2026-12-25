// Command skillcheck 仅用于编译期校验 darkit-sse 技能文档中出现的 API 是否真实存在。
// 它不做断言、不启动服务，通过 `go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"context"
	"log/slog"
	"net/http"
	"time"

	sse "cnb.cool/zishuo/sse"
)

type payload struct{ N int }

func main() {
	// Hub 与选项
	hub := sse.NewHub(
		sse.WithStore(sse.NewMemoryStore()),
		sse.WithEnableResendEvents(),
		sse.WithLogger(slog.Default()),
		sse.WithMaxConnections(1000),
		sse.WithPushBufferSize(256),
		sse.WithWorkerNum(4),
		sse.WithAuthCallback(func(r *http.Request) (string, error) { return "uid", nil }),
		sse.WithHMACAuth("secret", 5*time.Minute),
		sse.WithPushFailedHandleFn(func(uid string, e *sse.Event) {}),
		sse.WithOnConnectHook(func(uid string, topics []string) {}),
		sse.WithOnDisconnectHook(func(uid string) {}),
	)

	// HTTP
	mux := http.NewServeMux()
	mux.Handle("/sse", sse.WithUserIDFromQuery("uid")(hub.ServeHandler(
		sse.WithServeCORSOrigin("*"),
		sse.WithServeExtraHeaders(map[string]string{"X-App": "demo"}),
	)))
	mux.Handle("/push", hub.PushEventHandler()) // 需自行加鉴权
	_ = mux

	// 推送
	e := &sse.Event{Event: "msg", Data: payload{N: 1}}
	_ = e.CheckValid()
	_ = hub.Push([]string{"a"}, e)
	_ = hub.Broadcast(e)
	_ = hub.PushOne("a", e)
	_ = hub.PushTo(e, "a", "b")
	_ = hub.PushTopic("room", e)
	_ = hub.PushTopics([]string{"r1", "r2"}, e)
	hub.PushHeartBeat("a")
	_ = hub.OnlineClientsNum()
	hub.PrintPushStats()

	// 泛型助手
	_ = sse.PushTypedOne(hub, "a", "msg", payload{N: 2})
	_ = sse.PushTypedTo(hub, "msg", payload{N: 3}, "a", "b")
	_ = sse.PushTypedTopic(hub, "room", "msg", payload{N: 4})
	_ = sse.PushTypedBroadcast(hub, "msg", payload{N: 5})

	// LLM 流式
	ctx := context.Background()
	if stream := hub.NewLLMStream("a", sse.WithStreamEventType("delta")); stream != nil {
		_ = stream.Chunk(ctx, "token")
		_ = stream.Done(ctx)
		_ = stream.Error(ctx, http.ErrBodyNotAllowed)
	}

	// 关闭
	hub.CloseAllowReconnect()
	hub.Close()

	// 客户端
	client := sse.NewClient("http://localhost:8080/sse?uid=a",
		sse.WithClientHeaders(map[string]string{"Authorization": "Bearer x"}),
		sse.WithClientLogger(slog.Default()),
		sse.WithClientReconnectTimeInterval(2*time.Second),
		sse.WithClientMaxRetries(-1),
		sse.WithClientMaxBackoff(30*time.Second),
	)
	client.OnEvent("msg", func(ev *sse.Event) {})
	client.OnStream(func(data any, done bool) {})
	if err := client.Connect(); err == nil {
		_ = client.GetConnectStatus()
		<-client.Wait()
		client.Disconnect()
	}

	// 事件辅助
	_ = sse.CloseEvent()
	_ = sse.DefaultEventType
	var _ sse.Store = sse.NewMemoryStore()
}
