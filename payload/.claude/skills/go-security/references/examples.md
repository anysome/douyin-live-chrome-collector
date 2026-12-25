# Go Security 示例与参考

## 典型触发语句

- “帮吾用 govulncheck 扫一下这个 Go 项目的依赖漏洞。”
- “这段 Go 代码拼 SQL 有没有注入风险？帮吾改成参数化。”
- “Go 里密码该怎么存？我现在用的 MD5 是不是不安全？”
- “帮吾看看这个接口有没有 SSRF，用户传的 URL 直接就去请求了。”
- “比较 token 用 == 会不会有时序攻击问题？”
- “这些密钥硬编码在代码里，帮吾挪到 env 并做配置加密。”

## 推荐输入信息

开始执行前，最好提供：

- 安全场景：新功能编码基线 / 存量代码审计 / 依赖升级
- 合规要求：是否需要 SBOM、CVE 豁免记录、密钥轮转策略
- 数据层：用什么 DB / driver，是否已用 sqlc
- 密钥现状：硬编码 / env / vault，配置是否加密
- 加密需求：密码存储、对称加密、签名验签哪一类
- 外部输入面：URL 转发、文件上传下载、动态查询字段

## 示例输出骨架

```markdown
【依赖】
- govulncheck ./... → 发现 GO-2024-XXXX（可达）
- 升级 golang.org/x/net 至 vX.Y.Z

【输入】
- Email: required,email
- Role: oneof=admin user guest（枚举白名单）

【SQL】
- db.Query("... WHERE id = ?", id) — 参数化，禁 Sprintf 拼接

【密钥】
- os.Getenv("API_KEY")，缺失快速失败
- 配置文件 AES 加密，.env 入 .gitignore

【加密】
- 密码：bcrypt.GenerateFromPassword（cost=12）
- 随机数：crypto/rand（非 math/rand）

【漏洞】
- SSRF：URL 解析 + 私网段黑名单
- 路径穿越：filepath.Clean + baseDir 前缀校验
- 时序攻击：subtle.ConstantTimeCompare 比对 token
```

## 常见误区

- **SQL 拼接**：`fmt.Sprintf("... = '%s'", x)` 拼 SQL，注入门户大开，必须参数化
- **MD5 存密码**：MD5 / SHA1 裸哈希无盐、算力低，秒破，只用 bcrypt / argon2
- **硬编码密钥**：密钥进 git 即永久泄露（历史记录也在），走 env / vault + 配置加密
- **`==` 比 token**：字符串比较随命中长度提前返回，泄露时序信息，用 `subtle.ConstantTimeCompare`
- **`math/rand` 生 token**：可预测、可爆破，安全随机数只用 `crypto/rand`
- **裸转发用户 URL**：不校验就请求，SSRF 直打内网与云元数据（169.254.169.254），必须解析 + 私网段黑名单
- **只对 CVE 库不用 govulncheck**：裸比 CVE 噪音大，`govulncheck` 按调用图只报可达漏洞，更精准
