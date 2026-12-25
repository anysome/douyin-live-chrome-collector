---
name: darkit-minit
description: >-
  Use this skill whenever writing, reviewing, or debugging Go services that use
  the minit module (github.com/darkit/minit) — a lightweight application
  initialization kernel providing modular startup with dependency ordering,
  generic dependency injection (Provide/Resolve/ResolveAll/Has), health checks
  (startup/readiness/liveness) with Kubernetes HTTP probe handlers, graceful
  shutdown with timeout, lifecycle event observation, and runtime snapshots.
  Trigger on: bootstrapping a Go microservice/daemon/CLI with ordered modules,
  wiring dependencies via minit DI, exposing /healthz /readyz /livez probes,
  implementing graceful shutdown, subscribing to lifecycle events, or using
  NewApp/AppBuilder/BaseLifecycleModule. Also use when someone mentions minit,
  darkit/minit, Provide/Resolve, StartupHandler/ReadinessHandler/LivenessHandler,
  MarkReady, or "modular Go app startup / K8s-ready service kernel". Emphasize
  implementing StopContext/CheckContext so shutdown and health timeouts work.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-minit

`minit`（`github.com/darkit/minit`）是轻量的 Go 应用初始化内核：按依赖顺序模块化启动、
泛型依赖注入、三类健康检查（startup/readiness/liveness）+ K8s 探针 handler、带超时的优雅关闭、
生命周期事件观测、运行时快照。适合把微服务/守护进程/CLI 的启动、依赖装配、健康暴露、优雅退出
统一收口。

> 导入：`import "github.com/darkit/minit"`（当前主线分支 `v1`）；模块接口在子包
> `github.com/darkit/minit/module`。

## 快速上手

模块实现 `module.Module`（至少 `DependsModule()`），内嵌 `module.BaseLifecycleModule` 即获得
Start/Stop/IsRunning：

```go
type Server struct {
    module.BaseLifecycleModule
    cfg *Config
}
func (*Server) DependsModule() []module.Module { return nil }

// 建议实现 StartContext/StopContext 以感知取消与超时
func (s *Server) StartContext(ctx context.Context) error { _ = s.BaseLifecycleModule.Start(); /* 启动 */ return nil }
func (s *Server) StopContext(ctx context.Context) error  { _ = s.BaseLifecycleModule.Stop();  /* 停止，尊重 ctx */ return nil }

func main() {
    app := minit.NewApp[*Server]("my-service").
        WithVersion("1.0.0").
        WithModule(&Server{}).
        EnableHealthCheck().
        WithShutdownTimeout(30 * time.Second)
    if err := app.Run(); err != nil { // Build + 阻塞至 SIGINT/SIGTERM + 优雅关闭
        log.Fatal(err)
    }
}
```

`Build()` 只初始化不阻塞；`Run()` = Build + 等信号 + 优雅关闭。模块按依赖拓扑排序启动、逆序停止。

## 依赖注入（泛型）

```go
minit.Provide(&Database{})                        // 注册
db, err := minit.Resolve[*Database]()             // 解析
db := minit.MustResolve[*Database]()              // 解析失败即 panic（依赖必然存在时）
all := minit.ResolveAll[Handler]()                // 同类型全部实例
ok := minit.Has[*Cache]()                         // 是否已注册
minit.Provide(&Redis{}, minit.WithServiceName("session")) // 命名实例
```

模块取用：`minit.GetModule[*Server]()` / `minit.MustGetModule[*Server]()`。

## 健康检查与 K8s 探针

```go
app.EnableHealthCheck()
minit.AddReadinessCheck("db", func() error { return db.Ping() })
minit.AddLivenessCheckWithTimeout("bus", 2*time.Second, func() error { return bus.Ping() })

// 暴露探针（healthy→200，不健康→503，仅 GET/HEAD）
mux.Handle("/startupz", minit.StartupHandler())
mux.Handle("/readyz",   minit.ReadinessHandler())
mux.Handle("/livez",    minit.LivenessHandler())
```

就绪门控：`minit.MarkReady()` / `minit.MarkNotReady(reason)` / `minit.IsReady()`。

**超时要生效必须实现 CheckContext**：只实现 `IHealthCheck.Check()` 的检查在超时后仍会泄漏
后台 goroutine；实现 `health.ContextHealthCheck.CheckContext(ctx)` 才能真正被 ctx 取消。

## 优雅关闭

```go
app.WithShutdownTimeout(30 * time.Second)  // 约束整个停止阶段
// Run() 收到 SIGINT/SIGTERM 自动优雅关闭；也可手动：
minit.Shutdown()                            // 或 minit.ShutdownContext(ctx) / minit.Exit(code)
```

**关闭超时要生效必须实现 StopContext**：`ShutdownTimeout` 会派生带超时的 ctx 传给
`StopContext(ctx)`；若模块只实现无 ctx 的 `Stop()` 且在里面阻塞，仍会拖住关闭。
一次性清理（关连接池、flush 日志）可放 `AddInitCallback` 之外的 `ShutdownModule.Shutdown()`。

## 生命周期事件与运行时快照

```go
cancel := minit.SubscribeLifecycleEvents(func(e minit.LifecycleEvent) {
    // e.Type: AppStarting/Started/Stopping/Stopped/ModulePhaseCompleted/HealthCheckCompleted
})
defer cancel()

info, _ := minit.AppInfo()             // 应用信息
mods, _ := minit.ModuleStatus()        // 各模块快照
snap, _ := minit.RuntimeSnapshot()     // 运行时全景
mux.Handle("/debug/runtime", minit.RuntimeJSONHandler())
```

## 日志

`minit.SetLogger(l)` / `minit.SetLogLevel(minit.LevelInfo)` / `minit.GetLogger()`；
`AppBuilder.WithLogger(l)` 设置 per-app logger（优先于全局）。

## 关键约束（先看）

- **实现 StartContext/StopContext**：否则启动/关闭超时无法约束你的模块（见上）。
- **健康检查实现 CheckContext**：否则超时后 goroutine 泄漏。
- **DI 是全局注册表**：`Provide`/`Resolve` 作用于进程级注册表；测试间注意 `Clear[T]()` 清理。
- **模块依赖成环会在 Build 期报错**：`DependsModule` 构成有向图，Kahn 拓扑排序检测环。
- **探针每次请求实时执行检查**：无缓存，慢检查会阻塞探针到超时；高频 scrape 注意后端压力。

## 进一步阅读

- `references/api.md` — AppBuilder 全部链式选项、DI 与模块接口全集、健康检查分类与注册方式、
  探针/快照 handler、生命周期事件类型、运行/关闭控制、日志接口、常见坑。
