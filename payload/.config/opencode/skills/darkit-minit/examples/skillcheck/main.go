// Command skillcheck 仅用于编译期校验 darkit-minit 技能文档中出现的 API 是否真实存在。
// 它不做断言、不实际 Run（会阻塞），通过 `go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"context"
	"fmt"
	"net/http"
	"time"

	"github.com/darkit/minit"
	"github.com/darkit/minit/health"
	"github.com/darkit/minit/module"
)

// demoModule 内嵌 BaseLifecycleModule 并实现 Start/StopContext。
type demoModule struct {
	module.BaseLifecycleModule
}

func (*demoModule) DependsModule() []module.Module { return nil }

func (m *demoModule) StartContext(ctx context.Context) error {
	return m.BaseLifecycleModule.Start()
}

func (m *demoModule) StopContext(ctx context.Context) error {
	_ = m.BaseLifecycleModule.Stop()
	return nil
}

// stubCheck 实现 health.IHealthCheck。
type stubCheck struct{}

func (stubCheck) Check() (string, error) { return "stub", nil }
func (stubCheck) Timeout() time.Duration { return time.Second }

type Database struct{}

func main() {
	// 构建
	app := minit.NewApp[*demoModule]("demo").
		WithVersion("1.0.0").
		WithLogo("DEMO").
		WithLogger(minit.GetLogger()).
		WithModule(&demoModule{}).
		EnableHealthCheck().
		EnableMachineID().
		WithShutdownTimeout(30 * time.Second)
	_ = app.GetModules()
	_, _ = app.GetModuleGraph()
	if err := app.Build(); err != nil {
		return
	}

	// 快捷初始化
	_ = minit.DefaultConfig()
	_ = minit.Initialize[*demoModule]

	// DI
	_ = minit.Provide(&Database{}, minit.WithServiceName("primary"))
	_, _ = minit.Resolve[*Database]()
	_ = minit.MustResolve[*Database]
	_ = minit.ResolveAll[*Database]()
	_ = minit.Has[*Database]()
	minit.Clear[*Database]()
	_, _ = minit.GetModule[*demoModule]()
	_ = minit.MustGetModule[*demoModule]

	// 健康检查
	minit.AddHealthCheck("basic", func() error { return nil })
	minit.AddStartupHealthCheck("boot", func() error { return nil })
	minit.AddReadinessCheck("db", func() error { return nil })
	minit.AddLivenessCheckWithTimeout("bus", 2*time.Second, func() error { return nil })
	minit.AddHealthCheckFor(minit.HealthKindReadiness, "cache", func() error { return nil })
	minit.RegisterHealthCheck(stubCheck{})
	_ = minit.RunHealthChecks(minit.HealthKindReadiness)
	_ = minit.RunReadinessChecks()
	_ = minit.RunStartupHealthChecks()
	_ = minit.RunLivenessChecks()

	// 就绪门控
	_ = minit.MarkReady()
	_ = minit.MarkNotReady("draining")
	_ = minit.IsReady()

	// 探针与快照 handler
	mux := http.NewServeMux()
	mux.Handle("/startupz", minit.StartupHandler())
	mux.Handle("/readyz", minit.ReadinessHandler())
	mux.Handle("/livez", minit.LivenessHandler())
	mux.Handle("/healthz", minit.HealthHandler(minit.HealthKindReadiness, minit.HealthKindLiveness))
	mux.Handle("/debug/runtime", minit.RuntimeJSONHandler())
	_ = mux

	// 快照
	_, _ = minit.AppInfo()
	_, _ = minit.ModuleStatus()
	_, _ = minit.HealthSnapshot(minit.HealthKindReadiness)
	_, _ = minit.RuntimeSnapshot()

	// 生命周期事件
	cancel := minit.SubscribeLifecycleEvents(func(e minit.LifecycleEvent) {
		if e.Type == minit.LifecycleEventAppStopping {
			fmt.Println("stopping", e.AppName)
		}
	})
	defer cancel()

	// 运行/关闭控制
	minit.AddInitCallback("warmup", func() {})
	_ = minit.GetMachineID()
	minit.SetLogLevel(minit.LevelInfo)
	_ = minit.WaitContext
	_ = minit.Wait
	_ = minit.RunContext
	_ = minit.ShutdownContext
	_ = minit.Exit

	// 使用 health 子包接口以引用
	var _ health.IHealthCheck = stubCheck{}
}
