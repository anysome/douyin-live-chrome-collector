//go:build ignore

// basic 演示搭建一个带外部认证的 TURN/STUN relay，并用 ServerManager 管理用户。
// 运行： go run basic.go
package main

import (
	"context"
	"log"
	"net"
	"os/signal"
	"syscall"
	"time"

	"github.com/darkit/turn"
)

func main() {
	builder := turn.New(
		turn.WithRealm("turn.example.com"),
		turn.WithAddress("0.0.0.0:3478"),
		turn.WithExternalIP("203.0.113.10"),         // relay 对外广告的公网 IP（必配其一）
		turn.WithPortRange(49152, 65535),            // UDP relay 端口范围
		turn.WithTCPPortRange(49152, 65535),         // TCP relay(RFC 6062) 端口范围
		turn.WithExternalAuth("your-shared-secret"), // 启用 REST 外部认证
		turn.WithDenyPeers("100.64.0.0/10"),         // 追加拒绝网段（默认已拒私网/环回/元数据）
		turn.WithLogging("json", "info"),
	)

	cfg, err := builder.Config()
	if err != nil {
		log.Fatalf("config: %v", err)
	}

	server, err := builder.Start()
	if err != nil {
		log.Fatalf("start: %v", err)
	}

	// 用 ServerManager 签发/管理用户凭证
	mgr := turn.NewServerManager(server, cfg)
	mgr.StartCleanupRoutine(time.Minute, 30*time.Minute) // 定期清理不活跃用户

	username, password, err := mgr.CreateUser("alice", net.ParseIP("198.51.100.5"))
	if err != nil {
		log.Fatalf("create user: %v", err)
	}
	log.Printf("issued credential: username=%s password=%s", username, password)

	// 优雅停止
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	_ = mgr.Stop(shutdownCtx)
}
