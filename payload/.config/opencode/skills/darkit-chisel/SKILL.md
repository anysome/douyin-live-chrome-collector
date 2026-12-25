---
name: darkit-chisel
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that uses the
  chisel module (cnb.cool/zishuo/chisel) — a zero-dependency library that embeds
  JSON configuration into an already-compiled Go binary via byte-level
  placeholder replacement. Trigger on: injecting per-customer/per-tenant config
  into a prebuilt binary without recompiling, building a "client factory" that
  stamps one template binary into many configured binaries, self-extracting
  config at runtime (chisel.Extract), signing/obfuscating/compressing an embedded
  config block (Ed25519 / AES-CTR / gzip), custom placeholders, streaming
  generation, or IoT/firmware/proxy-client delivery pipelines. Also use when
  someone mentions chisel, Generate/Extract, BINCFG placeholder, "inject config
  into compiled binary", or post-build binary patching. Prefer this skill over
  hand-rolling binary patching — the header/flag/signature framing is the point.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-chisel

`chisel`（`cnb.cool/zishuo/chisel`）把 JSON 配置**注入到已编译好的 Go 二进制**里，无需为每份配置重新编译。
做法是编译期在二进制里留一段固定的**占位符**（magic 前缀 + `0xFF` 填充，落在 `.rodata`），
发布期用字节等值替换写入「头部 + 签名 + 混淆(可选压缩)的配置块」。

典型场景：一个模板二进制 → 批量 stamp 成成千上万份带不同配置的客户端（IoT 固件、代理客户端、
多租户 agent）。零第三方依赖，仅用标准库。

> 要求 Go 1.23+。导入：`import chisel "cnb.cool/zishuo/chisel"`

## 两个角色

- **客户端（被注入方）**：编译进 chisel，运行时 `chisel.Extract[T](ctx)` 自解出配置。
  占位符由 chisel 包自动嵌入，**无需手写任何嵌入代码**。
- **生成端（发布方/工厂）**：`chisel.Generate(ctx, 模板二进制, 输出路径, 配置)`，
  读取已编译的客户端二进制、替换占位符、写出带配置的新二进制。

两端的配置结构体 `T` 必须一致（靠 JSON 序列化对齐）。

## 快速上手

**客户端**（编译成模板二进制）：

```go
type Config struct {
    Host   string `json:"host"`
    Port   int    `json:"port"`
    Secure bool   `json:"secure"`
}

func main() {
    cfg, err := chisel.Extract[Config](context.Background())
    if err != nil {
        log.Fatalf("提取配置失败: %v", err) // 未注入时返回 ErrNoConfig
    }
    log.Printf("host=%s port=%d", cfg.Host, cfg.Port)
}
```

**生成端**（把模板 stamp 成配置化二进制）：

```go
cfg := Config{Host: "api.example.com", Port: 443, Secure: true}
err := chisel.Generate(ctx, "client_template", "client_out", cfg)
// 默认启用 Ed25519 签名 + AES-CTR 混淆；未压缩
```

默认流水线：`JSON → (可选 gzip) → AES-CTR 混淆 → Ed25519 签名 → [Header|签名|数据|0xFF 填充]`。
提取端按相反顺序、先验签再反混淆再解压。

## ⚠️ 安全必读：默认密钥不提供任何安全性

`DefaultSigner` / `DefaultVerifier` / `DefaultObfuscator` 使用**硬编码在源码里的密钥**。
这意味着：用默认配置时，**任何人都能伪造签名、还原混淆内容**——签名退化为纯格式校验，
混淆退化为「防肉眼直读」而非保密。

生产环境**必须**换成自有密钥：

```go
pub, priv, _ := chisel.GenerateEd25519KeyPair()

// 生成端：用私钥签名
err := chisel.Generate(ctx, tmpl, out, cfg,
    chisel.WithSigner(chisel.NewEd25519Signer(priv)),
    chisel.WithObfuscator(chisel.NewAESCTRObfuscator(myObfKey)),
)

// 客户端：内嵌公钥验签（公钥可安全公开）
cfg, err := chisel.Extract[Config](ctx,
    chisel.WithVerifier(chisel.NewEd25519Verifier(pub)),
    chisel.WithDeobfuscator(chisel.NewAESCTRObfuscator(myObfKey)),
)
```

- **混淆 ≠ 加密**：AES-CTR 这里只做混淆，密钥同样内嵌于客户端，可被逆向提取。不要把它当机密保护手段。
- **签名的意义**：用**自有私钥**签名，客户端用**内嵌公钥**验签，可防止第三方伪造配置块——前提是私钥保密、不用默认密钥。

## 密钥管理

生成一次、持久化、分发。用 PEM 助手落盘与重载：

```go
pub, priv, _ := chisel.GenerateEd25519KeyPair()
privPEM, _ := chisel.MarshalEd25519PrivateKeyPEM(priv) // PKCS#8，妥善保管
pubPEM, _  := chisel.MarshalEd25519PublicKeyPEM(pub)   // PKIX，随客户端分发

priv2, _ := chisel.ParseEd25519PrivateKeyPEM(privPEM)
pub2, _  := chisel.ParseEd25519PublicKeyPEM(pubPEM)
```

与 openssl 互通；混淆密钥用 `chisel.GenerateObfuscationKey(n)` 生成随机字节。

## 可复用生成器 / 提取器

批量 stamp 时复用实例，避免重复构造：

```go
gen, _ := chisel.NewGenerator[Config](
    chisel.WithSigner(chisel.NewEd25519Signer(priv)),
    chisel.WithCompressor(chisel.NewGZipCompressor()), // 大配置可选压缩
    chisel.WithMaxSize(16*1024),                       // 不超过占位符长度
)
for _, c := range configs {
    _ = gen.Generate(ctx, tmpl, outFor(c), c)
}

ext, _ := chisel.NewExtractor[Config](
    chisel.WithVerifier(chisel.NewEd25519Verifier(pub)),
)
cfg, _ := ext.Extract(ctx)
```

生成端选项：`WithSigner` `WithObfuscator` `WithCompressor` `WithMaxSize`
`WithPlaceholder(String)`。提取端选项：`WithVerifier` `WithDeobfuscator` `WithDecompressor`。
**两端的签名/混淆/压缩配置必须匹配**，否则验签或解码失败。

## 流式与扫描提取

- `chisel.GenerateStream(ctx, r, w, cfg, opts...)`：从 Reader 读模板、写 Writer，适合管道。
- `chisel.ExtractFromReader[T](ctx, r, placeholderSize, opts...)`：扫描任意流，提取首个合法配置块；
  处理**不可信输入**时用它（解压已内建 64 MiB 上限防炸弹）。
- `chisel.ExtractFrom` / `ExtractFromBytes`：从给定占位符字符串/字节提取。

## 自定义占位符（多配置区）

同一二进制想放多段独立配置时，用不同 magic 的自定义占位符：

```go
ph, _ := chisel.GeneratePlaceholder("MYMARK\x00\x01", 8*1024) // marker 必须 8 字节
// 客户端需内嵌同样的 ph 字节；生成端 WithPlaceholder(ph)
```

默认占位符见 `chisel.Placeholder()` / `chisel.PlaceholderSize()`（默认 32KB）。
若模板中出现多个相同占位符，`Generate` 报 `ErrPlaceholderConflict`（避免歧义替换）。

## 进一步阅读

- `references/api.md` — 配置块二进制格式（Header/Flags/签名/校验和）、全部选项与错误语义、
  默认密钥的确切风险面、解压上限调优、生成/提取完整流程与常见坑。
