//go:build ignore

// dashboard 演示接入 HTTP dashboard（独立子模块 github.com/darkit/cron/dashboard）。
// 该文件依赖 dashboard 子模块，需在启用了该依赖的模块中运行：
//   go get github.com/darkit/cron/dashboard
//   go run dashboard.go
package main

import (
	"context"
	"log"
	"os/signal"
	"syscall"

	"github.com/darkit/cron"
	"github.com/darkit/cron/dashboard"
)

func main() {
	c := cron.New()
	defer c.Close()

	_ = c.Schedule("report", cron.EveryMinute, func(ctx context.Context) {
		log.Println("report")
	})
	if err := c.Start(); err != nil {
		log.Fatalf("start cron: %v", err)
	}

	// 生产环境务必设置 API Key；仅内网访问时绑定 127.0.0.1。
	// 需要独立前端跨域访问时用 WithAllowedOrigins 显式白名单。
	srv := dashboard.NewServer(c, "127.0.0.1:8080",
		dashboard.WithAPIKey("change-me-in-prod"),
		dashboard.WithAllowedOrigins([]string{"https://ops.example.com"}),
	)
	if err := srv.Start(); err != nil { // 幂等：重复 Start 返回错误
		log.Fatalf("start dashboard: %v", err)
	}
	defer srv.Stop()

	log.Println("dashboard on http://127.0.0.1:8080  (需带 X-API-Key)")

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()
}
