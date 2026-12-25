//go:build ignore

// job_with_options 演示 JobOptions（超时/重试/异步/并发/失败熔断）、
// 一次性任务、限次任务，以及运行时控制。
// 运行： go run job_with_options.go
package main

import (
	"context"
	"errors"
	"log"
	"time"

	"github.com/darkit/cron"
)

func main() {
	c := cron.New(
		cron.WithEventHook(cron.NewEventLoggerHook(nil)), // 结束时打日志
	)
	defer c.Close()

	// 异步 + 超时 + 重试 + 失败熔断
	err := c.Schedule("fetch", "@every 3s", func(ctx context.Context) {
		// 尊重 ctx：超时/取消时尽快返回
		select {
		case <-ctx.Done():
		case <-time.After(200 * time.Millisecond):
		}
	}, cron.JobOptions{
		Async:         true,            // 并发执行，不阻塞后续触发
		MaxConcurrent: 4,               // 最多 4 个并发实例，超限跳过
		Timeout:       2 * time.Second, // 单次执行超时
		MaxRetries:    2,               // 失败重试 2 次
		RetryInterval: time.Second,
		FailThreshold: 5,               // 连续失败 5 次自动熔断暂停
		PauseDuration: time.Minute,
		Labels:        map[string]string{"team": "data"},
	})
	if err != nil {
		log.Fatalf("schedule fetch: %v", err)
	}

	// 一次性任务：10 秒后执行一次
	_ = c.ScheduleOnceAt("one-shot", time.Now().Add(10*time.Second), func(ctx context.Context) {
		log.Println("one-shot fired")
	})

	// 限次任务：每 2 秒执行，最多 3 次后自动过期移除
	_ = c.ScheduleLimited("limited", "@every 2s", 3, func(ctx context.Context) {
		log.Println("limited run")
	})

	// 用实现 Job 接口的对象
	_ = c.ScheduleJob("cleanup", cron.EveryHour, cleanupJob{})

	if err := c.Start(); err != nil {
		log.Fatalf("start: %v", err)
	}
	defer c.StopGracefully(5 * time.Second)

	// 运行时控制示例
	time.Sleep(time.Second)
	_ = c.RunNow("fetch")                        // 立即额外触发一次
	_ = c.Update("fetch", "@every 5s")           // 改调度周期
	_ = c.Pause("limited")                       // 暂停
	_ = c.Resume("limited")                      // 恢复

	time.Sleep(15 * time.Second)
	if stats, ok := c.GetStats("fetch"); ok {
		log.Printf("fetch stats: %+v", stats)
	}
}

type cleanupJob struct{}

func (cleanupJob) Name() string { return "cleanup" }
func (cleanupJob) Run(ctx context.Context) error {
	if ctx.Err() != nil {
		return ctx.Err()
	}
	// ... 清理逻辑 ...
	return errors.New("nothing to clean") // 返回 error 触发重试/失败统计
}
