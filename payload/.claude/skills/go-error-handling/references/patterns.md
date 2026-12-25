# Go Error Handling 模式细节

SKILL.md 设计拆分的完整代码块与映射表下沉于此，需要具体写法时复用。

## 错误类型对照

| 类型 | 用途 | 示例 |
|------|------|------|
| sentinel | 可比较的预定义错误 | `ErrNotFound`, `ErrInvalidInput` |
| domain error | 携带上下文的业务错误 | `ValidationError{Field: "email"}` |
| wrapped error | 保留原错误加上下文 | `fmt.Errorf("failed to connect: %w", err)` |
| panic | 真正不可恢复的状态 | `panic("config must be loaded")` |

## 错误包装规则

```go
// ✅ 正确：保留类型，可 Is/As
return fmt.Errorf("user not found: %w", ErrUserNotFound)

// ❌ 错误：断链，无法 Is
return fmt.Errorf("user not found: %v", err)

// ✅ 正确：多层包装
return fmt.Errorf("failed to query user: %w",
    fmt.Errorf("db connection failed: %w", err))

// ✅ 正确：自定义类型
type ValidationError struct {
    Field   string
    Message string
    Err     error
}
func (e *ValidationError) Error() string { return e.Field + ": " + e.Message }
func (e *ValidationError) Unwrap() error { return e.Err }
```

## 错误判断策略

| 场景 | 方式 | 示例 |
|------|------|------|
| 判断是否为特定错误 | `errors.Is` | `if errors.Is(err, ErrNotFound)` |
| 提取特定类型 | `errors.As` | `var ve *ValidationError; errors.As(err, &ve)` |
| 临时/可重试判断 | 接口 | `type temporary interface{ Temporary() bool }` |
| 聚合多个错误 | `errors.Join` | `errors.Join(err1, err2, err3)` |

## Panic / Recover 边界

```yaml
panic 使用场景:
  - 初始化失败且无法继续
  - 程序 invariant 被破坏
  - 依赖项缺失且无降级路径
recover 约束:
  - 必须配合 defer 使用
  - 只在 goroutine 创建者处 recover
  - recover 后应记录并决定是否退出
```
