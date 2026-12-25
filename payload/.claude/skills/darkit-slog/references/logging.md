# 日志：构造、级别、输出

## 构造 logger

```go
slog.NewLogger(w io.Writer, noColor, addSource bool) *Logger  // 通用（text/带色）
slog.NewLogfmtLogger(w, opts) *Logger                         // logfmt
slog.NewGELFLogger(w, opts, gopts) *Logger                    // Graylog GELF
slog.NewLoggerWithConfig(w, config) *Logger                   // 自定义 Config（含 JSON 开关）
slog.New(handler) *SlogLogger                                 // 直接用自定义 Handler
slog.Default(modules...) *Logger                              // 全局默认（可挂模块）
```

> JSON 输出：用 `NewLoggerWithConfig` 传入启用 JSON 的 `Config`，或包级 `slog.EnableJSONLogger()` 切换全局默认 logger 为 JSON。（以 `go doc github.com/darkit/slog` 的实际导出为准。）

## 级别

`Trace < Debug < Info < Warn < Error < Fatal`。运行时动态切换（全局 levelVar，热路径无锁读，安全）：

```go
slog.SetLevelTrace() / SetLevelDebug() / SetLevelInfo() / SetLevelWarn() / SetLevelError() / SetLevelFatal()
slog.SetLevel(level)              // 传 Level 或字符串
l.SetLevel(level) *Logger         // 单实例级别
l.GetLevel() / l.Enabled(ctx, level)
```

## 记录方法（包级 + 实例，语义一致）

```go
slog.Info(msg, args...) / Debug / Warn / Error / Trace / Fatal
slog.Infof(format, args...) / Debugf / ...                 // printf 风格
slog.InfoContext(ctx, msg, args...) / InfofContext(...)    // 带 context
l.Info/Infof/InfoContext/...                               // 实例版同名
l.Log(ctx, level, msg, args...) / l.LogAttrs(ctx, level, msg, attrs...)
```

> `Fatal` 打完日志会退出进程，慎用。

## 结构化字段与分组

```go
slog.With(k, v, ...) *Logger        // 附加固定字段，返回新 logger
slog.WithGroup("http") *Logger      // 字段分组
slog.WithValue(key, val) *Logger
l.With(...).WithGroup(...).Info(...)
```

`With`/`WithGroup` 返回**新 logger**，不共享底层 attr slice（符合 slog 契约）；接住返回值再用。

## 多路输出与订阅

- text/JSON 可同时开启，经 `MultiHandler` 扇出。**多路共享同一 writer 时该 writer 必须自带并发安全**（`os.Stdout`、本库 `NewWriter` 安全；裸 `bytes.Buffer` 不安全）。
- 单个子 handler 的 panic 已被隔离（不会打崩整条日志链）。
- 支持日志订阅（subscription），可把日志事件投递到外部消费者；背压策略含 `block_with_timeout` 等（注意慢订阅者会回压同步日志调用）。

## 日志轮转（writer）

本库自带 `NewWriter`（`writer.go`）支持按大小/时间轮转、压缩旧文件、`SetMaxBackups/SetMaxAge/SetCompress`。作为 `io.Writer` 传给 logger 构造函数即可。

## 输出模块

`modules/` 下有 syslog、webhook、gelf、logfmt、net 等输出后端，按需接入。
