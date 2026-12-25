---
name: go-security
description: Go 安全编码模板。覆盖 govulncheck 依赖漏洞、输入验证、SQL 注入防护、密钥管理、加密(bcrypt/argon2)、常见漏洞(SSRF/路径穿越/时序攻击)。当用户提到 Go 安全编码、govulncheck、依赖漏洞、输入验证、SQL 注入、密钥管理、密码哈希、SSRF、时序攻击时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Security

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 安全编码基线 | Go 安全、安全编码、加密、密码哈希 | 站稳默认拒绝、输入不可信的编码底线 |
| 依赖审计 | govulncheck、依赖漏洞、SBOM、CVE | 扫出已知漏洞并给出升级路径 |
| 防注入越权 | SQL 注入、SSRF、路径穿越、时序攻击 | 参数化、校验、常量时间比较收口风险 |

## 核心原则

```yaml
默认拒绝:
  - 白名单优于黑名单，未知输入一律拒绝
输入不可信:
  - 所有外部输入（参数、header、文件名、URL）都要校验后再用
密钥不落码:
  - 密钥、token、口令绝不硬编码，走 env / vault / 加密配置
用标准 crypto:
  - 优先标准库 crypto，密码用 bcrypt/argon2，绝不自造算法
```

## Go 版本注意

- `govulncheck` 需 Go 1.18+，建议进 CI 作为门禁
- 优先标准库 `crypto/*`、`golang.org/x/crypto`，不引野生加密库
- `crypto/subtle` 做常量时间比较，`crypto/rand` 生成随机数（勿用 `math/rand`）

## 协同技能

- `defending-applications`：通用 AppSec 深度（XSS、反序列化、认证授权）
- `go-data-access`：SQL 注入防护、参数化查询、sqlc
- `go-http-service`：输入解析、SSRF、请求链路安全边界

## 标准 workflow

```text
1. govulncheck 扫依赖漏洞，定位可达调用链
2. 输入验证：白名单校验所有外部输入
3. 参数化查询：数据层绝不字符串拼接 SQL
4. 密钥外置：口令/密钥从 env / vault 注入，配置加密
5. 正确加密：密码 bcrypt/argon2，随机数 crypto/rand
6. 审常见漏洞：SSRF / 路径穿越 / 时序攻击逐项排查
```

## 设计拆分

问题清单如下，完整代码与正误对比见 [references/patterns.md](references/patterns.md)。

1. **依赖漏洞**：`govulncheck ./...` 扫已知 CVE，生成 SBOM 留证，定期复扫
2. **输入验证**：`go-playground/validator` 结构化校验，长度/格式/枚举白名单
3. **SQL 注入**：参数化占位符或 `sqlc`，**绝不**用 `fmt.Sprintf` 拼 SQL
4. **密钥管理**：不硬编码，`os.Getenv` / vault 注入，配置文件加密存储
5. **加密**：密码哈希 `bcrypt` / `argon2id`，**不用** MD5/SHA1 存密码；对称加密 `crypto/aes`
6. **常见漏洞**：SSRF 校验目标 URL（解析 + 私网段黑名单），路径穿越 `filepath.Clean` + 前缀校验，时序攻击 `subtle.ConstantTimeCompare`

## 检查清单

- [ ] govulncheck 已入 CI，漏洞有升级或豁免记录
- [ ] 所有外部输入经白名单校验后使用
- [ ] SQL 全部参数化，无字符串拼接
- [ ] 密钥/口令零硬编码，走 env / vault
- [ ] 密码用 bcrypt/argon2，随机数用 crypto/rand
- [ ] SSRF / 路径穿越 / 时序攻击已逐项防护

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| `fmt.Sprintf` 拼 SQL | SQL 注入 | 参数化占位符或 sqlc |
| MD5/SHA1 存密码 | 彩虹表撞库 | bcrypt / argon2id |
| 密钥硬编码进源码 | 泄露即失守 | env / vault + 配置加密 |
| `==` 比 token | 时序旁路泄露 | subtle.ConstantTimeCompare |
| 直接拿用户 URL 请求 | SSRF 打内网 | 解析校验 + 私网段黑名单 |
| `math/rand` 生成 token | 可预测被爆破 | crypto/rand |

## 输出模板

```text
【依赖】govulncheck 结果 + 待升级 CVE
【输入】校验规则（长度/格式/枚举白名单）
【SQL】参数化写法（禁拼接）
【密钥】注入来源（env / vault）+ 配置加密
【加密】密码哈希算法 + 随机数来源
【漏洞】SSRF / 路径穿越 / 时序攻击防护点
```
