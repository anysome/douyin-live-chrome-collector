//go:build ignore

// basic 演示级别、结构化字段、分组、JSON logger、context 与 DLP 脱敏。
// 运行： go run basic.go
package main

import (
	"context"
	"os"

	"github.com/darkit/slog"
)

// User 带 dlp tag 的结构体，开启 DLP 后敏感字段自动打码
type User struct {
	Name        string `dlp:"chinese_name"`
	MobilePhone string `dlp:"mobile_phone"`
	BankCard    string `dlp:"bank_card"`
}

func main() {
	// 运行时动态调级（级别走原子 levelVar，安全）
	slog.SetLevelDebug()

	// 包级 API，走全局默认 logger
	slog.Info("service started", "port", 8080, "env", "prod")
	slog.Debugf("loaded %d routes", 42)

	// 结构化字段 + 分组，返回新 logger（接住再用）
	reqLog := slog.With("request_id", "abc123").WithGroup("http")
	reqLog.Warn("slow request", "path", "/api/orders", "ms", 320)

	// 带 context
	slog.InfoContext(context.Background(), "context log", "trace", "t-1")

	// 自建 logger 写到 stdout（NewLogger 返回 *Logger）
	j := slog.NewLogger(os.Stdout, false, true)
	j.Error("db error", "op", "insert", "err", "timeout")

	// 开启 DLP：结构体敏感字段自动脱敏
	slog.EnableDLPLogger()
	u := User{Name: "张三", MobilePhone: "13800138000", BankCard: "6222021234567890123"}
	slog.Info("user login", "user", u) // 手机号/卡号被打码，不落明文
}
