# minit API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [创建与运行](#创建与运行)
2. [模块接口](#模块接口)
3. [依赖注入](#依赖注入)
4. [健康检查](#健康检查)
5. [HTTP 探针与快照](#http-探针与快照)
6. [就绪门控](#就绪门控)
7. [生命周期事件](#生命周期事件)
8. [运行与关闭控制](#运行与关闭控制)
9. [日志](#日志)
10. [常见坑](#常见坑)

## 创建与运行

`NewApp[T module.Module](appName string) *AppBuilder[T]`，链式选项：
`WithConfig(Config)` · `WithVersion(v)` · `WithLogo(s)` / `WithLogoAlignLeft/Center()` ·
`WithLogger(l)` · `WithModule(module.Module)` · `EnableHealthCheck()` · `EnableMachineID()` ·
`WithShutdownTimeout(d)` · `WithBuildTime/WithGitCommitID/WithBuildInfo(...)`。
`GetModules()` · `GetModuleGraph()`。

终结：`Build() error`（只初始化）· `BuildContext(ctx)` · `Run() error`（Build + 等信号 + 优雅关闭）·
`RunContext(ctx)`。快捷：`Initialize[T module.Module](config Config) error`、`DefaultConfig() Config`、
`(*Config).Validate()`（ShutdownTimeout ≤0 时补 30s）。

## 模块接口（子包 module）

- `Module`：`DependsModule() []Module`（必需）。
- `LifecycleModule`：`Start()/Stop()/IsRunning()`——内嵌 `BaseLifecycleModule` 即可（atomic 实现，幂等）。
- `StartContextModule`：`StartContext(ctx) error` / `StopContextModule`：`StopContext(ctx) error`
  ——**实现它们才能让启动/关闭超时约束到本模块**。
- `PriorityModule`：`Priority() int`；`ConcurrentModule`：`InitializeConcurrent() bool`。
- 分阶段：`PreInitializeModule/InitializeModule/PostInitializeModule/ShutdownModule`。
- 依赖计算：`GetDependModules(startupModule) ([]Module, error)`；分层：`BuildLevels`（Kahn 拓扑，含环检测）。

## 依赖注入（全泛型，进程级注册表）

```go
Provide[T any](service T, opts ...ServiceOption) error   // WithServiceName(name)
Resolve[T any](name ...string) (T, error)
MustResolve[T any](name ...string) T                     // 失败 panic（本仓库新增）
ResolveAll[T any]() []ServiceEntry[T]
Has[T any]() bool
Clear[T any]()
GetModule[T any]() (T, error) ; MustGetModule[T any]() T
```

底层 `registry` 包另导出 `Register/Resolve/ResolveAll/Has/Clear/Reset/WithName/TakeSnapshot/Restore`。

## 健康检查

按类别注册（`...WithTimeout` 变体的超时参数在中间：`(name, timeout, fn)`）：

```go
AddHealthCheck(name string, fn func() error)
AddHealthCheckWithTimeout(name string, timeout time.Duration, fn func() error)
AddStartupHealthCheck(name, fn) / AddStartupHealthCheckWithTimeout(name, timeout, fn)
AddReadinessCheck(name, fn)     / AddReadinessCheckWithTimeout(name, timeout, fn)
AddLivenessCheck(name, fn)      / AddLivenessCheckWithTimeout(name, timeout, fn)
AddHealthCheckFor(kind HealthKind, name, fn) / ...WithTimeout(kind, name, timeout, fn)
RegisterHealthCheck(check health.IHealthCheck, opts...)
```

主动执行：`RunHealthChecks(kinds ...HealthKind)`、`RunStartupHealthChecks()`、
`RunReadinessChecks()`、`RunLivenessChecks()`。

`health` 包：`IHealthCheck{Check() (string, error); Timeout() time.Duration}`、
`ContextHealthCheck{CheckContext(ctx) error}`（**实现它超时才能取消，否则超时后泄漏 goroutine**）、
`Kind/KindProvider/WithKind/Execute/KindOf/NameOf`。类型别名 `HealthKind = health.Kind`，
常量 `HealthKindStartup/HealthKindReadiness/HealthKindLiveness`。

## HTTP 探针与快照

`StartupHandler()/ReadinessHandler()/LivenessHandler() http.Handler`、
通用 `HealthHandler(kinds ...HealthKind)`、`RuntimeJSONHandler() http.Handler`、
`WriteRuntimeJSON(w io.Writer) error`。仅接受 GET/HEAD；健康→200，不健康→503。
**每次请求实时并发执行对应类别的检查，无缓存**。

快照：`AppInfo() (ApplicationInfo,error)`、`ModuleStatus() ([]ModuleSnapshot,error)`、
`HealthSnapshot(kinds...) ([]HealthCheckSnapshot,error)`、`RuntimeSnapshot() (RuntimeStateSnapshot,error)`。

## 就绪门控

`MarkReady() error`、`MarkNotReady(reason string) error`、`IsReady() bool`。

## 生命周期事件

```go
SubscribeLifecycleEvents(handler LifecycleEventHandler) func()  // 返回取消函数
```

`LifecycleEventType`：`LifecycleEventAppStarting/Started/Stopping/Stopped/ModulePhaseCompleted/HealthCheckCompleted`。
`LifecycleEvent{Type, At, AppName, Module, Phase, HealthCheck, HealthKind, Duration, Error}`。
分发有 panic recover + 超时兜底，且保持 happens-before 顺序。

## 运行与关闭控制

`Wait() <-chan struct{}`、`WaitContext(ctx)`、`Run()/RunContext(ctx)`（监听 SIGINT/SIGTERM）、
`Shutdown()/ShutdownContext(ctx)`、`Exit(code int)`、`AddInitCallback(name, fn)`、`GetMachineID() string`。

**ShutdownTimeout 会派生带超时的 ctx 传给所有 StopContext 模块**，使关闭超时真正生效；
只实现无 ctx `Stop()` 且在内部阻塞的模块仍会拖住关闭。

## 日志

`Logger{Infof/Warnf/Debugf/Errorf}`、`LevelSetter`；`SetLogger(l)/SetLogLevel(Level)/GetLogger()`。
`Level/LevelDebug/LevelInfo/LevelWarn/LevelError`（= slog 级别）。per-app logger（`WithLogger`）优先于全局。

## 常见坑

- **不实现 StartContext/StopContext**：启动/关闭超时约束不到你的模块，阻塞会拖死生命周期。
- **健康检查只实现 Check() 不实现 CheckContext()**：超时后后台 goroutine 泄漏，探针高频请求会累积。
- **探针无缓存**：慢检查阻塞探针到 timeout，多副本高频 scrape 放大后端压力。
- **DI 全局注册表**：测试间用 `Clear[T]()` 清理，避免跨用例串扰。
- **模块依赖成环**：`Build` 期即报错（Kahn 拓扑检测），不会静默。
