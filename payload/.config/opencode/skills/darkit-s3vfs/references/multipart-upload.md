# Multipart Upload（分片上传）

用于大对象：分片上传、可持久化、支持列举进行中的上传与分片。后端实现 `MultipartObjectStore` 接口即启用（`localfs.Store` 已实现）。

## 接口

```go
type MultipartObjectStore interface {
	BeginMultipartUpload(ctx, bucket, key string, meta map[string]string, initiated time.Time) (MultipartUpload, error)
	PutMultipartPart(ctx, bucket, key, uploadID string, input MultipartPartInput) (MultipartPart, error)
	CompleteMultipartUpload(ctx, bucket, key, uploadID string, parts []CompletedPart) (CompleteMultipartResult, error)
	AbortMultipartUpload(ctx, bucket, key, uploadID string) error
	ListMultipartUploads(ctx, bucket, prefix, delimiter string, page MultipartListPage) (MultipartListResult, error)
	ListMultipartParts(ctx, bucket, key, uploadID string, page MultipartPartPage) (MultipartPartListResult, error)
}

const MaxMultipartPartNumber = 10000
```

## 类型

```go
type CompletedPart struct {
	PartNumber int    `xml:"PartNumber"`
	ETag       string `xml:"ETag"`
}

type MultipartUpload struct {
	Bucket, Key, UploadID string
	Metadata              map[string]string
	Initiated             time.Time
}

type MultipartPartInput struct {
	PartNumber int
	Size       int64
	Reader     io.Reader
	ContentMD5 string
	ModifiedAt time.Time
}

type MultipartPart struct {
	PartNumber int
	ETag       string
	Size       int64
	ModifiedAt time.Time
}
```

## 上传流程

1. **Begin**：`BeginMultipartUpload` 返回 `UploadID`。localfs 会在 `.s3vfs/uploads/<id>/` 下持久化上传状态与各分片。
2. **Upload parts**：对每个分片调用 `PutMultipartPart`，`PartNumber` 取值 `1..MaxMultipartPartNumber(10000)`。返回的 `ETag` 需在 Complete 时回传。
3. **Complete**：`CompleteMultipartUpload` 传入按 `PartNumber` 升序的 `[]CompletedPart`，服务端按序拼装为最终对象。分片顺序错误返回 `ErrInvalidPartOrder`，分片缺失/不一致返回 `ErrInvalidPart`。
4. **Abort**：`AbortMultipartUpload` 清理该 upload 的所有分片与状态。

## 并行上传模式

分片相互独立，可并发上传以提速：

```go
var wg sync.WaitGroup
for i, chunk := range chunks {
	wg.Add(1)
	go func(partNum int, data []byte) {
		defer wg.Done()
		_, err := store.PutMultipartPart(ctx, bucket, key, uploadID, s3vfs.MultipartPartInput{
			PartNumber: partNum,
			Size:       int64(len(data)),
			Reader:     bytes.NewReader(data),
		})
		// 记录返回的 ETag 供 Complete 使用
		_ = err
	}(i+1, chunk)
}
wg.Wait()
```

## 持久化与最佳实践

- **持久化**：localfs 的上传状态与分片落盘在 `.s3vfs/uploads/`，进程重启后仍可 List / Complete / Abort。状态文件采用临时文件 + rename 原子写。
- **孤儿清理**：Begin 后既不 Complete 也不 Abort 的上传，其分片会长期残留——上层应实现 lifecycle（按 `Initiated` 时间过期扫描）或定期 Abort 清理。
- **同一 PartNumber 重传**：重复上传同一 `PartNumber` 以最后一次为准；对同一 upload 的并发写分片，实现方需自行串行化以避免分片文件互相覆盖。
- **列举**：`ListMultipartUploads` 支持 prefix/delimiter 与分页；`ListMultipartParts` 分页列出某上传已收到的分片。
