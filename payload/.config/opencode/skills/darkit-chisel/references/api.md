# chisel API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [配置块二进制格式](#配置块二进制格式)
2. [生成流程](#生成流程)
3. [提取流程](#提取流程)
4. [顶层入口与可复用类型](#顶层入口与可复用类型)
5. [选项清单](#选项清单)
6. [crypto / 压缩组件](#crypto--压缩组件)
7. [默认密钥的风险面](#默认密钥的风险面)
8. [错误类型](#错误类型)
9. [常见坑](#常见坑)

## 配置块二进制格式

替换进占位符的块结构：

```
[ Header 20B ][ dataBlock (Length 字节) ][ 0xFF 填充至 maxSize ]
```

Header（大端序，`HeaderSize = 20`）：

| 字段 | 大小 | 说明 |
| :--- | :--- | :--- |
| Magic | 8B | `"BINCFG\x00\x02"`（`MagicSize=8`） |
| Length | 4B | dataBlock 字节数（不含填充） |
| Checksum | 4B | dataBlock 的 CRC32(IEEE) |
| Flags | 4B | 位标志，见下 |

dataBlock = `[签名 64B?][ payload ]`，payload 是（可选压缩后）经混淆的数据。

**Flags 位布局**：

| 位 | 常量 | 算法字段 |
| :--- | :--- | :--- |
| bit 2 | `FlagCompressed` | bits 3-4 = CompressionAlgo（1=GZip） |
| bit 5 | `FlagObfuscated` | bits 6-7 = ObfuscationAlgo（1=AES-CTR） |
| bit 8 | `FlagSigned` | bits 9-10 = SignatureAlgo（1=Ed25519） |

`Flags` 提供 `IsCompressed/IsObfuscated/IsSigned` 与 `CompressionAlgo/ObfuscationAlgo/SignatureAlgo`。

## 生成流程

`buildBlock`：`json.Marshal(config)` →（若配置压缩器）gzip →（混淆器）AES-CTR →
（签名器）Ed25519 签名，得 `dataBlock = 签名 + 混淆数据`。校验 `len(dataBlock) <= maxSize-HeaderSize`，
写 Header（Length/Checksum/Flags/Magic），拼成块并用 `0xFF` 填充到 `maxSize`。

`replacePlaceholder`：在模板中定位占位符；若出现**第二个**相同占位符 → `ErrPlaceholderConflict`；
块长超占位符 → `ErrConfigTooLarge`；否则原地覆盖。输出用原子写（临时文件 + rename）。

签名对象是**混淆后的数据**（sign-over-ciphertext，安全序）。

## 提取流程

`parseConfigBlock`：
1. 全 `0xFF` 尾部 → 判定未替换，返回 `ErrNoConfig`。
2. 校验 Magic → `ErrInvalidMagic`；长度不足 → `ErrInvalidFormat`。
3. 解析 Header，按 Flags 校验算法可用性（未配置对应组件报错）。
4. 无符号比较 `header.Length` 边界，切出 dataBlock；CRC32 校验 → `ErrChecksumMismatch`。
5. 若签名：验签 payload（先验签）；若混淆：反混淆；若压缩：解压（默认 64 MiB 上限）。
6. `json.Unmarshal` 到 `T`。

`extractFromData`（供 `ExtractFromReader`）：在流中逐个定位 Magic，对
`[idx : idx+placeholderSize]` 窗口尝试解析，返回首个成功块；命中 `ErrNoConfig` 立即返回。

## 顶层入口与可复用类型

一次性入口（内部各自 new 实例）：
- 生成：`Generate[T](ctx, template, output, cfg, opts...)`、`GenerateStream[T](ctx, r, w, cfg, opts...)`
- 提取：`Extract[T](ctx, opts...)`、`ExtractFrom[T]`、`ExtractFromBytes[T]`、`ExtractFromReader[T]`

可复用类型（批量 stamp 建议用）：
- `NewGenerator[T](opts...) (*Generator[T], error)` / `MustNewGenerator[T]`
  → `(*Generator[T]).Generate(ctx, template, output, cfg)` / `.GenerateStream(...)`
- `NewExtractor[T](opts...) (*Extractor[T], error)` / `MustNewExtractor[T]`
  → `(*Extractor[T]).Extract(ctx)` / `.ExtractFrom` / `.ExtractFromBytes` / `.ExtractFromReader`

占位符工具：`Placeholder() string`、`PlaceholderSize() int`、
`GeneratePlaceholder(marker string, size int) ([]byte, error)`（marker 必须 8 字节）。

## 选项清单

生成端（`GeneratorOption`）：

| 选项 | 说明 |
| :--- | :--- |
| `WithSigner(Signer)` | 签名器；nil 会构造失败 |
| `WithObfuscator(Obfuscator)` | 混淆器；nil 会构造失败 |
| `WithCompressor(Compressor)` | 压缩器；不设则不压缩 |
| `WithMaxSize(int)` | 配置块上限，必须 >0 且 ≤ 占位符长度 |
| `WithPlaceholder([]byte)` / `WithPlaceholderString(string)` | 自定义占位符 |

提取端（`ExtractorOption`）：`WithVerifier(Verifier)`、`WithDeobfuscator(Obfuscator)`、
`WithDecompressor(Compressor)`。默认提取器：`DefaultVerifier` + `DefaultObfuscator` + `NewGZipCompressor()`。

## crypto / 压缩组件

- 签名：`NewEd25519Signer(priv)` / `NewEd25519Verifier(pub)`；`DefaultSigner/DefaultVerifier`（默认密钥，勿用于生产）。
- 混淆：`NewAESCTRObfuscator(key)`（key 经 SHA-256 派生 32B；输出 `[16B IV][密文]`）；`DefaultObfuscator`。
- 压缩：`NewGZipCompressor()`（默认 64 MiB 解压上限）、`NewGZipCompressorWithLimit(max)`（≤0 不限制）。
- 密钥：`GenerateEd25519KeyPair()`、`GenerateObfuscationKey(size)`，
  PEM 编解码 `Marshal/ParseEd25519PrivateKeyPEM`（PKCS#8）、`Marshal/ParseEd25519PublicKeyPEM`（PKIX）。

接口：`Signer{Sign}`、`Verifier{Verify}`、`Obfuscator{Obfuscate,Deobfuscate}`、`Compressor{Compress,Decompress}`——
可自定义实现替换默认算法（两端需一致）。

## 默认密钥的风险面

`DefaultSigner/DefaultVerifier` 用源码中硬编码的 Ed25519 私钥/公钥；`DefaultObfuscator` 用硬编码 AES 密钥。
后果：

- 任何拿到 chisel 源码的人都能用同一私钥**伪造合法签名的配置块**——默认签名≈格式校验，不防篡改冒充。
- 默认混淆密钥公开，混淆内容可被**任意还原**。
- 即便换成自有密钥，AES-CTR 密钥仍内嵌在客户端二进制中，可被逆向——**混淆不等于保密**，
  真正机密不应仅靠它保护。

生产建议：`WithSigner` 用自有私钥、`WithVerifier` 内嵌自有公钥；把私钥留在发布侧、绝不进客户端。

## 错误类型

`ErrNoConfig`（未注入）、`ErrInvalidMagic` / `ErrInvalidHeader` / `ErrInvalidFormat`、
`ErrChecksumMismatch`、`ErrInvalidSignature` / `ErrSignatureMismatch`、`ErrInvalidCiphertext`、
`ErrUnsupported{Compression,Obfuscation,Signature}`、`Err{Compression,Obfuscation,Signature}NotConfigured`、
`ErrConfigTooLarge`、`ErrPlaceholderNotFound` / `ErrPlaceholderConflict`、
`ErrInvalidPlaceholderSize` / `ErrInvalidMarkerSize` / `ErrInvalidKeySize`、
`ErrDecompressedTooLarge`（解压超限）、`ErrInvalidKey`（PEM/密钥非法）。
包装错误 `*Error{Op, Err}` 支持 `errors.Is/Unwrap`。

## 常见坑

- **两端配置不一致**：生成用签名/混淆/压缩，提取端必须配对应的验证/反混淆/解压，否则失败。
- **依赖默认密钥**：等于没有安全性，见上。
- **maxSize 超占位符**：`NewGenerator` 直接报 `ErrConfigTooLarge`；配置太大也会超限。
- **模板里多个占位符**：`Generate` 报 `ErrPlaceholderConflict`（自定义 marker 时尤需注意唯一性）。
- **客户端未内嵌自定义占位符**：用 `WithPlaceholder` 时客户端二进制必须包含同样的字节，否则找不到。
- **把 chisel 当加密**：它是配置注入 + 混淆 + 完整性/来源校验，不是机密加密方案。
