//go:build ignore

// basic 演示最小可运行的定时任务：注册、启动、信号驱动优雅停止。
// 运行： go run basic.go
package main

import (
	"context"
	"log"
	"os/signal"
	"syscall"
	"time"

	"github.com/darkit/cron"
)

func main() {
	c := cron.New()
	defer c.Close() // 释放调度器与后台协程（幂等）

	// 每 5 秒执行；handler 必须尊重 ctx.Done() 以支持超时/取消
	err := c.Schedule("heartbeat", "@every 5s", func(ctx context.Context) {
		select {
		case <-ctx.Done():
			return
		default:
			log.Println("heartbeat")
		}
	})
	if err != nil {
		log.Fatalf("schedule: %v", err)
	}

	if err := c.Start(); err != nil {
		log.Fatalf("start: %v", err)
	}

	// 等待中断信号，然后优雅停止（等待在途执行，最多 5 秒）
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()

	log.Println("shutting down...")
	c.StopGracefully(5 * time.Second)
}
