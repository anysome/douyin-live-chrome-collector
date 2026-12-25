---
name: darkit-zip
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that creates,
  reads, encrypts, or extracts ZIP archives with the zip module
  (cnb.cool/svn/zip) — a hardened drop-in replacement for archive/zip that adds
  WinZip AES-256 / AES-192 / AES-128 and legacy ZipCrypto encryption, LZMA and
  Zstandard compression, PBKDF2 key derivation, fs.FS support, and a safe
  Extract/ExtractTo helper with Zip Slip and zip-bomb protection. Trigger on:
  building or reading .zip files in Go, password-protecting/encrypting zip
  entries, decrypting an AES zip, choosing a compression method (Store/Deflate/
  LZMA/Zstandard), safely extracting an untrusted archive to disk, or migrating
  from archive/zip. Also use when someone mentions zip.NewWriter/NewReader,
  Encrypt, AES256Encryption, PBKDF2Iterations, Extract/ExtractTo, or "encrypted
  zip in Go". Emphasize preferring AES over ZipCrypto and using ExtractTo for
  untrusted archives.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-zip

`zip`（`cnb.cool/svn/zip`）是 `archive/zip` 的加固**drop-in 替换**：在标准库基础上加了
WinZip **AES-256/192/128** 与传统 **ZipCrypto** 加密、**LZMA/Zstandard** 压缩、PBKDF2 密钥派生、
`fs.FS` 支持，以及**安全解压** `Extract/ExtractTo`（内建 Zip Slip 与解压炸弹防护）。
API 与 `archive/zip` 基本一致，替换 import 即可用。

> 导入：`import zip "cnb.cool/svn/zip"`（Go 1.25+）。

## 写入

```go
f, _ := os.Create("out.zip")
defer f.Close()
w := zip.NewWriter(f)
defer w.Close()

// 普通文件（默认 Deflate）
fw, _ := w.Create("a.txt")
io.WriteString(fw, "hello")

// 指定压缩方法（Store/Deflate/LZMA/Zstandard）
fw, _ = w.CreateHeader(&zip.FileHeader{Name: "big.bin", Method: zip.Zstandard})
fw.Write(data)

// 从 fs.FS 批量加入
_ = w.AddFS(os.DirFS("./dir"))
```

`SetDeflateLevel(level)`、`SetComment(s)`、`Copy(f *File)`（免解压复制条目）、`CreateRaw` 亦可用。

## 加密（优先 AES）

```go
// 便捷：一步加密（AES-256）
ew, _ := w.Encrypt("secret.txt", "password", zip.AES256Encryption)
io.WriteString(ew, "top secret")

// 或经 FileHeader 精细控制
fh := &zip.FileHeader{Name: "doc.pdf", Method: zip.Deflate}
fh.SetPassword("password")
fh.SetEncryptionMethod(zip.AES256Encryption) // AES128/192/256Encryption
fh.PBKDF2Iterations = zip.DefaultPBKDF2Iterations // 默认 100000（OWASP 2023）
ew2, _ := w.CreateHeader(fh)
```

AES 采用 encrypt-then-MAC（HMAC-SHA1，WinZip AE-2），随机盐、PBKDF2 派生、恒时比较验证。
**ZipCrypto（`StandardEncryption`）是已知弱算法，仅为兼容旧归档，新数据一律用 AES。**

## 读取与解密

```go
rc, _ := zip.OpenReader("in.zip")
defer rc.Close()
for _, f := range rc.File {
    if f.IsEncrypted() {
        f.SetPassword("password") // 加密条目先设密码
    }
    r, _ := f.Open()
    io.Copy(dst, r)
    r.Close()
}

// 也支持 fs.FS：rc.Open("path/in/zip") / fs.WalkDir(rc, ...)
```

## 安全解压（本仓库特有，处理不可信归档首选）

手写解压极易踩 Zip Slip / 符号链接逃逸 / 解压炸弹。用内建的安全解压：

```go
opts := &zip.ExtractOptions{
    Password:      "password",     // 加密档必填
    MaxTotalBytes: 500 << 20,      // 解压总量上限，防炸弹（0=不限）
    MaxFiles:      10000,          // 文件数上限
    Overwrite:     false,          // 遇同名文件报错
}
n, err := zip.Extract("in.zip", "/safe/dest", opts) // 或 rc.ExtractTo(dest, opts)
```

安全保证：拒绝路径穿越（目标必须落在 dest 内）、**跳过符号链接与设备/管道等非普通文件**、
超限返回 `ErrExtractTooLarge`。返回写出的普通文件数。

## 压缩方法

```go
zip.Store      // 0  不压缩
zip.Deflate    // 8  默认
zip.LZMA       // 14 高压缩比
zip.Zstandard  // 93 高速高压缩比
```

LZMA/Zstd 由本库内置注册；如需自定义算法用 `RegisterCompressor`/`RegisterDecompressor`
（包级）或 `(*Writer).RegisterCompressor` / `(*Reader).RegisterDecompressor`（实例级）。

## 关键约束（先看）

- **优先 AES，弃用 ZipCrypto**：`StandardEncryption`（ZipCrypto）密码学上已破，仅兼容旧档。
- **Zip Slip 已内建防御**：条目名含 `..`/绝对路径/盘符会在 `OpenReader` 阶段返回
  `ErrInsecurePath`，整档拒绝；写入时同样校验。
- **不可信归档用 ExtractTo**：别手写 `filepath.Join(dest, f.Name)` + 解压，用 `Extract` 拿全套防护。
- **解压炸弹**：库本身不限制单条 `File.Open` 的解压量；`Extract` 用 `MaxTotalBytes` 兜底。
- **PBKDF2 迭代**：默认 100000；低于 `MinPBKDF2Iterations`(1000) 会报 `ErrWeakPBKDF2`。
- **加密条目读取前必须 `SetPassword`**，否则 `Open` 返回 `ErrPassword`。

## 进一步阅读

- `references/api.md` — Writer/Reader 完整方法、加密方法与 PBKDF2 常量、压缩方法、
  ExtractOptions 全字段、错误类型、ZipCrypto 直用 helper、与 archive/zip 的差异与常见坑。
