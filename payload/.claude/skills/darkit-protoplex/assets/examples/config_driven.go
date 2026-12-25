//go:build ignore

// config_driven 演示 YAML 配置驱动 + 热重载 + 指标 + 健康探针的完整形态。
// 运行： go run config_driven.go -config config.yaml
package main

import (
	"context"
	"flag"
	"log"
	"os/signal"
	"syscall"

	"github.com/darkit/protoplex"
	"github.com/darkit/protoplex/config"
)

func main() {
	configPath := flag.String("config", "config.yaml", "配置文件路径")
	flag.Parse()

	// Open 会加载配置并起 watcher 协程监听文件变化。
	cm, err := config.Open(*configPath)
	if err != nil {
		log.Fatalf("加载配置失败: %v", err)
	}
	defer cm.Close()

	cfg := cm.Current()
	// 让连接池配置生效到全局默认，供 manager 使用。
	protoplex.DefaultPoolConfig = cfg.Pool

	pm := protoplex.NewProtocolManager(
		protoplex.WithMaxConnections(cfg.Server.MaxConnections),
		protoplex.WithBufferSize(cfg.Server.BufferSize),
		protoplex.WithIdentifyTimeout(cfg.Server.IdentifyTimeout),
		protoplex.WithIdentifyMinBytes(cfg.Server.IdentifyMinBytes),
		protoplex.WithCacheTTL(cfg.Server.CacheTTL),
		protoplex.WithDialTimeout(cfg.Server.DialTimeout),
		protoplex.WithSecurityConfig(cfg.Security),
	)
	defer pm.Close()

	// 应用协议表（含 enabled 过滤）。
	pm.ApplyConfig(cfg)

	// 收到 SIGINT/SIGTERM 取消 ctx；Start(ctx) 依赖它做生命周期管理。
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	// 指标导出器。
	var exporter *protoplex.MetricsExporter
	if cfg.Metrics.EnablePrometheus {
		exporter = protoplex.NewMetricsExporter(pm, cfg.Metrics.MetricsPort)
		if err := exporter.Start(ctx); err != nil {
			log.Fatalf("启动指标导出失败: %v", err)
		}
		defer exporter.Stop()
	}

	// 健康探针。
	hc := protoplex.NewHealthChecker(pm, 8086)
	if err := hc.Start(ctx); err != nil {
		log.Fatalf("启动健康探针失败: %v", err)
	}
	defer hc.Stop()

	// 订阅配置变更，运行时零中断热更新。
	go func() {
		for newCfg := range cm.Watch() {
			log.Println("检测到配置变化，热更新中…")
			pm.ApplyConfig(newCfg)
		}
	}()

	log.Printf("protoplex 监听 %s", cfg.Server.Address)
	if err := pm.RunServer(ctx, cfg.Server.Address); err != nil && ctx.Err() == nil {
		log.Fatalf("运行失败: %v", err)
	}
}
