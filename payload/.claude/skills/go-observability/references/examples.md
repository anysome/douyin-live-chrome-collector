# Go Observability 示例

## 典型触发语句

"Go 怎么做 metrics"、"OpenTelemetry 怎么接入"、"pprof 怎么用"、"怎么定位性能瓶颈"

## 推荐输入格式

```
场景：HTTP 服务需要可观测性
需求：metrics + traces + structured logging
约束：不能引入太多依赖，控制成本
```

## 输出骨架

```go
// Metrics
import (
    "github.com/prometheus/client_golang/prometheus"
    "github.com/prometheus/client_golang/prometheus/promhttp"
)

var (
    httpRequestsTotal = prometheus.NewCounterVec(
        prometheus.CounterOpts{
            Name: "http_requests_total",
            Help: "Total number of HTTP requests",
        },
        []string{"method", "endpoint", "status"},
    )
    httpRequestDuration = prometheus.NewHistogramVec(
        prometheus.HistogramOpts{
            Name:    "http_request_duration_seconds",
            Help:    "HTTP request duration",
            Buckets: prometheus.DefBuckets,
        },
        []string{"method", "endpoint"},
    )
)

// Tracing with OpenTelemetry
import (
    "go.opentelemetry.io/otel"
    "go.opentelemetry.io/otel/trace"
)

func handleRequest(w http.ResponseWriter, r *http.Request) {
    tracer := otel.Tracer("http")
    ctx, span := tracer.Start(r.Context(), "handleRequest")
    defer span.End()

    span.SetAttributes(
        attribute.String("http.method", r.Method),
        attribute.String("http.path", r.URL.Path),
    )

    // ... 业务逻辑
}

// Structured Logging
import "log/slog"

logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
logger.Info("handled request",
    "method", r.Method,
    "path", r.URL.Path,
    "status", statusCode,
    "traceID", span.SpanContext().TraceID(),
)
```

## 常见误区

1. **高基数指标**：`http_requests_total{user_id="123"}` 基数爆炸
2. **日志与 trace 重复**：日志打印全部参数，trace 也记录
3. **无采样策略**：所有请求都 trace，存储爆炸
4. **pprof 未隔离**：生产环境开放 /debug/pprof，安全风险
5. **只采不查**：采集大量数据但没有查询和告警
