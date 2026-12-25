# S3 Versioning（版本控制）

s3vfs 通过一组可选接口支持 S3 对象版本控制。后端实现哪些接口，就暴露哪些能力；协议层用类型断言探测。

## 接口

```go
// 桶级版本开关
type BucketVersioner interface {
	Versioning(ctx context.Context, bucket string) (VersioningConfiguration, error)
	SetVersioning(ctx context.Context, bucket string, config VersioningConfiguration) error
}

// 版本化写入（返回新版本 ID）
type VersionedObjectWriter interface {
	PutVersioned(ctx, bucket, key string, input PutObjectInput) (PutObjectResult, error)
}

// 版本化删除（Enabled 时写 delete marker）
type VersionedObjectRemover interface {
	DeleteVersioned(ctx, bucket, key string) (DeleteObjectResult, error)
}

// 按版本读取
type VersionedObjectReader interface {
	StatVersion(ctx, bucket, key string, versionID VersionID) (VersionedEntry, error)
	OpenVersion(ctx, bucket, key string, versionID VersionID) (*ObjectReader, error)
}

type VersionedRangeReader interface {
	OpenVersionRange(ctx, bucket, key string, versionID VersionID, offset, length int64) (*ObjectReader, error)
}

// 永久删除指定版本
type VersionedObjectDeleter interface {
	DeleteVersion(ctx, bucket, key string, versionID VersionID) (DeleteObjectResult, error)
}

// 列举全部版本
type VersionLister interface {
	ListVersions(ctx context.Context, bucket string) ([]VersionedEntry, error)
}
```

## 类型

```go
type VersionID string
type VersioningStatus string // "", "Enabled", "Suspended"

type VersioningConfiguration struct{ Status VersioningStatus }
func (c VersioningConfiguration) Enabled() bool

type PutObjectResult struct{ VersionID VersionID }
type DeleteObjectResult struct{ VersionID VersionID; IsDeleteMarker bool }

type VersionedEntry struct {
	Entry
	ObjectMetadata
	VersionID                VersionID
	IsLatest, IsDeleteMarker bool
}
```

## 生命周期与约定

- **状态**：`""`（从未开启）→ `Enabled` → 可 `Suspended`。开启后每次 `PutVersioned` 产生新 `VersionID`，旧版本归档保留。
- **Delete marker**：`Enabled` 状态下 `DeleteVersioned` 不物理删除，而是压入一个 `IsDeleteMarker=true` 的最新版本；无 versionId 的 GET/HEAD 命中 delete marker 时应返回 404 + `x-amz-delete-marker: true`。
- **Undelete**：删除最新的 delete marker（`DeleteVersion` 指定其 VersionID）即可让上一个真实版本重新成为 latest。
- **StatVersion("")**：约定用空 VersionID 表示「当前最新版本」。若最新是 delete marker，实现应返回带 `IsDeleteMarker=true` 的 entry，而非 `ErrVersionNotFound`——协议层据此构造正确的 S3 语义。
- **原子性**：localfs 的版本索引（version index）采用临时文件 + rename 原子写；对同一 key 的并发版本化写入，实现方需自行保证归档→写当前→写索引的串行一致性，避免 lost update。

## 类型断言写法

```go
if bv, ok := tree.(s3vfs.BucketVersioner); ok {
	cfg, _ := bv.Versioning(ctx, bucket)
	if cfg.Enabled() { /* ... */ }
}

if vw, ok := tree.(s3vfs.VersionedObjectWriter); ok {
	res, err := vw.PutVersioned(ctx, bucket, key, input)
	_ = res.VersionID
}
```

`localfs.Store` 已实现上述全部版本控制接口，可直接作为参考实现。
