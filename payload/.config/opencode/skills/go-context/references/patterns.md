# Go Context 代码模式 · patterns

从 SKILL.md「设计拆分」下沉的完整代码示例，覆盖三块：Timeout 预算分配、取消传播、Value 传递。每块给正误对照。

## 1. Timeout 预算分配

逐层递减，子操作不重复分配总预算，且 `defer cancel()` 防泄漏。

```go
// ✅ 正确：逐层递减
func HandleRequest(ctx context.Context) error {
    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    // 子操作预留 1s
    if err := step1(ctx); err != nil {
        return err
    }

    // 剩余时间给 step2
    return step2(ctx)
}

// ❌ 错误：子操作用总预算 + 泄漏 cancel
func HandleRequest(ctx context.Context) error {
    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    // 子操作都用 3s，总时间可能 9s；且泄漏 cancel 导致 goroutine 泄漏
    ctx1, cancel1 := context.WithTimeout(ctx, 3*time.Second)
    defer cancel1()
    step1(ctx1)

    ctx2, cancel2 := context.WithTimeout(ctx, 3*time.Second)
    defer cancel2()
    step2(ctx2)
    return nil
}
```

## 2. 取消传播模式

goroutine 必须 `select` 监听 `ctx.Done()`，取消后立即退出，避免永久阻塞与泄漏。

```go
// ✅ 正确：goroutine 监听 context
func worker(ctx context.Context, ch <-chan int) {
    for {
        select {
        case <-ctx.Done():
            return // 立即退出
        case v := <-ch:
            process(v)
        }
    }
}

// ❌ 错误：不检查 context
func worker(ctx context.Context, ch <-chan int) {
    for v := range ch {
        process(v) // 可能永远阻塞
    }
}
```

## 3. Value 传递规范

key 用自定义类型避免冲突；仅传请求范围数据，不传可选参数（可选参数应走函数签名）。

```go
// ✅ 正确：自定义类型 key
type contextKey string
const UserIDKey contextKey = "userID"

ctx = context.WithValue(ctx, UserIDKey, "123")

// ❌ 错误：内置类型 key
ctx = context.WithValue(ctx, "userID", "123") // 易冲突

// ✅ 正确：仅传递请求范围数据
func WithAuth(ctx context.Context, token string) context.Context {
    return context.WithValue(ctx, AuthTokenKey, token)
}

// ❌ 错误：传递可选参数
ctx = context.WithValue(ctx, "retryCount", 3) // 应用函数参数
```
