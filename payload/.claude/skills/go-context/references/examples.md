# Go Context 示例

## 典型触发语句

"Go context 怎么用"、"timeout 怎么分配"、"goroutine 怎么取消"、"context value 安全吗"

## 推荐输入格式

```
场景：HTTP 处理器调用多个下游服务
需求：总超时 3s，各服务超时分配
约束：必须支持请求取消
```

## 输出骨架

```go
type contextKey string
const (
    TraceIDKey contextKey = "traceID"
    UserIDKey  contextKey = "userID"
)

func HandleRequest(ctx context.Context) error {
    // 总超时 3s
    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    // 传递 traceID
    ctx = context.WithValue(ctx, TraceIDKey, uuid.New())

    // 服务 A: 1s
    if err := callServiceA(ctx); err != nil {
        return err
    }

    // 服务 B: 用剩余时间
    return callServiceB(ctx)
}

func callServiceA(ctx context.Context) error {
    ctx, cancel := context.WithTimeout(ctx, time.Second)
    defer cancel()
    // ... 调用服务
    return nil
}
```

## 常见误区

1. **结构体存储 context**：`type Service struct { ctx context.Context }` 生命周期混乱
2. **timeout 重复分配**：子操作都用总预算，实际超时放大 N 倍
3. **goroutine 不监听取消**：`go func() { for v := range ch {} }()` 无法取消
4. **string 做 key**：`ctx = context.WithValue(ctx, "user", u)` 易冲突
5. **context 传函数参数**：`ctx = context.WithValue(ctx, "retry", 3)` API 不清晰
