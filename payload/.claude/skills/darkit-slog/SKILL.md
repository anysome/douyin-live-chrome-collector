---
name: darkit-slog
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/slog` — a Go structured logging library on top of log/slog with colored text/JSON/logfmt/GELF handlers, dynamic runtime levels (Trace..Fatal), context propagation, printf-style helpers, multi-writer fan-out, log subscriptions, size/age log rotation (writer), progress/countdown dynamic rendering, and a built-in DLP (data-masking) subsystem for sensitive fields (phone/id-card/bank-card/password/token). Triggers on: setting up Go logging, `slog.New`/`NewLogger`/`NewLoggerWithJSON`/`NewLogfmtLogger`, package-level `slog.Info/Debug/Error/Warn`(+f/Context), `With`/`WithGroup`/`WithValue`, `SetLevel*`, log rotation writer, `EnableDLPLogger`/`dlp` masking, subscriptions, or module handlers (syslog/webhook/gelf). Use it even when the user just says 'structured logging in Go with levels and JSON', 'mask sensitive data in logs', 'rotating log file', or names the module without spelling out the API."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-slog

本 Skill 是 `github.com/darkit/slog` 的 **接入入口法阵**，不是全文 API 手册：

- 先帮你判断任务落在哪条能力链
- 只加载当前任务最小必要的 `references/` 文档
- 直接给可复制的上手模板（`assets/examples/`）
- 提前挡掉几个真实存在、极易踩的坑（并发热切换、DLP 脱敏覆盖面、多 writer 并发）

模块定位：基于 `log/slog` 的 **Go 结构化日志库**。彩色 text / JSON / logfmt / GELF 输出、运行时动态级别（Trace..Fatal）、context 传播、printf 风格、多路输出扇出、日志订阅、按大小/时间轮转、进度条动态渲染，以及内置 **DLP 敏感信息脱敏**子系统。

## 何时触发

任务涉及以下任一场景即使用：

- 基于 `github.com/darkit/slog` 配置 Go 日志
- 包级 `slog.Info/Debug/Warn/Error`（+`f`/`Context` 变体）、`With/WithGroup/WithValue`
- 构造 logger：`NewLogger/NewLogfmtLogger/NewGELFLogger/NewLoggerWithConfig/New`，或包级 `EnableJSONLogger/EnableTextLogger` 切全局
- 动态级别：`SetLevel/SetLevelDebug/...`，`Trace/Fatal`
- 日志轮转 writer（按大小/时间/压缩）
- DLP 脱敏：`EnableDLPLogger`，`dlp` 子包，敏感字段打码
- 订阅日志、多 writer 扇出、进度条/倒计时动态渲染
- 输出模块：syslog / webhook / gelf / logfmt / net
- 为该模块写示例、文档、测试

## 默认工作方式

1. 先从调用方视角理解任务；2. 优先读 `references/` 里最贴近任务的一个文件；3. 优先复用 `assets/examples/`；4. 核对真实行为时再搜 live code。

## 最小心智模型

```
slog.Info/Error/...(msg, k, v, ...)     // 包级，走全局默认 logger
l := slog.NewLogger(w, noColor, addSource) // 或 NewLogfmtLogger / NewGELFLogger；JSON 用 EnableJSONLogger()
l.Info(...) / l.With(k,v).Error(...) / l.WithGroup("g").Debug(...)
slog.SetLevelDebug()                      // 运行时动态调级（全局 levelVar，热路径无锁读）
slog.EnableDLPLogger()                    // 打开敏感信息脱敏
```

- 级别：`Trace < Debug < Info < Warn < Error < Fatal`，运行时可 `SetLevel*` 动态切换。
- 输出：text（带色）/ JSON / logfmt / GELF，可多路并存（`MultiHandler`）。
- DLP：开启后按内置规则/结构体 tag 对手机号/身份证/银行卡/密码/token 等脱敏。

## 30 秒上手

```go
package main

import (
	"os"
	"github.com/darkit/slog"
)

func main() {
	slog.SetLevelDebug()
	slog.Info("service started", "port", 8080, "env", "prod")

	// 自建 logger（JSON 用 slog.EnableJSONLogger() 切全局）
	l := slog.NewLogger(os.Stdout, false, true)
	l.With("request_id", "abc123").Warn("slow query", "ms", 320)
}
```

完整可运行版本见 `assets/examples/basic.go`。

## 能力路由：先读哪个 reference

| 任务 | 读这个 |
|---|---|
| logger 构造、级别、context、With/Group、printf、多输出、轮转 writer | `references/logging.md` |
| DLP 敏感信息脱敏：开关、内置规则、结构体 tag、覆盖面 | `references/dlp.md` |

## 五个最容易踩的坑（务必先看）

1. **运行时热切换配置有并发敏感面**：`ResetGlobalLogger`/`Manager().Configure` 会热替换全局 logger 的输出/级别。虽然日常够用，但在**高并发打日志的同时热切换**属已知的并发敏感操作——尽量在启动期完成配置；运行时只用 `SetLevel*`（级别走独立的原子 levelVar，安全）。

2. **DLP 覆盖面有边界**：`slog.EnableDLPLogger()` 开启脱敏后，自由文本走内置规则、结构体走 `dlp` tag。但 `DesensitizeStruct`/`ProcessSensitiveData` 主要处理**顶层 string 字段**，嵌套 struct、`*string`、`[]string`、数值字段可能不被覆盖——敏感数据别用 `*string`/数值承载，或用 `DesensitizeStructAdvanced`/自定义 strategy。

3. **多路输出共享 writer 需自带并发安全**：text+JSON 同开且指向同一个自定义 writer 时，两条路径由各自的锁保护。用 `os.Stdout` 或本库 `NewWriter` 安全；用裸 `bytes.Buffer` 等无锁 writer 会交错/竞态。

4. **`Fatal` 会退出进程**：`slog.Fatal`/`l.Fatal` 打完日志后触发退出，别在需要继续执行的路径用。

5. **`With`/`WithGroup` 返回新 logger**：链式返回不共享底层 attr slice，符合 slog 契约；把返回值接住再用，别丢弃。

## 核对真实行为

```bash
grep -rn 'func New\|func (l \*Logger)' logger.go log.go   # 构造与方法
grep -rn 'func Enable\|func Set' log.go                   # 全局开关与级别
```

源码即真理源，示例/文档漂移时以 live code 为准。
