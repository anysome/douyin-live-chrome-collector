---
name: darkit-s3vfs
description: Go library (cnb.cool/svn/s3vfs) that maps local filesystem trees to S3-compatible HTTP services. Use this skill whenever building an S3-compatible endpoint in Go, exposing a directory as an S3 bucket, implementing the Tree adapter interface, using the localfs store (Static/Namespace) or the rangefs virtual-file layer, wiring AWS SigV4 auth with hot-reload credentials, or working with S3 versioning / multipart uploads on this module. Also trigger when the user mentions s3vfs, gofakes3, "S3 协议模拟", "把目录当 S3 桶", virtual filesystem over HTTP Range, or presigned-URL auth against a self-hosted S3 shim — even if they don't name the module explicitly.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-s3vfs — S3-Compatible Filesystem Server (Go)

`cnb.cool/svn/s3vfs` 是一个独立 Go module（**go 1.25+**），把层级文件树映射为 Amazon S3 兼容的 HTTP 服务。它用稳定的 `Tree` 接口把后端存储与 S3 协议层解耦，内置 `localfs`（本地目录适配器）与 `rangefs`（基于 HTTP Range 的虚拟文件读取）两个子包。

**核心能力**：完整 S3 协议（ListBucket / Head / Get / Put / Delete / CopyObject / DeleteMulti）、bucket CRUD、S3 versioning（含 delete marker）、可持久化的 multipart upload、range 读、前缀 list 索引、AWS SigV4 鉴权（凭证可热重载）、零外部鉴权依赖。

## Import 路径

```go
import "cnb.cool/svn/s3vfs"          // 核心 Server、Tree 接口、Option、错误
import "cnb.cool/svn/s3vfs/localfs"  // 本地文件系统适配器
import "cnb.cool/svn/s3vfs/rangefs"  // 基于 HTTP Range 的虚拟文件句柄
```

## 快速上手

```go
package main

import (
	"log"
	"net/http"

	"cnb.cool/svn/s3vfs"
	"cnb.cool/svn/s3vfs/localfs"
)

func main() {
	store, err := localfs.Static(
		localfs.Dir("public", "./data/public"),
		localfs.Dir("backup", "./data/backup"),
	)
	if err != nil {
		log.Fatal(err)
	}

	server, err := s3vfs.New(store,
		s3vfs.WithCredentials("your-access-key", "your-secret-key"),
	)
	if err != nil {
		log.Fatal(err)
	}

	log.Fatal(http.ListenAndServe(":9000", server.Handler()))
}
```

## Server 构造与方法

```go
func New(tree Tree, opts ...Option) (*Server, error)
func MustNew(tree Tree, opts ...Option) *Server           // 启动期配置固定时用，出错即 panic
func NewHandler(tree Tree, opts ...Option) (http.Handler, error)

func (s *Server) Handler() http.Handler                    // 可挂载的 http.Handler
func (s *Server) ServeHTTP(w, r)                            // 直接作为 http.Handler
func (s *Server) ListenAndServe(addr string) error         // 内建 ReadHeaderTimeout
func (s *Server) Buckets(ctx) ([]Bucket, error)

// 运行时凭证管理（并发安全）
func (s *Server) SetCredential(accessKey, secretKey string) error
func (s *Server) DeleteCredential(accessKey string)
func (s *Server) ReplaceCredentials(all map[string]string) error
func (s *Server) Credential(accessKey string) (string, bool)
func (s *Server) Credentials() map[string]string
func (s *Server) CredentialStore() *CredentialStore
```

### Server Option

```go
s3vfs.WithCredentials(accessKey, secretKey string) Option   // 单组 AK/SK
s3vfs.WithCredentialMap(auth map[string]string) Option      // 多组 AK/SK
s3vfs.WithCredentialStore(store *CredentialStore) Option     // 注入外部凭证仓
s3vfs.WithLogger(logger *slog.Logger) Option
s3vfs.WithIntegrityCheck(enabled bool) Option               // Content-MD5 校验（默认开）
s3vfs.WithRequestIDGenerator(fn func() uint64) Option
```

> **鉴权语义**：不传任何凭证 Option = 匿名模式（所有请求放行，无需签名）。生产环境务必显式配置凭证。注意：运行时把凭证 `Delete`/`Replace` 到 0 组会**静默退回匿名放行**，需谨慎。

## Tree 接口（核心抽象）

实现它即可把任意后端接入 S3 协议层：

```go
type Tree interface {
	Buckets(ctx context.Context) ([]Bucket, error)
	Stat(ctx context.Context, bucket, key string) (Entry, error)
	List(ctx context.Context, bucket, dir string) ([]Entry, error)
	Open(ctx context.Context, bucket, key string) (*ObjectReader, error)
	Put(ctx context.Context, bucket, key string, input PutObjectInput) error
	Delete(ctx context.Context, bucket, key string) error
	MkdirAll(ctx context.Context, bucket, dir string) error
}
```

### 可选扩展接口（用类型断言探测，按需实现）

```go
type RangeTree interface { OpenRange(ctx, bucket, key string, offset, length int64) (*ObjectReader, error) }
type BucketChecker interface { BucketExists(ctx, name string) (bool, error) }
type BucketManager interface { CreateBucket(ctx, name string) error; DeleteBucket(ctx, name string) error }
type ObjectCopier interface { Copy(ctx, srcBucket, srcKey, dstBucket, dstKey string, input PutObjectInput) error }
type MetadataLoader interface { LoadObjectMetadata(ctx, bucket, key string) (ObjectMetadata, error) }
type PrefixLister interface { ListPrefix(ctx, bucket, prefix string) ([]Entry, error) }
```

Versioning / Multipart 的扩展接口分别见 `references/versioning.md`、`references/multipart-upload.md`。

### 核心类型

```go
type Bucket struct { Name string; CreatedAt time.Time }

type Entry struct {
	Name, Key   string
	Size        int64
	ModTime     time.Time
	IsDir       bool
	ContentType string
}

type ObjectReader struct { Info Entry; Reader io.ReadCloser }  // 用完必须 Close

type PutObjectInput struct {
	Reader      io.Reader
	Size        int64
	ContentType string
	ETag        string
	Metadata    map[string]string
	ModifiedAt  time.Time
}

type ObjectMetadata struct { ETag string; Values map[string]string }
```

## localfs — 本地文件系统适配器

`localfs.Store` 完整实现 `Tree` 及全部可选接口，把本地目录映射为 S3 bucket。

```go
// Static：固定 bucket→目录映射
store, err := localfs.Static(
	localfs.Dir("assets", "/srv/assets"),
	localfs.Dir("archive", "/srv/archive"),
)

// Namespace：根目录下的子目录动态成为 bucket（可经 S3 API 运行时创建）
store, err := localfs.Namespace("./data")

// panic 变体
store := localfs.MustStatic(localfs.Dir("assets", "/srv/assets"))
store := localfs.MustNamespace("./data")

// list 索引刷新间隔（默认 2s）
store.ConfigureListIndex(localfs.ListIndexConfig{RefreshInterval: 5 * time.Second})
```

**路径与命名安全**（重要）：
- bucket 名必须匹配 `^[a-zA-Z0-9.\-_]{1,255}$`，且**显式拒绝纯点段 `.` 与 `..`**——否则 Namespace 模式下会经 `filepath.Join` 归一化逃出根目录（路径穿越）。
- key 中的 `..` 段被拒绝（`ErrInvalidKey`）；含 NUL 字节的 key 同样拒绝。
- resolved path 会针对 bucket root 做符号链接逃逸校验。
- 元数据持久化在各 bucket 下的 `.s3vfs/` 隐藏目录；状态文件（metadata / version index / multipart state）采用「临时文件 + rename」原子写，避免并发或崩溃产生半截 JSON。

## rangefs — 基于 HTTP Range 的虚拟文件

把远端 S3 兼容对象映射为进程内的 `Read/Seek/Close` 文件句柄，无需 FUSE 或整文件下载。

```go
source, err := rangefs.NewHTTPSource("http://127.0.0.1:9000")
fs, err := rangefs.New(source,
	rangefs.WithBlockSize(1<<20),                 // 1 MiB 块（默认）
	rangefs.WithPrefetchBlocks(2),                // 额外预取 2 块
	rangefs.WithMaxCacheBytes(64<<20),            // 64 MiB 内存 LRU
	rangefs.WithDiskCache("/var/cache/rangefs"),  // 可选磁盘缓存
)

file, err := fs.Open(context.Background(), "assets", "video/demo.mp4")
defer file.Close()
buf := make([]byte, 4096)
file.Read(buf)                   // 顺序读
file.Seek(8<<20, io.SeekStart)   // 跳到 8 MiB
file.ReadAt(buf, 4096)           // 定点读，不移动游标
```

**自定义后端**：实现 `rangefs.Source`：

```go
type Source interface {
	Stat(ctx, bucket, key string) (ObjectInfo, error)
	GetRange(ctx, bucket, key string, offset, length int64) (*RangeResult, error)
}
```

**HTTPSource 鉴权注入**：`WithHTTPClient` / `WithRequestMutator`（注入 SigV4 头）/ `WithRequestBuilder`（构造预签名 URL）。

### rangefs 主要 Option

| Option | 默认 | 说明 |
|---|---|---|
| `WithBlockSize(n)` | 1 MiB | 缓存块 / Range 窗口大小 |
| `WithPrefetchBlocks(n)` | 2 | 每流额外预取块数 |
| `WithSmallSeekThreshold(n)` | 128 KiB | 前向 seek 复用阈值 |
| `WithMaxCacheBytes(n)` | 64 MiB | 内存 LRU 上限 |
| `WithDiskCache(dir)` | 关 | 启用磁盘块缓存 |
| `WithMaxDiskCacheBytes(n)` | 1 GiB | 磁盘缓存上限 |
| `WithParallelStreams(n)` | 0（关） | 后台并行 Range 数（仅高 RTT 时开） |
| `WithRetryPolicy(policy)` | 4/100ms/2s | 指数退避 |

## 错误处理

均支持 `errors.Is`：

```go
s3vfs.ErrNotFound                 // → s3vfs.IsNotFound(err)
s3vfs.ErrVersionNotFound          // → s3vfs.IsVersionNotFound(err)
s3vfs.ErrMultipartUploadNotFound  // → s3vfs.IsMultipartUploadNotFound(err)
s3vfs.ErrBucketNotFound           // → s3vfs.IsBucketNotFound(err)
s3vfs.ErrBucketAlreadyExists / ErrBucketNotEmpty / ErrNotSupported
s3vfs.ErrInvalidBucket / ErrInvalidKey / ErrInvalidPart / ErrInvalidPartOrder

// rangefs 侧
rangefs.ErrClosed / ErrInvalidSeek / ErrInvalidRange
rangefs.ErrObjectNotFound / ErrShortRange / ErrObjectModified
```

`CredentialStore`：`NewCredentialStore(map)` / `Set` / `Delete` / `List`（返回快照）/ `Get` / `Len` / `Replace`，全程 `sync.RWMutex` 保护，可跨请求并发热重载。

## 最佳实践

1. **Static vs Namespace**：固定已知 bucket 用 `Static`；需运行时经 S3 API 建桶用 `Namespace`。
2. `Static(...)` 只登记映射；需 `store.CreateBucket(ctx, name)` 或预建目录后 bucket 才可写。
3. **Nginx 反代**：独立域名 + 根路径转发；**切勿**改写 URI 或剥离签名头（`Authorization`、`X-Amz-*`、`Amz-Sdk-*`、`Accept-Encoding`、`Range`）。
4. **list 索引**：默认 2s 适合 ~1-2 万文件；吞吐高就调大 `RefreshInterval`，要更快感知外部变更就调小。
5. **rangefs 起步**：`1 MiB 块 + 2 预取块`；仅当 RTT 高、窗口预取不够时才开 `ParallelStreams`。
6. **嵌入**：`Server` 实现 `http.Handler`，可 `http.StripPrefix` 挂载或直接挂到 mux。
7. **presigned URL**：`X-Amz-Expires` 有效期须在 `(0, 604800]` 秒（7 天）内；服务端同时做未来时钟偏移校验。

## 参考文档

- `references/versioning.md` — S3 版本控制：全部 versioning 接口、生命周期状态、delete marker、undelete 模式、类型断言写法。
- `references/multipart-upload.md` — 大对象分片上传：begin/upload/complete/abort 全流程、列举进行中上传及其分片、并行上传、持久化行为。
