# Go Data Access 模式细节

SKILL.md 设计拆分的完整映射表与代码块下沉于此，需要具体写法时复用。

## 事务与执行器分层

| 层 | 职责 | 禁止 |
|----|------|------|
| service | 开启事务、控制状态流转、决定提交/回滚 | 直接拼接大量 SQL |
| repository | 执行查询、扫描结果、封装数据错误 | 偷偷开启隐藏事务 |
| model / dto | 承载入参与出参结构 | 混入连接与上下文控制 |

关键约束：

- 事务内尽量只做必要写入与读校验
- 长事务要拆批或前移校验，避免锁持有过久
- 重试只对可重试错误生效，不能盲目包装全部错误

## SQL 与 ORM 边界

优先规则：

- 复杂查询优先显式 SQL，避免 ORM 隐式生成低效语句
- GORM 适合标准 CRUD、关联装载与迁移辅助，但边界要清楚
- 查询必须解释索引命中、排序字段、分页稳定性
- 对外暴露的筛选条件要限制白名单，防止任意查询放大

## 连接池与慢查询

至少关注：

- `MaxOpenConns`、`MaxIdleConns`、`ConnMaxLifetime`
- query timeout / context deadline
- 慢查询阈值、采样策略与 SQL 指纹
- 高峰期连接争用、锁等待、重试放大

## Go 1.22+ sql.Null[T]

```go
// ✅ 泛型 NULL 类型，替代 sql.NullString / sql.NullInt64
var name sql.Null[string]
if name.Valid {
    _ = name.V // 不是 .String 或 .Int64
}
```
