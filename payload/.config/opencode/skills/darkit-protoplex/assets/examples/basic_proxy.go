//go:build ignore

// basic_proxy 演示最小可运行的单端口协议分流代理。
// 运行： go run basic_proxy.go
package main

import (
	"context"
	"log"
	"os"
	"os/signal"
	"syscall"

	"github.com/darkit/protoplex"
	"github.com/darkit/protoplex/protocols"
)

func main() {
	pm := protoplex.NewProtocolManager(
		protoplex.WithMaxConnections(10000),
	)
	defer pm.Close() // 释放连接池、安全管理器、后台协程

	// 每个协议一条规则：识别到该协议就转发到对应的裸 IP:PORT 后端。
	// 注意：同时注册 HTTP 与 WebSocket 时，依赖内置优先级（WebSocket=11 > HTTP=10）
	// 让 WebSocket 先做深度验证，别手动把 HTTP 抬高。
	pm.AddProtocols(
		protocols.NewHTTPWebDAVProtocol("127.0.0.1:8080"),
		protocols.NewWebSocketProtocol("127.0.0.1:8081"),
		protocols.NewSSHProtocol("127.0.0.1:22"),
		protocols.NewRedisProtocol("127.0.0.1:6379"),
		protocols.NewTLSProtocol("127.0.0.1:8443"),
	)

	// 收到 SIGINT/SIGTERM 时取消 ctx，RunServer 随之优雅返回。
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	log.Println("protoplex 监听 :9090")
	if err := pm.RunServer(ctx, ":9090"); err != nil && ctx.Err() == nil {
		log.Fatalf("运行失败: %v", err)
	}
	os.Exit(0)
}
