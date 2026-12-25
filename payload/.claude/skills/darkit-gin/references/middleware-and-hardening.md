# 中间件与治理

`middleware/` 提供一批可组合的请求治理中间件。本文给出目录、加载顺序与安全配置建议。

## 中间件目录

| 中间件 | 作用 | 关键点 |
| --- | --- | --- |
| `Recovery()` | panic 恢复 | 只 `AbortWithStatus(500)`，堆栈仅进 stderr，不泄漏客户端 |
| `Logger()` | 访问日志 | 在 `c.Next()` 之后（非 defer）记录，故须放在 Recovery **外层**才能记录到 panic 请求的最终状态码 |
| `requestIDMiddleware()` | 注入/透传 request id | 建议对客户端传入的 `X-Request-ID` 做格式白名单校验 |
| `CORS(config)` | 跨域 | 已正确处理：`*` + `AllowCredentials` 组合下**不回写** ACAO；带凭证须配显式 allowlist（精确匹配 + Vary: Origin） |
| `RateLimit(config)` | 限流 | 滑动窗口，`allow()` 全程持锁 check-then-act，无并发绕过；key 用 `ClientIP()`，生产须 `SetTrustedProxies` |
| `Idempotent(...)` | 幂等 | 基于 SetNX 原子占位；建议仅缓存 2xx 响应并恢复关键响应头 |
| `Secure(...)` | 安全响应头 | 建议补 CSP/Referrer-Policy/Permissions-Policy |
| `Signature(...)` | 请求签名校验 | 见 `auth-and-security.md` |

## 加载顺序（重要）

`gin.Default()` 的顺序为：**requestID → Logger → Recovery**（Recovery 最内层）。

原因：`Logger()` 在 `c.Next()` 之后非 defer 记录，若 Recovery 在 Logger 外层，handler panic 会先跳过 Logger 记录再被外层 Recovery 兜住，导致该请求在访问日志中缺失。Recovery 放最内层先 recover，控制流正常返回后 Logger 仍能记录到最终 500。

自定义中间件栈时遵循同样原则：
- 需要最先拿到的（如 request id）放最外层
- 日志放在 Recovery 外层，Recovery 尽量贴近业务 handler
- 认证放在限流之后（先挡流量再验身份，按需调整）

## 混用标准 http 中间件

```go
e.Use(EnhancedMiddleware())        // 只接增强 HandlerFunc
e.UseAny(stdHTTPMiddleware)         // 混用 gin.HandlerFunc / 标准 http middleware 用 UseAny
```

## 安全配置建议清单

- CORS：带凭证场景禁用 `*`，配精确 origin allowlist。
- 限流：生产环境 `SetTrustedProxies(真实反代 CIDR)`，否则可被伪造 `X-Forwarded-For` 击穿。
- 安全头：补 `Content-Security-Policy`（默认 `default-src 'self'` 起步）、`Referrer-Policy`、`Permissions-Policy`。
- 幂等：只缓存成功响应，避免瞬时 5xx 被缓存整个 TTL。
- 所有中间件与静态挂载/NoRoute/RegexRouter 的注册都必须在 `Run`/`ServeHTTP` 之前完成。
