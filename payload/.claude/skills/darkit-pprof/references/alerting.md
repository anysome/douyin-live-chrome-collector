# 告警与 Webhook

告警子系统按阈值检查运行时/系统指标,触发时通过 webhook 通知。配置可经 `POST /api/alerts/config` 热更新。

## 配置

```go
type AlertConfig struct {
	// 规则、阈值等...
	Webhook *WebhookConfig
}

type WebhookConfig struct {
	URL     string
	Method  string            // 默认 POST
	Headers map[string]string // 自定义头（如 Authorization）
	Body    string            // 模板字符串，支持 {{.Name}} {{.Value}} {{.Message}} 等变量
}
```

`GET /api/alerts/variables` 返回可用模板变量;`GET /api/alerts/config` 读当前配置;`POST /api/alerts/test` 立即发一条测试消息。

## SSRF 安全约定（重要）

webhook 会向配置的 URL 发起请求,method/headers/body 全部可控。**若告警配置端点未加鉴权,这是一个 SSRF 入口**:

- 本库已**禁止跟随重定向**（`CheckRedirect` 返回 `ErrUseLastResponse`）,阻断"外部 302 跳内网"绕过。
- 但**仍建议**:
  1. 给 `/api/alerts/config`、`/api/alerts/test` 加鉴权,或让 webhook 只能启动时配置、运行时只读。
  2. 校验 URL scheme（仅 https/http）,解析目标 IP 并屏蔽 loopback / link-local(`169.254.169.254` 云元数据) / 私网段(10/8、172.16/12、192.168/16)。
  3. webhook URL 里的 token 建议放 Header 而非 query,避免出现在错误信息里。

## 模板与注入

`Body` 模板用字符串替换渲染变量(非 `text/template` 执行,**无 RCE 风险**)。但若把值直接拼进 JSON body 且值含 `"`/换行,可能破坏 JSON 结构。**建议**:webhook body 用结构化拼装,或对注入值做 JSON 转义。

## 告警行为

- 检查由每 `StatsInterval` 一次的后台 ticker 驱动。
- 告警按类型有冷却间隔(`AlertInterval`,默认 1 分钟)去重,避免风暴。
- webhook 发送异步(不阻塞检查),带 10s 超时。
- `/api/alerts/stream` 是 SSE 流:订阅后先推当前活跃告警,之后推触发/恢复事件。
