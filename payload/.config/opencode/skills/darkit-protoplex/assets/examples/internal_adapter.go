//go:build ignore

// internal_adapter 演示零端口转发：识别到协议后直接在本进程处理连接，不做网络转发。
// 运行： go run internal_adapter.go
package main

import (
	"context"
	"log"
	"net"
	"net/http"
	"os/signal"
	"syscall"

	"github.com/darkit/protoplex"
	"github.com/darkit/protoplex/protocols"
)

func main() {
	pm := protoplex.NewProtocolManager()
	defer pm.Close()

	// 1) 把标准 http.Handler 直接挂到分流端口，进程内服务 HTTP，零转发。
	mux := http.NewServeMux()
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte("hello from internal http service"))
	})
	pm.AddProtocol(protoplex.CreateInternalHTTPProtocolWithHandler(mux))

	// 2) 用一行式注册，把某协议的连接交给自定义 handler。
	//    handler 拿到裸 net.Conn，生命周期归自己——务必 defer conn.Close()。
	pm.AddProtocol(protoplex.CreateInternalProtocol(protocols.NewRedisProtocol, handleRedis))

	// 3) 内部适配器可与普通转发协议共存。
	pm.AddProtocol(protocols.NewSSHProtocol("127.0.0.1:22")) // 这条仍是转发

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	log.Println("protoplex（内部适配器）监听 :9090")
	if err := pm.RunServer(ctx, ":9090"); err != nil && ctx.Err() == nil {
		log.Fatalf("运行失败: %v", err)
	}
}

// handleRedis 在进程内应答一个极简的 Redis PING/PONG。
func handleRedis(conn net.Conn) {
	defer conn.Close() // 零转发模式下连接生命周期归你，别忘了关
	buf := make([]byte, 1024)
	for {
		n, err := conn.Read(buf)
		if err != nil {
			return
		}
		if n > 0 {
			// 简化：任意入站都回 +PONG
			if _, err := conn.Write([]byte("+PONG\r\n")); err != nil {
				return
			}
		}
	}
}
