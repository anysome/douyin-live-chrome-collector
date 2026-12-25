# 认证与安全

本框架内建一套认证体系（`auth/`）与签名/安全中间件（`middleware/`），已过一轮安全加固。本文给出接入要点与安全边界。

## 登录与鉴权（Context 层）

```go
// 登录：写入 token，loginID 通常是用户 ID
c.Login(loginID)

// 校验
if !c.IsLogin() {
	c.Problem(401, "未登录")
	return
}

// 权限 / 角色
if !c.CheckPermission("order:read") {
	c.Problem(403, "无权限")
	return
}
```

- 权限判定 **fail-closed**：`GetPermissions`/`GetRoles` 出错时 `HasPermission`/`HasRole` 返回 false。
- 全通配 `*` / `*:*` 是显式的超管语义（`matchPermission`），非误配。
- **loginID 建议做字符白名单**（禁止 `*` `:` 等）：部分实现按 `loginID` 拼 glob/key，含元字符可能造成过度匹配或 key 命名空间穿越。

## Token / Session 存储

- token/nonce/apikey/refresh/oauth2/temp 全程 `crypto/rand`，无 `math/rand`。
- 内存 storage 的 SetNX 在同一把锁内 check-and-set；Redis 走服务端 `SET NX`，nonce/幂等/临时 token 基于此收紧 TOCTOU。
- 内存 session/token 存储建议配合后台过期回收；惰性删除路径注意「续期与异步删除」的竞态（读到过期即异步 delete，需条件删除避免误删刚写入的新值）。

## JWT

- 只认 `*SigningMethodHMAC`，**阻断 alg 混淆**（拒 `alg=none` 与 RS256 冒充）。
- `getJWTSecret` 禁止回退弱默认密钥。
- 使用时确保密钥来自安全配置，不要硬编码。

## OAuth2

- `redirect_uri` 精确匹配（`slices.Contains`），无开放重定向。
- 授权码经 operation lock + Used 一次性消费；server 侧 refresh token 轮换删旧。
- 建议增强项：授权码模式加 PKCE、默认关闭 implicit flow、检测授权码重用即吊销令牌链。

## 签名中间件（`middleware/signature.go`）

- 签名串覆盖 timestamp + nonce + method + path + body + headers，用 `hmac.Equal` 常量时间比较。
- **接入注意**：若业务参数放在 query string，确认签名串是否纳入了规范化 query（排序后拼接）——把关键参数放 body 或纳入签名，避免 query 被篡改而签名仍有效。
- nonce TTL 应覆盖完整的时间戳接受窗口（含向前时钟容忍），避免重放空窗。

## 密码存储

- **不要**用框架里 `PasswordHash`/`MD5Hash`/`SHA1Hash`（单轮快哈希）存密码——GPU 可秒级暴破。
- 密码存储用 `golang.org/x/crypto/bcrypt`（或 scrypt/argon2id）。

## 部署安全清单

- 生产环境 `SetTrustedProxies(真实反代 CIDR)`：否则 `ClientIP()` 信任 `X-Forwarded-For`，IP 维度限流可被伪造头击穿。
- 安全响应头中间件建议补 `Content-Security-Policy`、`Referrer-Policy`、`Permissions-Policy`，并把废弃的 `X-XSS-Protection` 置 `0`。
- 封禁/权限等安全判定应 fail-closed；存储出错时按「拒绝」处理而非放行。
