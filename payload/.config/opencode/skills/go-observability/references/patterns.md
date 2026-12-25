# Go Observability 代码与配置模式 · patterns

从 SKILL.md「设计拆分」下沉的完整代码/yaml 细节，覆盖三块：Tracing 策略、Logging（slog）、Profiling（pprof）。

## 1. Tracing 策略

```yaml
span 命名:
  - 描述操作，不是技术细节
  - 例如 "get_user" 不是 "http_get"
  - 统一命名约定，便于聚合
属性:
  - 必填：traceID、spanID、parentID
  - 业务：userID、tenantID、orderID
  - 技术：http.method、db.statement、rpc.service
传播:
  - HTTP: W3C Trace Context header
  - gRPC: metadata 自动传播
  - 内部: context.Context 显式传递
采样:
  - 正常流量: 1-10% 采样
  - 错误与慢请求: 100% 采样
  - head-based + tail-based 结合
```

## 2. 日志策略（Go 1.21+ 标准库 `log/slog`）

```go
logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
    Level: slog.LevelInfo,
}))
logger.Info("request handled", "path", r.URL.Path, "duration", duration)
```

```yaml
结构化:
  - JSON 输出，字段可查询
  - 固定字段：time、level、msg、traceID、spanID
  - 业务字段按需添加
级别:
  - error: 需要立即处理
  - warn: 可能问题，需关注
  - info: 正常但关键的事件
  - debug: 开发诊断信息
采样:
  - debug 级别默认关闭
  - 高频事件聚合或采样
  - 避免 log + metric 重复
```

## 3. Profiling 诊断（pprof）

```go
// 启用 pprof HTTP 端点
import _ "net/http/pprof"

// 采集 profile
go func() {
    for {
        time.Sleep(30 * time.Second)
        f, _ := os.Create("cpu.prof")
        pprof.StartCPUProfile(f)
        time.Sleep(10 * time.Second)
        pprof.StopCPUProfile()
        f.Close()
    }
}()

// 分析
// go tool pprof -http=:8080 cpu.prof
```

诊断优先级：

1. CPU profile：热点函数、调用栈
2. Heap profile：内存分配、泄漏
3. Goroutine：泄漏、死锁
4. Block/Mutex：锁竞争
