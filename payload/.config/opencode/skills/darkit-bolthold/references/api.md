# bolthold API 参考

> 与 SKILL.md 配套的详尽参考。按需查阅，不必整段读入。

## 目录

1. [错误类型](#错误类型)
2. [Criterion 操作符语义](#criterion-操作符语义)
3. [字段间比较 Field](#字段间比较-field)
4. [Query 修饰符](#query-修饰符)
5. [表达式 DSL：Column / Group](#表达式-dsl)
6. [数据驱动 ExprFromConditions](#数据驱动-exprfromconditions)
7. [事务与 Bucket 变体](#事务与-bucket-变体)
8. [编码与索引](#编码与索引)
9. [并发与事务规则](#并发与事务规则)
10. [panic 清单](#panic-清单)

## 错误类型

| 错误 | 触发 |
| :--- | :--- |
| `ErrNotFound` | `Get`/`FindOne`/`Update` 未命中键 |
| `ErrKeyExists` | `Insert` 的键已存在 |
| `ErrUniqueExists` | 写入违反 `boltholdUnique` 约束 |

用 `errors.Is(err, bolthold.ErrNotFound)` 判断。泛型 `GetOK` 已把 `ErrNotFound` 转成 `(零值,false,nil)`。

## Criterion 操作符语义

`bolthold.Where("Field")` 返回 `*Criterion`，下列方法返回 `*Query`（可继续 `.And(...)`/`.Or(...)`）：

| 方法 | 含义 |
| :--- | :--- |
| `Eq(v)` / `Ne(v)` | 等于 / 不等于 |
| `Gt/Ge/Lt/Le(v)` | 大于 / 大于等于 / 小于 / 小于等于（用 Comparer 接口或反射比较） |
| `In(v1, v2, ...)` | 属于集合 |
| `Between(a, b)` | 闭区间 `a <= x <= b` |
| `RegExp(re)` | `*regexp.Regexp` 匹配字符串化后的字段 |
| `Like(pat)` / `NotLike(pat)` | SQL 风格 `%`/`_` 通配 |
| `Contains(v)` | 字段是切片且包含元素 v |
| `ContainsAll(v...)` / `ContainsAny(v...)` | 切片包含全部 / 任一 |
| `HasKey(k)` | 字段是 map 且含键 k |
| `IsNil()` / `IsNull()` | 字段为 nil / 零值 |
| `MatchFunc(fn)` | 自定义：`func(*RecordAccess) (bool, error)` 或 `func(field T) (bool, error)` |
| `Not()` | 前缀取反下一个操作，如 `Where("F").Not().In(...)` |

`Not()` 返回 `*Criterion`，需再接一个操作符。

### MatchFunc 与 RecordAccess

```go
bolthold.Where("Name").MatchFunc(func(ra *bolthold.RecordAccess) (bool, error) {
    // ra.Field() 当前字段值；ra.Record() 整条记录
    // ra.SubQuery(&dst, q) / ra.SubAggregateQuery(q, ...) 可在匹配中发起子查询
    return strings.HasPrefix(ra.Field().(string), "a"), nil
})
```

## 字段间比较 Field

用 `bolthold.Field("Other")` 作为比较值，实现「字段 vs 字段」：

```go
bolthold.Where("Created").Gt(bolthold.Field("Updated")) // Created > Updated
```

表达式 DSL 里对应 `bolthold.Ref("Other")`。

## Query 修饰符

| 方法 | 说明 |
| :--- | :--- |
| `And(field)` | 追加 AND 条件，返回新 `*Criterion` |
| `Or(query)` | 与另一个完整 `*Query` 做 OR |
| `Skip(n)` | 跳过前 n 条（**n<0 会 panic**） |
| `Limit(n)` | 最多返回 n 条 |
| `SortBy(f...)` | 按字段排序（支持嵌套 `A.B`）；排序会先取全集再排 |
| `Reverse()` | 反转排序方向 |
| `Index(name)` | 强制使用指定索引；索引不存在时 `Find` 报错 |
| `WithContext(ctx)` | 绑定 context，迭代中周期性检查取消/超时 |
| `IsEmpty()` | 该 query 是否无任何条件 |

`SortBy` 会把匹配全集载入内存再排序，之后才应用 `Skip`/`Limit`；大结果集排序需留意内存。

## 表达式 DSL

`Expr()` 返回 `*ExpressionBuilder`：

- `Where(f)` = `AndWhere(f)`：语法糖，返回可接操作符的链
- `AndWhere(f)` / `OrWhere(f)`：显式 AND/OR
- `And(nodes...)` / `Or(nodes...)`：追加条件节点或子 `Group`
- `Group(nodes...)`：新建子表达式分组（默认 AND 连接）
- `Build() (*Query, error)`：生成查询

`Column(f)` 返回 `*ConditionBuilder`：`Eq/Ne/Gt/Ge/Lt/Le/In/Between/Like/IsNull/Exists/NotExists/FindInSet`，
以及 `.Not()` 取反。`Exists(matchFn)` 用 MatchFunc；`FindInSet(v, delim?)` 在分隔字符串或切片里找元素。

**优先级警告**：扁平链 `A.AndWhere(B).OrWhere(C).AndWhere(D)` 会化简为
`(A AND B AND D) OR (C AND D)`——`AND` 分配到之前累积的所有 `OR` 分支，**不是** SQL 的
`(A AND B) OR (C AND D)`。需要 SQL 式优先级时，用 `Group()` 把 AND 组显式包起来再 `Or`。

## 数据驱动 ExprFromConditions

把数组/映射描述的条件转成 `*ExpressionBuilder`，非法输入返回 **error**（不 panic），适合外部/动态来源。

### 条件数组形态

`["Field", "op", value, extra?]`：

| 长度 | 解释 |
| :--- | :--- |
| 2 | `["Field", value]` = 等于；或 `["Field", "is null"]` 等关键字 |
| 3 | `["Field", "op", value]` |
| 4 | `["Field", "between", low, high]` / `find_in_set` 带分隔符 |

### 支持的操作符字符串（大小写不敏感）

`=` `eq` · `!=` `<>` `ne` · `>` `gt` · `>=` `ge` · `<` `lt` · `<=` `le` ·
`in` · `not in` · `between` · `not between` · `like` · `not like` ·
`exists` · `not exists` · `find_in_set` · `not find_in_set` ·
`null` `is null` · `not null` `is not null`。

- `in` / `not in` 的值必须是切片，且**非空**（空列表返回 error）。
- `between` 可传 `["F","between",[lo,hi]]` 或 `["F","between",lo,hi]`。
- `find_in_set` 第 4 元素是可选分隔符（默认 `,`）。
- `exists`/`not exists` 的值必须是可调用的 MatchFunc。

### 映射形态与逻辑

```go
map[string]interface{}{
    "_logic":     "or",            // 组合逻辑，默认 and
    "conditions": []interface{}{   // 或用 "items"
        []interface{}{"Age", ">=", 18},
        map[string]interface{}{    // 可嵌套子分组
            "_logic": "and",
            "items":  []interface{}{ /* ... */ },
        },
    },
}
```

## 事务与 Bucket 变体

每个 Store 操作有三类形态：

- **默认**：自动开启并提交一个 bbolt 事务（读用 View，写用 Update）。
- **`Tx*`**：传入你自己的 `*bolt.Tx`，用于把多操作组合成**一个原子事务**。
  如 `TxInsert` `TxGet` `TxFind` `TxCount` `TxUpdateMatching` `TxDeleteMatching` …
- **`*InBucket` / `*IntoBucket` / `*FromBucket`**：传入 `*bolt.Bucket`，用于嵌套 bucket 场景。

泛型层已提供全部 `Tx*` 方法（见 SKILL.md）。跨多条记录、需要「要么全成功要么全回滚」时，
务必开一个 `Bolt().Update` 并在其中使用 `Tx*`。

## 编码与索引

- 默认编码 **Gob**：只序列化**导出字段**；未导出字段既不落库也无法查询。
- 可换 JSON 等：`WithEncoder`/`WithDecoder` 或 `Options{Encoder,Decoder}`。换编码需与已有数据一致。
- 数据存于以 `Type()`（默认结构体名）命名的 bucket；索引存于 `_index:Type:IndexName` 形态的 bucket。
- 让类型实现 `Storer` 接口（`Type()`/`Indexes()`/`SliceIndexes()`）可跳过反射、自定义 bucket 名与索引。
- 修改索引定义后用 `ReIndex` 重建；`RemoveIndex` 删除单个索引。

## 并发与事务规则

bolthold 直接继承 bbolt 的事务模型：

- **单写多读**：同一时刻只有一个写事务（`Update`），可并发多个读事务（`View`）。
- **不要在一个事务里再开另一个事务**，也不要在 `View` 里做写操作 —— 会死锁或报错。
- `All`/`ForEach` 的回调运行在读事务内，回调里**不要**发起写操作或长阻塞。
- `WithContext` 只在迭代边界检查取消，不能中断 bbolt 单次底层 IO。
- 迭代/查询返回的是**解码后的副本**，可安全带出事务使用。

## panic 清单

以下为 fail-fast 的编程错误（区别于返回 error 的运行期问题）：

| panic | 原因 |
| :--- | :--- |
| 字段首字母小写 | 查询/排序引用了未导出字段 |
| `result argument must be a slice address` | `Find` 的 result 不是切片指针 |
| `result argument must be an address` | `FindOne`/`Group`/`Min`/`Max` 的目标不是指针 |
| `Skip must be set to a positive number` | `Skip(负数)` |
| `In requires at least one value` | programmatic `Column("F").In()` 不传值（数据驱动路径已改为返回 error） |
| `expression node cannot be nil` | `And(nil)`/`Or(nil)` |

外部/动态输入应走 `ExprFromConditions`（返回 error），避免命中上述 panic。
