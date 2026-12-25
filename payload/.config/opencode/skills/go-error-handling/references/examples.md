# Go Error Handling 示例

## 典型触发语句

"Go 里怎么包装错误"、"errors.Is 和 errors.As 有什么区别"、"什么时候该 panic"、"自定义错误怎么写"

## 推荐输入格式

```
场景：数据库操作失败需要包装并返回
需求：保留原错误以便判断是否为超时
约束：不能使用第三方库
```

## 输出骨架

```go
// Sentinel 错误
var ErrUserNotFound = errors.New("user not found")

// 自定义错误
type ValidationError struct {
    Field   string
    Message string
    Err     error
}

func (e *ValidationError) Error() string {
    return fmt.Sprintf("%s: %s", e.Field, e.Message)
}

func (e *ValidationError) Unwrap() error {
    return e.Err
}

// 使用
if err != nil {
    if errors.Is(err, ErrUserNotFound) {
        return nil // 处理 not found
    }
    var ve *ValidationError
    if errors.As(err, &ve) {
        // 访问 ve.Field, ve.Message
    }
    return fmt.Errorf("failed to validate: %w", err)
}
```

## 常见误区

1. **用 %v 断链**：`fmt.Errorf("context: %v", err)` 无法 Is/As
2. **字符串匹配**：`strings.Contains(err.Error(), "timeout")` 脆弱
3. **panic 过度**：正常错误用 panic，调用者必须 recover
4. **错误重复记录**：log 后再 wrap，日志爆炸
5. **吞掉错误**：`_ = someFunc()` 静默失败
