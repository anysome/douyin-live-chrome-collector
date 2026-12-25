# Go Security 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。全部使用标准库或社区权威库，禁止自造加密。

## 1. 依赖漏洞 · govulncheck

```bash
# 安装（Go 1.18+）
go install golang.org/x/vuln/cmd/govulncheck@latest

# 扫描全项目，只报告可达的漏洞调用链
govulncheck ./...

# CI 门禁：非零退出即失败
govulncheck ./... || exit 1
```

`govulncheck` 基于调用图分析，只报告代码**实际可达**的漏洞，比裸对 CVE 库噪音小。定期复扫，升级或在 issue 留豁免记录。

## 2. 输入验证 · validator

```go
import "github.com/go-playground/validator/v10"

// 用 tag 声明白名单规则：必填、长度、格式、枚举
type CreateUserReq struct {
    Email string `validate:"required,email"`
    Name  string `validate:"required,min=2,max=32"`
    Role  string `validate:"required,oneof=admin user guest"` // 枚举白名单
    Age   int    `validate:"gte=0,lte=150"`
}

var validate = validator.New()

func parse(req *CreateUserReq) error {
    // 校验失败即拒绝，绝不放行未知输入
    if err := validate.Struct(req); err != nil {
        return fmt.Errorf("输入校验失败: %w", err)
    }
    return nil
}
```

## 3. SQL 注入 · 参数化查询

```go
// ❌ 字符串拼接：SQL 注入门户大开
q := fmt.Sprintf("SELECT * FROM users WHERE name = '%s'", name)
rows, _ := db.Query(q)

// ✅ 参数化占位符：驱动负责转义，输入永远是数据不是代码
rows, err := db.Query("SELECT * FROM users WHERE name = ?", name)

// ✅ 更进一步用 sqlc 生成类型安全的查询代码（详见 go-data-access）
// -- name: GetUserByName :one
// SELECT * FROM users WHERE name = $1;
```

表名/列名无法参数化，若必须动态拼接，用白名单校验字段名，绝不直接拼用户输入。

## 4. 密钥管理 · 不硬编码

```go
// ❌ 硬编码：密钥进 git 即永久泄露
const apiKey = "sk-1234567890abcdef"

// ✅ 从环境变量注入，缺失即快速失败
apiKey := os.Getenv("API_KEY")
if apiKey == "" {
    log.Fatal("API_KEY 未配置")
}

// ✅ 生产走 vault / KMS，配置文件用 AES 加密后存储（配合 crypto/aes）
// 详见 darkit-sysconf 的加密配置能力
```

`.env` 文件加进 `.gitignore`；CI 用 secret 注入；日志输出前对密钥做 `[REDACTED]` 脱敏。

## 5. 加密 · 密码哈希与随机数

```go
import (
    "crypto/rand"
    "crypto/subtle"
    "golang.org/x/crypto/bcrypt"
    "golang.org/x/crypto/argon2"
)

// ✅ bcrypt：自带盐，cost 控制算力（10~12 为宜）
hash, _ := bcrypt.GenerateFromPassword([]byte(pwd), bcrypt.DefaultCost)
err := bcrypt.CompareHashAndPassword(hash, []byte(input)) // nil 即匹配

// ✅ argon2id：抗 GPU 破解，参数 time/memory/threads 需按机器调优
key := argon2.IDKey([]byte(pwd), salt, 1, 64*1024, 4, 32)

// ✅ 安全随机数用 crypto/rand，绝不用 math/rand
token := make([]byte, 32)
rand.Read(token) // 生成不可预测的 token / salt
```

**禁忌**：MD5 / SHA1 / SHA256 裸哈希存密码——无盐、算力低，秒破。存密码只用 bcrypt / argon2 / scrypt。

## 6. 常见漏洞防护

### SSRF · 校验目标 URL

```go
import "net"

// ✅ 解析 URL 后校验 IP，拒绝私网/回环/元数据段
func safeURL(raw string) error {
    u, err := url.Parse(raw)
    if err != nil || (u.Scheme != "http" && u.Scheme != "https") {
        return errors.New("非法 URL")
    }
    ips, err := net.LookupIP(u.Hostname())
    if err != nil {
        return err
    }
    for _, ip := range ips {
        // 拦截私网、回环、链路本地（含 169.254 云元数据）
        if ip.IsPrivate() || ip.IsLoopback() || ip.IsLinkLocalUnicast() {
            return errors.New("目标指向内网，拒绝")
        }
    }
    return nil
}
```

### 路径穿越 · filepath 防护

```go
// ❌ 直接拼用户文件名：../../etc/passwd 逃逸
p := filepath.Join(baseDir, userInput)

// ✅ Clean 后校验仍在 baseDir 内
clean := filepath.Clean(filepath.Join(baseDir, userInput))
if !strings.HasPrefix(clean, filepath.Clean(baseDir)+string(os.PathSeparator)) {
    return errors.New("路径越界，拒绝")
}
```

### 时序攻击 · 常量时间比较

```go
// ❌ == 比较：命中前缀越长返回越慢，泄露信息
if userToken == secretToken { ... }

// ✅ 常量时间比较，与内容无关的固定耗时
if subtle.ConstantTimeCompare([]byte(userToken), []byte(secretToken)) == 1 {
    // 认证通过
}
```

`subtle.ConstantTimeCompare` 长度不等直接返回 0，比较 token / HMAC / 签名时必用。
