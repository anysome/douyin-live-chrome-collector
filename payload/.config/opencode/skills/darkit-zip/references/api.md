# zip API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。与 archive/zip 基本一致，此处侧重扩展点。

## 目录

1. [写入](#写入)
2. [读取](#读取)
3. [加密](#加密)
4. [压缩方法](#压缩方法)
5. [安全解压](#安全解压)
6. [错误类型](#错误类型)
7. [与 archive/zip 的差异](#与-archivezip-的差异)

## 写入

- `NewWriter(w io.Writer) *Writer`
- `(*Writer).Create(name string) (io.Writer, error)`：默认 Deflate。
- `(*Writer).CreateHeader(fh *FileHeader) (io.Writer, error)`：`fh.Method` 指定压缩方法。
- `(*Writer).Encrypt(name, password string, enc EncryptionMethod) (io.Writer, error)`：一步加密。
- `(*Writer).CreateRaw(fh *FileHeader) (io.Writer, error)`：写入已压缩数据。
- `(*Writer).Copy(f *File) error`：从另一归档免解压复制条目。
- `(*Writer).AddFS(fsys fs.FS) error`：批量加入文件系统。
- `(*Writer).SetDeflateLevel(level int)`、`SetComment(s)`、`SetOffset(n)`、`Flush()`、`Close()`。
- `(*Writer).RegisterCompressor(method uint16, comp Compressor)`（实例级）。

`FileHeader` 关键字段：`Name`、`Method uint16`、`Modified time.Time`、`PBKDF2Iterations int`；
方法：`SetMode/SetModTime/SetPassword/SetEncryptionMethod`、`IsEncrypted()`、`Mode()`、`FileInfo()`。

## 读取

- `NewReader(r io.ReaderAt, size int64) (*Reader, error)`
- `OpenReader(name string) (*ReadCloser, error)`（`ReadCloser` 内嵌 `Reader`，`Close()` 关闭底层文件）。
- `(*Reader).File []*File`、`(*Reader).RegisterDecompressor(method, dcomp)`。
- `(*File).Open() (io.ReadCloser, error)`、`(*File).OpenRaw() (io.Reader, error)`。
- 加密条目：先 `(*File).SetPassword(pw)` 再 `Open()`；否则返回 `ErrPassword`。
- `fs.FS`：`(*Reader).Open(name)` / `fs.WalkDir(r, ".", ...)`；路径经 `fs.ValidPath` + `validZipName` 校验。

## 加密

方法常量 `EncryptionMethod`：
`StandardEncryption`（ZipCrypto，弱，仅兼容）、`AES128Encryption`、`AES192Encryption`、`AES256Encryption`。

PBKDF2 常量：`DefaultPBKDF2Iterations`(100000)、`MinPBKDF2Iterations`(1000)、`LegacyPBKDF2Iterations`(1000)。
`FileHeader.PBKDF2Iterations` 设置迭代数；写入时低于 Min 报 `ErrWeakPBKDF2`，超 uint32 报 `ErrInvalidPBKDF2`。

AES 实现：WinZip AE-2，encrypt-then-MAC（HMAC-SHA1 截断 10 字节，`subtle.ConstantTimeCompare`），
每次加密随机盐，PBKDF2-SHA1 派生 enc/auth/pwv 三段密钥。密码校验 2 字节亦为恒时比较。

ZipCrypto 直用 helper：`NewZipCrypto`、`ZipCryptoEncryptor`、`ZipCryptoDecryptor`（仅兼容场景）。

## 压缩方法

`Store`(0) / `Deflate`(8) / `LZMA`(14) / `Zstandard`(93)。LZMA、Zstandard 由本库 init 注册，
开箱即用；`RegisterCompressor`/`RegisterDecompressor`（包级）可注册自定义方法。

## 安全解压

```go
type ExtractOptions struct {
    Password      string      // 加密档解密密码
    MaxTotalBytes int64       // 解压总字节上限，<=0 不限（防炸弹）
    MaxFiles      int         // 普通文件数上限，<=0 不限
    Overwrite     bool        // 是否覆盖已存在文件
    DirPerm       os.FileMode // 目录权限，0 时用 0o755
}

func (r *Reader) ExtractTo(destDir string, opts *ExtractOptions) (int, error)
func Extract(src, destDir string, opts *ExtractOptions) (int, error)
```

- 只解压普通文件与目录；**符号链接/设备/管道等一律跳过**（防符号链接逃逸）。
- 目标路径必须落在 destDir 内，否则 `ErrInsecurePath`。
- 超总量/文件数上限返回 `ErrExtractTooLarge`。
- opts 为 nil 时用安全默认（不限大小、不覆盖、跳过非普通文件）。

## 错误类型

`ErrInsecurePath`（路径穿越）、`ErrExtractTooLarge`（超解压上限）、
`ErrDecryption` / `ErrPassword` / `ErrAuthentication` / `ErrEncryption`、
`ErrWeakPBKDF2` / `ErrInvalidPBKDF2`。用 `errors.Is` 判定。

## 与 archive/zip 的差异

- 新增加密（AES/ZipCrypto）、LZMA/Zstandard、PBKDF2、`Extract/ExtractTo`。
- `validZipName` 在读取中央目录时强制，含 `..`/绝对路径/盘符/反斜杠的归档整体拒绝
  （`ErrInsecurePath`）——比标准库更严格，避免 Zip Slip。
- 其余 Reader/Writer/FileHeader 语义与 archive/zip 保持兼容，可直接替换 import。
